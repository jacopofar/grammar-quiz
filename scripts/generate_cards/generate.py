import argparse
from collections import Counter
from csv import reader
from datetime import datetime, timedelta
import json
from pathlib import Path
from random import Random
import shutil
from sys import maxunicode
import tarfile
from typing import Dict, Tuple, Set
from unicodedata import category
from urllib.request import urlopen

import icu


TATOEBA_EXPORTS_URL = 'https://downloads.tatoeba.org/exports/'
TATOEBA_DATA_MAX_AGE = timedelta(days=7)

# word breakers instances
_breakers = {}

# translation table to remove punctuation or spaces
# this covers all punctuation in the Unicode
PUNCT_TRANSL = dict.fromkeys(
    i for i in range(maxunicode)
    if category(chr(i)).startswith('P')
    )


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
        members = [
            m for m in tar.getmembers()
            if m.isfile() and Path(m.name).name == expected
        ]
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


def ensure_tatoeba_csv(
        name: str,
        destination: str | Path,
        max_age: timedelta = TATOEBA_DATA_MAX_AGE) -> Path:
    """Download a Tatoeba export CSV if missing or older than max_age."""
    destination = Path(destination)
    if destination.exists():
        age = datetime.now() - datetime.fromtimestamp(
            destination.stat().st_mtime)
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


def tokenize(text: str, lang: str):
    """Split a string into tokens."""
    # Is there no word breaker already set up? Instantiate it
    if lang not in _breakers:
        _breakers[lang] = (
            icu.BreakIterator.createWordInstance(icu.Locale(lang))
            )

    _breakers[lang].setText(text)
    boundaries = list(_breakers[lang])
    return [text[i:j] for i, j in zip([0] + boundaries, boundaries)]


def get_unambiguous_roots(base_forms_file: str) -> Dict[str, Dict[str, str]]:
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


def read_sentences(sentence_file: str) -> Tuple[Dict[int, Tuple[str, str]], Dict[str, Set[str]]]:
    """Read and process a sentence file.

    Paramenters
    -----------
    sentence_file: str
        name or path of a sentence file, usually sentences.csv from Tatoeba

    Returns
    -------
    Tuple[Dict[int, Tuple[str, str]], Dict[str, Set[str]]]

    A tuple with two elements:
    * a dictionary mapping a sentence ID with its language code and content
    * a dictionary mapping each language with a list of most common words

    """
    sents = reader(open(sentence_file), delimiter='\t')
    id_sents = {}  # id -> (lang, text)
    langs = set()  # set of seen lanuages
    word_counters = {}  # lang -> Counter
    for idx, [_id, lang, text] in enumerate(sents):
        if idx % 200_000 == 0:
            print(f'Read {idx} rows from the sentences CSV so far')
        if len(text) > MAX_SENTENCE_LENGTH or len(text) < 20:
            continue
        # null value for the language, ignore it
        if lang == '\\N':
            continue
        id_sents[int(_id)] = (lang, text)
        if lang not in word_counters:
            word_counters[lang] = Counter()
        word_counters[lang].update(
            [normalized(token) for token in tokenize(text, lang)]
        )
        langs.add(lang)
    print(f'Imported {len(id_sents)} sentences')
    most_commons = {}
    for lng in langs:
        # Note that in here there is an empty string,
        # that's normalized punctuation. Also, a space.
        word_counters[lng].pop('', None)
        # remove the space character
        word_counters[lng].pop('', None)
        most_commons[lng] = set(
            w for w, _ in word_counters[lng].most_common(WORD_MIN_RANK)
            )
    return id_sents, most_commons


def main_multi(sentence_file: str, link_file: str, base_forms_file: str):
    """Produce the cloze deletion cards.

    This will produce them for all the language pairs!
    """
    sentence_file = str(ensure_tatoeba_csv('sentences', sentence_file))
    link_file = str(ensure_tatoeba_csv('links', link_file))
    print(f'Processing files {sentence_file}, {link_file}, {base_forms_file}...')

    links = reader(open(link_file), delimiter='\t')

    id_sents, most_commons = read_sentences(sentence_file)
    base_forms = get_unambiguous_roots(base_forms_file)

    pairs = []
    for idx, [from_id, to_id] in enumerate(links):
        from_id = int(from_id)
        to_id = int(to_id)
        if idx % 100_000 == 0:
            print(f'Read {idx} rows from the links CSV so far')
        if from_id not in id_sents or to_id not in id_sents:
            continue
        pairs.append(
            (
                id_sents[from_id][0],  # from language
                id_sents[to_id][0],  # to language
                from_id,  # from sentence id
                to_id,  # to sentence id
                id_sents[from_id][1],  # from text
                id_sents[to_id][1],  # to text
            )
        )

    print(f'Found {len(pairs)} sentence pairs, shuffling...')
    # this is because similar sentences are inserted close in time
    # by shuffling they will be inserted in random order and an unsorted
    # select in sqlite will give them in that order in the current
    # implementation. Decent random sampling from the DB is a bit expensive
    Random(42).shuffle(pairs)
    print('Shuffled')
    out = open('universal_cards.tsv', 'w')
    out_details = open('universal_cards.jsonl', 'w')
    for idx, (
        from_lang,
        to_lang,
        from_id,
        to_id,
        from_txt,
        to_txt
            ) in enumerate(pairs):
        tokens = tokenize(to_txt, to_lang)
        # we must be sure this is always valid or the cards are wrong!
        assert to_txt == ''.join(tokens)
        cloze_idx = 1
        if idx % 50_000 == 0:
            print(f'Written {idx} cards out of {len(pairs)} so far')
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
            if (
                    to_replace_idx > 0
                    and (
                        tokens[to_replace_idx - 1].endswith('::-}}')
                        or tokens[to_replace_idx - 1].endswith(':: }}')
                        )
                    ):
                continue
            # is it an unambiguous inflected form?
            if norm_token in base_forms.get(to_lang, {}):
                if r.randint(1, HIDE_BASE_FORM_FACTOR) != 1:
                    tokens[to_replace_idx] = ''.join([
                        '{{c',
                        'XXX',
                        ':',
                        base_forms[to_lang][norm_token],
                        ':',
                        tokens[to_replace_idx],
                        '}}'
                    ])
                    cloze_idx += 1
                    continue

            # only the most common words
            if (norm_token not in most_commons[to_lang]):
                continue
            if tokens[to_replace_idx] == ' ':
                if r.randint(1, TOLERATE_SPACE_FACTOR) != 1:
                    continue
                # if the next element is a cloze, do not replace or would
                # be ambiguous for the user
                if (to_replace_idx < len(tokens) - 1
                        and tokens[to_replace_idx + 1].startswith('{{')):
                    continue
            # ignore forbidden words
            if tokens[to_replace_idx] in FORBIDDEN_CLOZE_TOKENS:
                continue
            tokens[to_replace_idx] = ''.join([
                '{{c',
                'XXX',
                '::',
                tokens[to_replace_idx],
                '}}'
            ])
            cloze_idx += 1
            if cloze_idx > MAX_CLOZES:
                continue

            if r.randint(1, EMPTY_CLOZE_FACTOR) == 1:
                to_insert_idx = r.randint(0, len(tokens) - 1)
                # do it only if there'not a cloze on the right
                # otherwise the user has no way to know this is a fake one
                # an empty cloze must not be right before a cloze, nor right
                # after another empty cloze (it would then be before the new one)
                after_empty = (
                    to_insert_idx > 0
                    and tokens[to_insert_idx - 1].endswith(('::-}}', ':: }}'))
                )
                if not after_empty and not tokens[to_insert_idx].startswith('{{'):
                    tokens.insert(
                        to_insert_idx,
                        '{{cXXX::-}}'
                    )
                    cloze_idx += 1
                    if cloze_idx > MAX_CLOZES:
                        continue

            if r.randint(0, ANOTHER_CLOZE_FACTOR) == 0:
                continue
            break

        if cloze_idx == 1:
            continue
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

        out_details.write(json.dumps(dict(
            from_lang=from_lang,
            to_lang=to_lang,
            from_id=from_id,
            to_id=to_id,
            from_txt=from_txt,
            original_txt=to_txt,
            resulting_tokens=tokens,
        )))
        out_details.write('\n')
    out.close()
    out_details.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Generate grammar quiz cards from Tatoeba exports.')
    parser.add_argument(
        'files',
        nargs='*',
        help='base forms JSONL file, or sentences CSV, links CSV and base forms JSONL',
    )
    args = parser.parse_args()
    if len(args.files) == 0:
        sentences, links, base_forms = (
            'sentences.csv', 'links.csv', 'base_forms.jsonl')
    elif len(args.files) == 1:
        sentences, links, base_forms = (
            'sentences.csv', 'links.csv', args.files[0])
    elif len(args.files) == 3:
        sentences, links, base_forms = args.files
    else:
        parser.error(
            'Provide the base forms JSONL file, '
            'or sentences CSV, links CSV and base forms JSONL')
    main_multi(sentences, links, base_forms)
