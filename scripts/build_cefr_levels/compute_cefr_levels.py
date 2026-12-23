import argparse
import csv
import hashlib
import importlib
import json
import logging
import sqlite3
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s')

ABBREVIATION_MAPPING = {
    "'m": 'am',
    "'s": 'is',
    "'re": 'are',
    "'ve": 'have',
    "'d": 'had',
    "n't": 'not',
    "'ll": 'will',
}

# Same entity types skipped by the reference tatoeba-rank-show analyzer.
ENTITY_TYPES_TO_SKIP = {
    'QUANTITY',
    'MONEY',
    'LANGUAGE',
    'LAW',
    'WORK_OF_ART',
    'PRODUCT',
    'GPE',
    'ORG',
    'FAC',
    'PERSON',
}


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]


def build_scorer() -> Callable[[list[str]], list[str | None]]:
    """Build a batch scorer using the same spaCy/cefrpy logic as tatoeba-rank-show."""
    spacy = importlib.import_module('spacy')
    cefrpy = importlib.import_module('cefrpy')

    try:
        nlp = spacy.load('en_core_web_sm')
    except OSError as exc:
        raise SystemExit(
            'Could not load spaCy model en_core_web_sm. Run this script through the build_cefr_levels uv project.'
        ) from exc
    nlp.select_pipes(enable=['tok2vec', 'tagger', 'attribute_ruler', 'ner'])
    analyzer = cefrpy.CEFRSpaCyAnalyzer(
        entity_types_to_skip=ENTITY_TYPES_TO_SKIP,
        abbreviation_mapping=ABBREVIATION_MAPPING,
    )
    cefr_level = cefrpy.CEFRLevel

    def score_batch(texts: list[str]) -> list[str | None]:
        levels: list[str | None] = []
        for doc in nlp.pipe(texts, batch_size=64):
            tokens = analyzer.analyze_doc(doc)
            max_level = 0.0
            for token in tokens:
                _, _, is_skipped, level, _, _ = token
                if not is_skipped and level:
                    max_level = max(max_level, level)
            levels.append(str(cefr_level(round(max_level))) if max_level else None)
        return levels

    return score_batch


def _init_cache(conn: sqlite3.Connection) -> None:
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sentence_cefr (
            sentence_id INTEGER PRIMARY KEY,
            text_hash   TEXT NOT NULL,
            cefr_level  TEXT
        )
        """
    )
    conn.commit()


def compute_cefr_levels(
    sentence_file: str | Path,
    output_path: str | Path,
    score_batch: Callable[[list[str]], list[str | None]],
    language: str = 'eng',
    recompute: bool = False,
    batch_size: int = 64,
) -> dict[str, Any]:
    """Cache CEFR levels for sentences of the requested language in a SQLite file."""
    sentence_file = Path(sentence_file)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(output_path)
    try:
        _init_cache(conn)
        cached: dict[int, str] = {}
        if not recompute:
            for sentence_id, cached_hash in conn.execute('SELECT sentence_id, text_hash FROM sentence_cefr'):
                cached[int(sentence_id)] = str(cached_hash)

        pending: list[tuple[int, str, str]] = []
        counts: Counter[str] = Counter()
        total = 0
        reused = 0
        processed = 0
        started = time.monotonic()
        last_report = started

        def flush() -> None:
            nonlocal processed, last_report
            if not pending:
                return
            levels = score_batch([text for _, text, _ in pending])
            if len(levels) != len(pending):
                raise RuntimeError('CEFR scorer returned a different number of levels than sentences')
            with conn:
                for (sentence_id, _, hash_), level in zip(pending, levels):
                    conn.execute(
                        """
                        INSERT INTO sentence_cefr (sentence_id, text_hash, cefr_level)
                        VALUES (?, ?, ?)
                        ON CONFLICT(sentence_id) DO UPDATE SET
                            text_hash = excluded.text_hash,
                            cefr_level = excluded.cefr_level
                        """,
                        (sentence_id, hash_, level),
                    )
                    counts[level if level is not None else 'N/A'] += 1
            processed += len(pending)
            pending.clear()
            now = time.monotonic()
            if now - last_report >= 60 or processed % 10_000 == 0:
                elapsed = max(now - started, 0.001)
                logger.info(
                    'Processed %d English sentences (%d reused, %d computed, %.1f sentences/s)',
                    total,
                    reused,
                    processed,
                    processed / elapsed,
                )
                last_report = now

        with sentence_file.open(encoding='utf-8', newline='') as source:
            for row in csv.reader(source, delimiter='\t'):
                if len(row) < 3 or row[1] != language:
                    continue
                sentence_id = int(row[0])
                text = row[2]
                total += 1
                current_hash = text_hash(text)
                if not recompute and cached.get(sentence_id) == current_hash:
                    reused += 1
                    continue
                pending.append((sentence_id, text, current_hash))
                if len(pending) >= batch_size:
                    flush()
        flush()
        logger.info(
            'CEFR level cache complete: %d English sentences, %d reused, %d computed; levels: %s',
            total,
            reused,
            processed,
            json.dumps(dict(sorted(counts.items()))),
        )
        return {
            'total': total,
            'reused': reused,
            'processed': processed,
            'levels': dict(counts),
        }
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description='Assign CEFR levels to English Tatoeba sentences.')
    parser.add_argument('sentences', nargs='?', default='sentences.csv', help='Tatoeba sentences CSV')
    parser.add_argument('--output', default='english_cefr.sqlite', help='SQLite cache to create/update')
    parser.add_argument('--language', default='eng', help='Tatoeba language code to process (default: eng)')
    parser.add_argument('--recompute', action='store_true', help='recompute levels even when cached')
    args = parser.parse_args()

    score_batch = build_scorer()
    compute_cefr_levels(
        args.sentences,
        args.output,
        score_batch,
        language=args.language,
        recompute=args.recompute,
    )


if __name__ == '__main__':
    main()
