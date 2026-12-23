import importlib.util
import json
import sqlite3
import types
from pathlib import Path

GENERATE_PATH = Path(__file__).resolve().parent.parent / 'scripts' / 'generate_cards' / 'generate.py'


def _load_generate() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location('generate_cards_under_test', GENERATE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_empty_cloze_never_inserted_before_a_cloze(tmp_path, monkeypatch):
    generate = _load_generate()
    # always try to add an empty cloze, so the insertion logic is exercised
    monkeypatch.setattr(generate, 'EMPTY_CLOZE_FACTOR', 1)
    monkeypatch.chdir(tmp_path)

    # half of the sentences end with a common word, so that a cloze can be
    # the last token and the insertion at the end of the sentence is exercised
    sentences = [
        f'{i}\teng\tthe cat sat on the mat number {i} ' + ('today' if i % 2 else 'and the') for i in range(1, 301)
    ]
    (tmp_path / 'sentences.csv').write_text('\n'.join(sentences) + '\n', encoding='utf-8')
    (tmp_path / 'links.csv').write_text('\n'.join(f'{i}\t{i}' for i in range(1, 301)) + '\n', encoding='utf-8')
    (tmp_path / 'base_forms.jsonl').write_text('', encoding='utf-8')

    generate.main_multi(
        str(tmp_path / 'sentences.csv'),
        str(tmp_path / 'links.csv'),
        str(tmp_path / 'base_forms.jsonl'),
    )

    cards = [json.loads(line) for line in (tmp_path / 'universal_cards.jsonl').read_text(encoding='utf-8').splitlines()]
    assert cards, 'no cards were generated'
    checked_empty = 0
    for card in cards:
        tokens = card['resulting_tokens']
        for i, token in enumerate(tokens[:-1]):
            if token.endswith('::-}}'):
                checked_empty += 1
                # the second rule: an empty cloze must not be placed right
                # after another empty cloze. Checked first so that this case
                # is reported on its own; it is also a cloze, so the check
                # below would fire too, the message names both
                assert not tokens[i + 1].endswith('::-}}'), (
                    'empty cloze inserted before a cloze (directly after an empty cloze): ' + ' '.join(tokens)
                )
                assert not tokens[i + 1].startswith('{{'), 'empty cloze inserted before a cloze: ' + ' '.join(tokens)
    # make sure the test actually exercised empty clozes
    assert checked_empty > 0
    # and that some sentence ends with a cloze, the case the removed
    # end-of-sentence exception used to allow
    assert any(card['resulting_tokens'][-1].startswith('{{') for card in cards), 'no card ends with a cloze'


def test_tokenize_preserves_text_and_punctuation_across_languages():
    generate = _load_generate()
    samples = [
        ('eng', "A self-made rabbit, isn't it?"),
        ('deu', 'Das ist ein Beispiel — oder?'),
        ('spa', '¿Hablas español?'),
        ('ara', 'مرحبا بالعالم!'),
        ('heb', 'שלום עולם!'),
        ('rus', 'Привет, мир!'),
        ('kor', '안녕하세요 세계!'),
        ('tha', 'สวัสดีชาวโลก!'),
    ]
    for lang, text in samples:
        tokens = generate.tokenize(text, lang)
        assert tokens
        assert all(tokens)
        assert ''.join(tokens) == text

    english_tokens = generate.tokenize('Hello world!', 'eng')
    assert ' ' in english_tokens
    assert '!' in english_tokens


def test_tokenize_segments_chinese_and_japanese_words():
    generate = _load_generate()

    chinese = '今天６月１８号，也是Muiriel的生日！'
    chinese_tokens = generate.tokenize(chinese, 'cmn')
    assert ''.join(chinese_tokens) == chinese
    assert '今天' in chinese_tokens
    assert 'Muiriel' in chinese_tokens
    assert '，' in chinese_tokens
    assert '！' in chinese_tokens
    assert len(chinese_tokens) < len(chinese)

    japanese = '私は日本語を勉強しています。'
    japanese_tokens = generate.tokenize(japanese, 'jpn')
    assert ''.join(japanese_tokens) == japanese
    assert '日本語' in japanese_tokens
    assert '。' in japanese_tokens
    assert len(japanese_tokens) < len(japanese)


def test_sentence_store_handles_sparse_ids_and_filters(tmp_path):
    generate = _load_generate()
    long_sentence = 'This is a sufficiently long English sentence.'
    short_sentence = 'Too short'
    sentence_file = tmp_path / 'sentences.csv'
    sentence_file.write_text(
        '\n'.join(
            [
                f'5\teng\t{long_sentence}',
                f'10\teng\t{short_sentence}',
                f'20\t\\N\t{long_sentence}',
                '30\tdeu\tEiner dieser Sätze ist lang genug für den Test.',
            ]
        )
        + '\n',
        encoding='utf-8',
    )

    store, sentences_by_language = generate.build_sentence_store(sentence_file, tmp_path / 'sentences.bin')
    try:
        assert store.get(5) == ('eng', long_sentence)
        assert store.get(30) == ('deu', 'Einer dieser Sätze ist lang genug für den Test.')
        assert store.get(10) is None
        assert store.get(20) is None
        assert store.get(999) is None
        assert list(sentences_by_language['eng']) == [5]
        assert list(sentences_by_language['deu']) == [30]
    finally:
        store.close()


def test_partition_links_preserves_every_link(tmp_path, monkeypatch):
    generate = _load_generate()
    monkeypatch.setattr(generate, 'LINK_PARTITIONS', 4)
    links = [(i, i + 1000) for i in range(1, 101)]
    link_file = tmp_path / 'links.csv'
    link_file.write_text('\n'.join(f'{a}\t{b}' for a, b in links) + '\n', encoding='utf-8')

    bucket_paths = generate.partition_links(str(link_file), tmp_path)

    assert len(bucket_paths) == 4
    partitioned = []
    for path in bucket_paths:
        for line in path.read_text(encoding='utf-8').splitlines():
            a, b = line.split('\t')
            partitioned.append((int(a), int(b)))
    assert sorted(partitioned) == sorted(links)


def test_generated_cards_include_english_cefr_levels(tmp_path, monkeypatch):
    generate = _load_generate()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(generate, 'EMPTY_CLOZE_FACTOR', 1)

    sentences = [f'{i}\teng\tthe cat sat on the mat number {i} today' for i in range(1, 201)]
    (tmp_path / 'sentences.csv').write_text('\n'.join(sentences) + '\n', encoding='utf-8')
    (tmp_path / 'links.csv').write_text('\n'.join(f'{i}\t{i}' for i in range(1, 201)) + '\n', encoding='utf-8')
    (tmp_path / 'base_forms.jsonl').write_text('', encoding='utf-8')
    cefr_path = tmp_path / 'english_cefr.sqlite'
    conn = sqlite3.connect(cefr_path)
    conn.execute(
        'CREATE TABLE sentence_cefr (sentence_id INTEGER PRIMARY KEY, text_hash TEXT NOT NULL, cefr_level TEXT)'
    )
    conn.executemany(
        'INSERT INTO sentence_cefr VALUES (?, ?, ?)',
        [(i, 'hash', 'A1' if i % 2 else 'B1') for i in range(1, 201)],
    )
    conn.commit()
    conn.close()

    generate.main_multi(
        str(tmp_path / 'sentences.csv'),
        str(tmp_path / 'links.csv'),
        str(tmp_path / 'base_forms.jsonl'),
        str(cefr_path),
    )

    cards = [json.loads(line) for line in (tmp_path / 'universal_cards.jsonl').read_text(encoding='utf-8').splitlines()]
    assert cards
    assert all(card['from_cefr'] == ('A1' if card['from_id'] % 2 else 'B1') for card in cards)
