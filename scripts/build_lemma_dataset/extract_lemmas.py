import argparse
import gzip
import json
from collections.abc import Iterable, Iterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import IO, Any
from urllib.request import urlopen

# From Wiktionary name to ISO 3-letter code used by Tatoeba
WIKTIONARY_NAME_ISO_MAP = {
    'Afrikaans': 'afr',
    'Albanian': 'sqi',
    'Ancient Greek': 'grc',
    'Arabic': 'ara',
    'Armenian': 'hye',
    'Asturian': 'ast',
    'Azerbaijani': 'aze',
    'Basque': 'eus',
    'Bulgarian': 'bul',
    'Catalan': 'cat',
    'Cebuano': 'ceb',
    'Chichewa': 'nya',
    'Cimbrian': '',
    'Classical Nahuatl': 'nah',
    'Classical Syriac': 'syc',
    'Cornish': 'cor',
    'Czech': 'ces',
    'Danish': 'dan',
    'Dutch': 'nld',
    'Emilian': 'egl',
    'English': 'eng',
    'Esperanto': 'epo',
    'Estonian': 'est',
    'Faroese': 'fao',
    'Finnish': 'fin',
    'French': 'fra',
    'Friulian': 'fur',
    'Galician': 'glg',
    'Georgian': 'kat',
    'German': 'deu',
    'German Low German': 'nds',
    'Gothic': 'got',
    'Greek': 'ell',
    'Greenlandic': 'kal',
    'Hebrew': 'heb',
    'Hindi': 'hin',
    'Hungarian': 'hun',
    'Hunsrik': 'hrx',
    'Icelandic': 'isl',
    'Ido': 'ido',
    'Interlingua': 'ina',
    'Irish': 'gle',
    'Italian': 'ita',
    'Japanese': 'jpn',
    'Kurdish': 'kur',
    'Ladin': 'lld',
    'Latin': 'lat',
    'Latvian': 'lvs',
    'Ligurian': 'lij',
    'Lithuanian': 'lit',
    'Livonian': 'liv',
    'Low German': 'nds',
    'Lower Sorbian': 'dsb',
    'Luxembourgish': 'ltz',
    'Macedonian': 'mkd',
    'Maltese': 'mlt',
    'Manx': 'glv',
    'Mapudungun': '',
    'Middle Dutch': '',
    'Middle English': 'enm',
    'Middle French': 'frm',
    'Moksha': 'mdf',
    'Mongolian': 'mon',
    'Moroccan Arabic': 'ary',
    'Navajo': 'nav',
    'Neapolitan': '',
    'Norman': '',
    'Northern Sami': 'sme',
    'Norwegian Bokmål': 'nob',
    'Norwegian Nynorsk': 'nno',
    'Occitan': 'oci',
    'Old Armenian': '',
    'Old Church Slavonic': '',
    'Old English': 'ang',
    'Old French': 'fro',
    'Old Irish': '',
    'Old Norse': 'non',
    'Old Spanish': 'osp',
    'Pali': '',
    'Pennsylvania German': 'pdc',
    'Persian': 'pes',
    'Polish': 'pol',
    'Portuguese': 'por',
    'Romanian': 'ron',
    'Romansch': 'roh',
    'Russian': 'rus',
    'Sanskrit': 'san',
    'Scots': 'sco',
    'Scottish Gaelic': 'gla',
    'Serbo-Croatian': '',
    'Sicilian': 'scn',
    'Slovak': 'slk',
    'Slovene': 'slv',
    'Spanish': 'spa',
    'Swahili': 'swh',
    'Swedish': 'swe',
    'Tagalog': 'tgl',
    'Telugu': 'tel',
    'Tetelcingo Nahuatl': '',
    'Thai': 'tha',
    'Translingual': '',
    'Turkish': 'tur',
    'Ukrainian': 'ukr',
    'Uyghur': 'uig',
    'Venetian': 'vec',
    'Veps': 'vep',
    'Vilamovian': '',
    'Volapük': 'vol',
    'Welsh': 'cym',
    'West Frisian': 'fry',
    'Westrobothnian': '',
    'Yiddish': 'yid',
    'Zulu': 'zul',
}

RAW_WIKTEXTRACT_URL = 'https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz'
RAW_WIKTEXTRACT_FILENAME = 'raw-wiktextract-data.jsonl.gz'
WIKTEXTRACT_DATA_MAX_AGE = timedelta(days=30)

# Fields used by modern Wiktextract to point an inflected entry to its base word(s).
# The older names are still accepted so historical extracts remain usable.
# Alternative-form links ("alt_of") are intentionally ignored: they often point
# unrelated words to phrases and produce misleading cloze hints.
BASE_FORM_FIELDS = ('form_of', 'inflection_of', 'complex_inflection_of')


def _download_url(url: str, destination: Path) -> None:
    print(f'Downloading {url} to {destination}...')
    temporary = destination.with_name(destination.name + '.part')
    try:
        with urlopen(url, timeout=60) as response, temporary.open('wb') as out:
            content_length = response.headers.get('Content-Length')
            total = int(content_length) if content_length else None
            downloaded = 0
            next_report = 100 * 1024 * 1024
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
                    next_report += 100 * 1024 * 1024
        temporary.replace(destination)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    print(f'Downloaded {destination}')


def ensure_wiktextract_data(
    destination: str | Path = RAW_WIKTEXTRACT_FILENAME,
    max_age: timedelta = WIKTEXTRACT_DATA_MAX_AGE,
    url: str = RAW_WIKTEXTRACT_URL,
) -> Path:
    """Download the raw Wiktextract extract when missing or older than max_age."""
    destination = Path(destination)
    if destination.exists():
        age = datetime.now() - datetime.fromtimestamp(destination.stat().st_mtime)
        if age <= max_age:
            print(f'{destination} is up to date, reusing cached Wiktextract data')
            return destination
        print(f'{destination} is older than {max_age}, downloading a fresh copy...')
    else:
        print(f'{destination} not found, downloading...')
    destination.parent.mkdir(parents=True, exist_ok=True)
    _download_url(url, destination)
    return destination


def open_wiktextract(path: str | Path) -> IO[str]:
    """Open a plain or gzip-compressed Wiktextract JSONL file."""
    path = Path(path)
    if path.suffix == '.gz':
        return gzip.open(path, 'rt', encoding='utf-8')
    return path.open(encoding='utf-8')


def _reference_words(value: Any) -> Iterator[str]:
    """Yield base words from a Wiktextract reference field or template list."""
    if value is None:
        return
    if isinstance(value, dict):
        items: Iterable[Any] = [value]
    elif isinstance(value, list):
        items = value
    else:
        items = [value]
    for item in items:
        if isinstance(item, str):
            word = item
        elif isinstance(item, dict):
            # Modern entries use "word"; old complex templates used "2".
            word = item.get('word') or item.get('2')
        else:
            continue
        if isinstance(word, str) and word:
            yield word


FormMap = dict[str, dict[str, str | set[str]]]


def _add_unique(mapping: dict[str, str | set[str]], key: str, value: str) -> None:
    existing = mapping.get(key)
    if existing is None:
        mapping[key] = value
    elif isinstance(existing, str):
        if existing != value:
            mapping[key] = {existing, value}
    else:
        existing.add(value)


def _sorted_values(value: str | set[str]) -> list[str]:
    if isinstance(value, str):
        return [value]
    return sorted(value)


def _base_words(entry: dict[str, Any]) -> set[str]:
    bases: set[str] = set()
    for field in BASE_FORM_FIELDS:
        bases.update(_reference_words(entry.get(field)))
    senses = entry.get('senses') or []
    if not isinstance(senses, list):
        return bases
    for sense in senses:
        if not isinstance(sense, dict):
            continue
        for field in BASE_FORM_FIELDS:
            bases.update(_reference_words(sense.get(field)))
    return bases


def extract_lemmas(
    wiktextract: str | Path,
    output_dir: str | Path = '.',
    base_forms_name: str = 'base_forms.jsonl',
    inflections_name: str = 'inflections.jsonl',
    unused_name: str | None = None,
) -> tuple[Path, Path]:
    """Extract base forms and inflections from a Wiktextract JSONL extract.

    Only languages mapped to Tatoeba ISO 639-3 codes are retained.
    Returns the paths of the generated base-forms and inflections files.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    base_forms_path = output_dir / base_forms_name
    inflections_path = output_dir / inflections_name
    unused_path = output_dir / unused_name if unused_name else None

    base_forms: FormMap = {}
    inflections: FormMap = {}
    unused: IO[str] | None = unused_path.open('w', encoding='utf-8') if unused_path else None
    try:
        with open_wiktextract(wiktextract) as wikt:
            for i, line in enumerate(wikt):
                if i % 100_000 == 0:
                    print(f'Processed {i} entries so far...')
                obj = json.loads(line)
                lang_name = obj.get('lang')
                if not isinstance(lang_name, str):
                    continue
                lang = WIKTIONARY_NAME_ISO_MAP.get(lang_name)
                if not lang:
                    continue
                word = obj.get('word')
                if not isinstance(word, str) or not word:
                    continue
                bases = _base_words(obj)
                if bases:
                    lang_base_forms = base_forms.setdefault(lang, {})
                    lang_inflections = inflections.setdefault(lang, {})
                    for base in bases:
                        _add_unique(lang_base_forms, word, base)
                        _add_unique(lang_inflections, base, word)
                elif unused is not None:
                    unused.write(line if line.endswith('\n') else line + '\n')
    finally:
        if unused is not None:
            unused.close()

    with base_forms_path.open('w', encoding='utf-8') as of:
        for lang, lang_base_forms in base_forms.items():
            print(f'Language {lang} has {len(lang_base_forms)} base forms')
            for word, bases in lang_base_forms.items():
                of.write(
                    json.dumps(
                        {
                            'lang': lang,
                            'word': word,
                            'base_forms': _sorted_values(bases),
                        },
                        ensure_ascii=False,
                    )
                )
                of.write('\n')

    with inflections_path.open('w', encoding='utf-8') as of:
        for lang, lang_inflections in inflections.items():
            print(f'Language {lang} has {len(lang_inflections)} inflections')
            for base, forms in lang_inflections.items():
                of.write(
                    json.dumps(
                        {
                            'lang': lang,
                            'word': base,
                            'inflections': _sorted_values(forms),
                        },
                        ensure_ascii=False,
                    )
                )
                of.write('\n')
    return base_forms_path, inflections_path


def main(
    wiktextract: str | None = None,
    output_dir: str | Path = '.',
    max_age: timedelta = WIKTEXTRACT_DATA_MAX_AGE,
    write_unused: bool = False,
) -> tuple[Path, Path]:
    output_dir = Path(output_dir)
    if wiktextract is None:
        wiktextract_path = ensure_wiktextract_data(
            output_dir / RAW_WIKTEXTRACT_FILENAME,
            max_age=max_age,
        )
    else:
        wiktextract_path = Path(wiktextract)
        if not wiktextract_path.exists():
            raise FileNotFoundError(
                f'Wiktextract input {wiktextract_path} does not exist. '
                'Omit the input path to download and cache the raw extract automatically.'
            )
    return extract_lemmas(
        wiktextract_path,
        output_dir=output_dir,
        unused_name='unused.jsonl' if write_unused else None,
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Build Tatoeba base-forms data from a Wiktextract raw extract.')
    parser.add_argument(
        'wiktextract',
        nargs='?',
        default=None,
        help=(f'raw Wiktextract JSONL or JSONL.gz file; if omitted, download and cache {RAW_WIKTEXTRACT_URL}'),
    )
    parser.add_argument(
        '--output-dir',
        default='.',
        help='directory for generated JSONL files and the cached raw extract (default: current directory)',
    )
    parser.add_argument(
        '--max-age-days',
        type=float,
        default=WIKTEXTRACT_DATA_MAX_AGE.total_seconds() / 86400,
        help='re-download a cached raw extract older than this many days (default: 30)',
    )
    parser.add_argument(
        '--write-unused',
        action='store_true',
        help='also write unused.jsonl with mapped-language entries that had no base forms',
    )
    args = parser.parse_args()
    main(
        args.wiktextract,
        output_dir=args.output_dir,
        max_age=timedelta(days=args.max_age_days),
        write_unused=args.write_unused,
    )
