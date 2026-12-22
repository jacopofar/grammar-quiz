import importlib.util
import json
import re
import sys
import types
from pathlib import Path

import pytest

GENERATE_PATH = (
    Path(__file__).resolve().parent.parent
    / 'scripts' / 'generate_cards' / 'generate.py'
)


def _load_generate():
    """Import generate.py, falling back to a per-character icu stub.

    generate.py needs PyICU only for word breaking. If it is missing, a stub
    that splits text into single characters keeps the cloze logic testable.
    """
    try:
        import icu  # noqa: F401
    except ImportError:
        class _BreakIterator:
            def setText(self, text):
                self._len = len(text)

            def __iter__(self):
                return iter(range(1, self._len + 1))

        stub = types.ModuleType('icu')
        stub.BreakIterator = types.SimpleNamespace(
            createWordInstance=lambda locale: _BreakIterator())
        stub.Locale = lambda name: name
        sys.modules['icu'] = stub
    spec = importlib.util.spec_from_file_location(
        'generate_cards_under_test', GENERATE_PATH)
    module = importlib.util.module_from_spec(spec)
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
        f'{i}\teng\tthe cat sat on the mat number {i} '
        + ('today' if i % 2 else 'and the')
        for i in range(1, 301)
    ]
    (tmp_path / 'sentences.csv').write_text(
        '\n'.join(sentences) + '\n', encoding='utf-8')
    (tmp_path / 'links.csv').write_text(
        '\n'.join(f'{i}\t{i}' for i in range(1, 301)) + '\n',
        encoding='utf-8')
    (tmp_path / 'base_forms.jsonl').write_text('', encoding='utf-8')

    generate.main_multi(
        str(tmp_path / 'sentences.csv'),
        str(tmp_path / 'links.csv'),
        str(tmp_path / 'base_forms.jsonl'),
    )

    cards = [
        json.loads(line)
        for line in (tmp_path / 'universal_cards.jsonl')
        .read_text(encoding='utf-8').splitlines()
    ]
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
                    'empty cloze inserted before a cloze '
                    '(directly after an empty cloze): '
                    + ' '.join(tokens)
                )
                assert not tokens[i + 1].startswith('{{'), (
                    'empty cloze inserted before a cloze: '
                    + ' '.join(tokens)
                )
    # make sure the test actually exercised empty clozes
    assert checked_empty > 0
    # and that some sentence ends with a cloze, the case the removed
    # end-of-sentence exception used to allow
    assert any(
        card['resulting_tokens'][-1].startswith('{{') for card in cards
    ), 'no card ends with a cloze'
