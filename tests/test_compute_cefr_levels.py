import importlib.util
import sqlite3
import types
from pathlib import Path

COMPUTE_PATH = Path(__file__).resolve().parent.parent / 'scripts' / 'build_cefr_levels' / 'compute_cefr_levels.py'


def _load_compute() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location('compute_cefr_levels_under_test', COMPUTE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_computes_caches_and_recomputes_changed_english_sentences(tmp_path):
    compute = _load_compute()
    sentences = tmp_path / 'sentences.csv'
    sentences.write_text(
        """1\teng\tHello world.
2\tdeu\tDas ist ein Beispiel.
3\teng\tThe cat is on the table.
""",
        encoding='utf-8',
    )
    output = tmp_path / 'english_cefr.sqlite'
    calls: list[str] = []

    def scorer(texts: list[str]) -> list[str | None]:
        calls.extend(texts)
        return ['A1' if 'Hello' in text else 'B1' for text in texts]

    first = compute.compute_cefr_levels(sentences, output, scorer, batch_size=1)
    assert first == {'total': 2, 'reused': 0, 'processed': 2, 'levels': {'A1': 1, 'B1': 1}}
    assert calls == ['Hello world.', 'The cat is on the table.']

    conn = sqlite3.connect(output)
    rows = conn.execute('SELECT sentence_id, cefr_level FROM sentence_cefr ORDER BY sentence_id').fetchall()
    conn.close()
    assert rows == [(1, 'A1'), (3, 'B1')]

    calls.clear()
    second = compute.compute_cefr_levels(sentences, output, scorer, batch_size=1)
    assert second == {'total': 2, 'reused': 2, 'processed': 0, 'levels': {}}
    assert calls == []

    sentences.write_text(
        """1\teng\tHello world.
2\tdeu\tDas ist ein Beispiel.
3\teng\tThe cat is on the mat.
""",
        encoding='utf-8',
    )
    third = compute.compute_cefr_levels(sentences, output, scorer, batch_size=1)
    assert third == {'total': 2, 'reused': 1, 'processed': 1, 'levels': {'B1': 1}}
    assert calls == ['The cat is on the mat.']
