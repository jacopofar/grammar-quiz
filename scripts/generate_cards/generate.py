import argparse
import json
import mmap
import shutil
import sqlite3
import tarfile
import tempfile
from array import array
from collections import Counter
from contextlib import ExitStack
from csv import reader
from datetime import datetime, timedelta
from pathlib import Path
from random import Random
from sys import maxunicode
from typing import IO
from unicodedata import category
from urllib.request import urlopen

from icu4py.breakers import WordBreaker

TATOEBA_EXPORTS_URL = 'https://downloads.tatoeba.org/exports/'
TATOEBA_DATA_MAX_AGE = timedelta(days=7)


# translation table to remove punctuation or spaces
# this covers all punctuation in the Unicode
PUNCT_TRANSL = dict.fromkeys(i for i in range(maxunicode) if category(chr(i)).startswith('P'))


# how likely is to add an extra cloze
ANOTHER_CLOZE_FACTOR = 2

# how likely to not insert a base form when possible but hide the cloze completely
# if a dictionary form was always shown when available, the user would learn its
# presence as a fact marking the type of word, which invalidates the efficacy of
# cloze deletion. So sometimes they are hidden nonetheless
HIDE_BASE_FORM_FACTOR = 2

# how many clozes per sentence, it never goes above
MAX_CLOZES = 4

# how often to add a fake cloze that doesn't replace anything
EMPTY_CLOZE_FACTOR = 200

# how often a space should be tolerated as a cloze
# e.g. 5 means every 5 times a space is selected, it's used
TOLERATE_SPACE_FACTOR = 200


# how many most-common words will be replaced by clozes
WORD_MIN_RANK = 1000

# evil evil words to not cover with the cloze
FORBIDDEN_CLOZE_TOKENS = {'Layla', 'Maria', 'Mary', 'Marias', 'Muriel', 'Tom'}

# how long (characters) can a sentence be to be accepted
MAX_SENTENCE_LENGTH = 250

# Number of temporary partitions used to shuffle and process sentence pairs
# without holding all of them in memory at once.
LINK_PARTITIONS = 256


def _download_url(url: str, destination: Path):
    print(f'Downloading {url}...')
    with urlopen(url) as response, destination.open('wb') as out:
        content_length = response.headers.get('Content-Length')
        total = int(content_length) if content_length else None
        downloaded = 0
        next_report = 10 * 1024 * 1024
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
            downloaded += len(chunk)
            if downloaded >= next_report:
                if total:
                    print(f'  Downloaded {downloaded / 1e6:.1f}/{total / 1e6:.1f} MB')
                else:
                    print(f'  Downloaded {downloaded / 1e6:.1f} MB')
                next_report += 10 * 1024 * 1024
    print(f'Downloaded {destination}')


def _extract_tatoeba_csv(archive: Path, name: str, destination: Path):
    expected = f'{name}.csv'
    with tarfile.open(archive, 'r:bz2') as tar:
        members = [m for m in tar.getmembers() if m.isfile() and Path(m.name).name == expected]
        if not members:
            raise RuntimeError(f'{expected} not found in {archive}')
        source = tar.extractfile(members[0])
        if source is None:
            raise RuntimeError(f'Could not extract {expected} from {archive}')
        tmp_destination = destination.with_name(destination.name + '.part')
        try:
            with tmp_destination.open('wb') as out:
                shutil.copyfileobj(source, out)
            tmp_destination.replace(destination)
        except BaseException:
            tmp_destination.unlink(missing_ok=True)
            raise


def ensure_tatoeba_csv(name: str, destination: str | Path, max_age: timedelta = TATOEBA_DATA_MAX_AGE) -> Path:
    """Download a Tatoeba export CSV if missing or older than max_age."""
    destination = Path(destination)
    if destination.exists():
        age = datetime.now() - datetime.fromtimestamp(destination.stat().st_mtime)
        if age <= max_age:
            print(f'{destination} is up to date, skipping download')
            return destination
        print(f'{destination} is older than {max_age}, downloading...')
    else:
        print(f'{destination} not found, downloading...')

    destination.parent.mkdir(parents=True, exist_ok=True)
    archive_path = destination.with_name(destination.name + '.tar.bz2.part')
    url = f'{TATOEBA_EXPORTS_URL}{name}.tar.bz2'
    try:
        _download_url(url, archive_path)
        _extract_tatoeba_csv(archive_path, name, destination)
    finally:
        archive_path.unlink(missing_ok=True)
    return destination


def normalized(text: str):
    """Remove ounctuation from a token.

    This is used to allow comparison of tokens to extract the frequency,
    but does not affect the tokens that are saved.

    A string containing only punctuation becomes empty.
    """
    return text.translate(PUNCT_TRANSL).lower()


def tokenize(text: str, lang: str) -> list[str]:
    """Split a string into tokens using ICU word boundaries."""
    return list(WordBreaker(text, lang))


def load_cefr_levels(cefr_levels_file: str | None) -> dict[int, str]:
    """Load cached English sentence CEFR levels keyed by sentence id."""
    if not cefr_levels_file:
        return {}
    path = Path(cefr_levels_file)
    if not path.exists():
        print(f'CEFR levels file {path} not found; cards will not include CEFR levels')
        return {}
    conn = sqlite3.connect(path)
    try:
        return {
            int(sentence_id): str(level)
            for sentence_id, level in conn.execute(
                'SELECT sentence_id, cefr_level FROM sentence_cefr WHERE cefr_level IS NOT NULL'
            )
        }
    finally:
        conn.close()


def get_unambiguous_roots(base_forms_file: str) -> dict[str, dict[str, str]]:
    """Get the list of words repleaceable with an unambiguous lemma.

    This is a dictionary having the ISO 3-letter code of each language as
    a key, and as values dictionaries mapping words with their dictionary
    form. When a word has multiple possible senses or base forms, it's
    omitted.
    Since this data is generated from en.wiktionary, some languages are
    missing and some have very little data.
    """
    ret = {}
    with open(base_forms_file) as f:
        for line in f:
            form = json.loads(line)
            lang = form['lang']
            if lang not in ret:
                ret[lang] = {}
            if len(form['base_forms']) == 1:
                ret[lang][form['word']] = form['base_forms'][0]
    return ret


class SentenceStore:
    """Compact memory-mapped sentence lookup built from a Tatoeba export."""

    def __init__(
        self,
        data_path: Path,
        offsets: array[int],
        lengths: array[int],
        language_ids: array[int],
        languages: list[str],
    ):
        self._offsets = offsets
        self._lengths = lengths
        self._language_ids = language_ids
        self._languages = languages
        self._file = data_path.open('rb')
        self._mmap = (
            mmap.mmap(self._file.fileno(), 0, access=mmap.ACCESS_READ) if data_path.stat().st_size > 0 else None
        )

    def close(self):
        if self._mmap is not None:
            self._mmap.close()
            self._mmap = None
        self._file.close()

    def get_text(self, sentence_id: int) -> str:
        if sentence_id < 0 or sentence_id >= len(self._language_ids):
            return ''
        offset = self._offsets[sentence_id]
        length = self._lengths[sentence_id]
        if self._mmap is None or length == 0:
            return ''
        return self._mmap[offset : offset + length].decode('utf-8')

    def get(self, sentence_id: int) -> tuple[str, str] | None:
        if sentence_id < 0 or sentence_id >= len(self._language_ids):
            return None
        language_id = self._language_ids[sentence_id]
        if language_id == 0:
            return None
        return self._languages[language_id], self.get_text(sentence_id)


def _reserve_sentence_slot(
    sentence_id: int,
    offsets: array[int],
    lengths: array[int],
    language_ids: array[int],
) -> None:
    if sentence_id < len(language_ids):
        return
    extra = sentence_id + 1 - len(language_ids)
    if extra == 1:
        offsets.append(0)
        lengths.append(0)
        language_ids.append(0)
        return
    offsets.extend(array('Q', [0]) * extra)
    lengths.extend(array('I', [0]) * extra)
    language_ids.extend(array('I', [0]) * extra)


def build_sentence_store(sentence_file: str, data_path: Path) -> tuple[SentenceStore, dict[str, array[int]]]:
    """Read and filter sentences into a compact disk-backed lookup table."""
    offsets = array('Q', [0])
    lengths = array('I', [0])
    language_ids = array('I', [0])
    languages = ['']
    language_index: dict[str, int] = {}
    sentences_by_language: dict[str, array[int]] = {}
    imported_count = 0
    with open(sentence_file, encoding='utf-8', newline='') as sentence_csv, data_path.open('wb') as data:
        for idx, row in enumerate(reader(sentence_csv, delimiter='\t')):
            if idx % 200_000 == 0:
                print(f'Read {idx} rows from the sentences CSV so far')
            if len(row) != 3:
                continue
            _id, lang, text = row
            if len(text) > MAX_SENTENCE_LENGTH or len(text) < 20:
                continue
            if lang == '\\N':
                continue
            sentence_id = int(_id)
            language_id = language_index.get(lang)
            if language_id is None:
                language_id = len(languages)
                languages.append(lang)
                language_index[lang] = language_id
                sentences_by_language[lang] = array('I')
            _reserve_sentence_slot(sentence_id, offsets, lengths, language_ids)
            encoded = text.encode('utf-8')
            offsets[sentence_id] = data.tell()
            lengths[sentence_id] = len(encoded)
            language_ids[sentence_id] = language_id
            data.write(encoded)
            sentences_by_language[lang].append(sentence_id)
            imported_count += 1
    print(f'Imported {imported_count} sentences into temporary storage')
    return SentenceStore(data_path, offsets, lengths, language_ids, languages), sentences_by_language


def compute_most_commons(
    store: SentenceStore,
    sentences_by_language: dict[str, array[int]],
) -> dict[str, set[str]]:
    """Compute the most common words one language at a time."""
    most_commons: dict[str, set[str]] = {}
    for language, sentence_ids in sentences_by_language.items():
        counter: Counter[str] = Counter()
        for sentence_id in sentence_ids:
            text = store.get_text(sentence_id)
            counter.update(normalized(token) for token in tokenize(text, language))
        # Note that in here there is an empty string, that's normalized punctuation.
        counter.pop('', None)
        most_commons[language] = {word for word, _ in counter.most_common(WORD_MIN_RANK)}
        print(f'Computed {len(most_commons[language])} common words for {language}')
    return most_commons


def partition_links(link_file: str, work_dir: Path) -> list[Path]:
    """Distribute links across temporary partitions while keeping memory low."""
    bucket_paths = [work_dir / f'links-{idx:03d}.tsv' for idx in range(LINK_PARTITIONS)]
    rng = Random(42)
    total_links = 0
    with ExitStack() as stack:
        bucket_files = [stack.enter_context(path.open('w', encoding='utf-8')) for path in bucket_paths]
        with open(link_file, encoding='utf-8', newline='') as links_csv:
            for idx, row in enumerate(reader(links_csv, delimiter='\t')):
                if idx % 1_000_000 == 0:
                    print(f'Read {idx} rows from the links CSV so far')
                if len(row) < 2:
                    continue
                bucket = rng.randrange(LINK_PARTITIONS)
                bucket_files[bucket].write(f'{row[0]}\t{row[1]}\n')
                total_links += 1
    print(f'Partitioned {total_links} links into {LINK_PARTITIONS} buckets')
    return bucket_paths


def _write_card(
    out: IO[str],
    out_details: IO[str],
    from_lang: str,
    to_lang: str,
    from_id: int,
    to_id: int,
    from_txt: str,
    to_txt: str,
    from_cefr: str | None,
    base_forms: dict[str, dict[str, str]],
    most_commons: dict[str, set[str]],
) -> bool:
    tokens = tokenize(to_txt, to_lang)
    # we must be sure this is always valid or the cards are wrong!
    assert to_txt == ''.join(tokens)
    cloze_idx = 1
    # use the card content to make it deterministic
    r = Random(to_txt)
    # do a number of attempts to insert a cloze following some rules
    for _ in range(20):
        if cloze_idx > MAX_CLOZES:
            break
        to_replace_idx = r.randint(0, len(tokens) - 1)
        # no cloze of a cloze
        if tokens[to_replace_idx].startswith('{{'):
            continue
        norm_token = normalized(tokens[to_replace_idx])
        # do not put cloze after empty cloze or space
        if to_replace_idx > 0 and (
            tokens[to_replace_idx - 1].endswith('::-}}') or tokens[to_replace_idx - 1].endswith(':: }}')
        ):
            continue
        # is it an unambiguous inflected form?
        if norm_token in base_forms.get(to_lang, {}) and r.randint(1, HIDE_BASE_FORM_FACTOR) != 1:
            tokens[to_replace_idx] = ''.join(
                ['{{c', 'XXX', ':', base_forms[to_lang][norm_token], ':', tokens[to_replace_idx], '}}']
            )
            cloze_idx += 1
            continue

        # only the most common words
        if norm_token not in most_commons[to_lang]:
            continue
        if tokens[to_replace_idx] == ' ':
            if r.randint(1, TOLERATE_SPACE_FACTOR) != 1:
                continue
            # if the next element is a cloze, do not replace or would
            # be ambiguous for the user
            if to_replace_idx < len(tokens) - 1 and tokens[to_replace_idx + 1].startswith('{{'):
                continue
        # ignore forbidden words
        if tokens[to_replace_idx] in FORBIDDEN_CLOZE_TOKENS:
            continue
        tokens[to_replace_idx] = ''.join(['{{c', 'XXX', '::', tokens[to_replace_idx], '}}'])
        cloze_idx += 1
        if cloze_idx > MAX_CLOZES:
            continue

        if r.randint(1, EMPTY_CLOZE_FACTOR) == 1:
            to_insert_idx = r.randint(0, len(tokens) - 1)
            # do it only if there'not a cloze on the right
            # otherwise the user has no way to know this is a fake one
            # an empty cloze must not be right before a cloze, nor right
            # after another empty cloze (it would then be before the new one)
            after_empty = to_insert_idx > 0 and tokens[to_insert_idx - 1].endswith(('::-}}', ':: }}'))
            if not after_empty and not tokens[to_insert_idx].startswith('{{'):
                tokens.insert(to_insert_idx, '{{cXXX::-}}')
                cloze_idx += 1
                if cloze_idx > MAX_CLOZES:
                    continue

        if r.randint(0, ANOTHER_CLOZE_FACTOR) == 0:
            continue
        break

    if cloze_idx == 1:
        return False
    out.write(from_txt)
    out.write('<br>')
    # replace XXX with the cloze ids, so they are ordered
    cloze_idx = 1
    for i, t in enumerate(tokens):
        if t.startswith('{{'):
            tokens[i] = t.replace('XXX', str(cloze_idx))
            cloze_idx += 1

    out.write(' '.join(tokens))
    out.write('\n')

    out_details.write(
        json.dumps(
            {
                'from_lang': from_lang,
                'to_lang': to_lang,
                'from_id': from_id,
                'to_id': to_id,
                'from_txt': from_txt,
                'original_txt': to_txt,
                'from_cefr': from_cefr,
                'resulting_tokens': tokens,
            }
        )
    )
    out_details.write('\n')
    return True


def main_multi(
    sentence_file: str,
    link_file: str,
    base_forms_file: str,
    cefr_levels_file: str | None = None,
):
    """Produce the cloze deletion cards for all language pairs.

    Sentences, links, and sentence-pair processing are staged on disk so the
    generator can handle the full Tatoeba export in bounded memory.
    """
    sentence_file = str(ensure_tatoeba_csv('sentences', sentence_file))
    link_file = str(ensure_tatoeba_csv('links', link_file))
    print(f'Processing files {sentence_file}, {link_file}, {base_forms_file}...')
    cefr_levels = load_cefr_levels(cefr_levels_file)
    if cefr_levels:
        print(f'Loaded CEFR levels for {len(cefr_levels)} English sentences')

    with tempfile.TemporaryDirectory(prefix='.grammar-quiz-import-', dir='.') as work_dir_name:
        work_dir = Path(work_dir_name)
        store, sentences_by_language = build_sentence_store(sentence_file, work_dir / 'sentences.bin')
        try:
            most_commons = compute_most_commons(store, sentences_by_language)
            del sentences_by_language
            base_forms = get_unambiguous_roots(base_forms_file)
            bucket_paths = partition_links(link_file, work_dir)
            processed_pairs = 0
            written_cards = 0
            with (
                open('universal_cards.tsv', 'w') as out,
                open('universal_cards.jsonl', 'w') as out_details,
            ):
                for bucket_index, bucket_path in enumerate(bucket_paths):
                    pairs: list[tuple[int, int]] = []
                    with bucket_path.open(encoding='utf-8') as bucket:
                        for line in bucket:
                            if not line.strip():
                                continue
                            from_id_text, to_id_text = line.rstrip('\n').split('\t')
                            pairs.append((int(from_id_text), int(to_id_text)))
                    # this is because similar sentences are inserted close in time
                    # by shuffling they will be inserted in random order and an unsorted
                    # select in sqlite will give them in that order in the current
                    # implementation. Decent random sampling from the DB is a bit expensive
                    Random(42 + bucket_index).shuffle(pairs)
                    for from_id, to_id in pairs:
                        processed_pairs += 1
                        if processed_pairs % 500_000 == 0:
                            print(f'Processed {processed_pairs} links, wrote {written_cards} cards so far...')
                        from_sentence = store.get(from_id)
                        to_sentence = store.get(to_id)
                        if from_sentence is None or to_sentence is None:
                            continue
                        from_lang, from_txt = from_sentence
                        to_lang, to_txt = to_sentence
                        from_cefr = cefr_levels.get(from_id) if from_lang == 'eng' else None
                        if _write_card(
                            out,
                            out_details,
                            from_lang,
                            to_lang,
                            from_id,
                            to_id,
                            from_txt,
                            to_txt,
                            from_cefr,
                            base_forms,
                            most_commons,
                        ):
                            written_cards += 1
            print(f'Wrote {written_cards} cards from {processed_pairs} links')
        finally:
            store.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Generate grammar quiz cards from Tatoeba exports.')
    parser.add_argument(
        'files',
        nargs='*',
        help='base forms JSONL file, or sentences CSV, links CSV and base forms JSONL',
    )
    parser.add_argument(
        '--cefr-levels',
        default='english_cefr.sqlite',
        help='SQLite cache with English sentence CEFR levels (default: english_cefr.sqlite)',
    )
    parser.add_argument(
        '--download-tatoeba-only',
        action='store_true',
        help='download/cache the Tatoeba CSV exports and exit',
    )
    args = parser.parse_args()
    if len(args.files) == 0:
        sentences, links, base_forms = ('sentences.csv', 'links.csv', 'base_forms.jsonl')
    elif len(args.files) == 1:
        sentences, links, base_forms = ('sentences.csv', 'links.csv', args.files[0])
    elif len(args.files) == 3:
        sentences, links, base_forms = args.files
    else:
        parser.error('Provide the base forms JSONL file, or sentences CSV, links CSV and base forms JSONL')
    if args.download_tatoeba_only:
        ensure_tatoeba_csv('sentences', sentences)
        ensure_tatoeba_csv('links', links)
    else:
        main_multi(sentences, links, base_forms, args.cefr_levels)
