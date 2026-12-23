import logging
import os
import sqlite3

import pytest
from fastapi.testclient import TestClient

from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def test_get_languages(client):
    languages = client.get('/languages').json()
    assert len(languages['languages']) > 0
    assert 'iso693_3' in languages['languages'][0]
    # the codes are always 3 letters
    assert len(languages['languages'][0]['iso693_3']) == 3
    assert 'name' in languages['languages'][0]
    assert 'sentence_count' in languages['languages'][0]
    assert isinstance(languages['languages'][0]['sentence_count'], int)


def test_draw_cards_logs_request_filter_and_result(client, caplog):
    caplog.set_level(logging.INFO)

    response = client.post(
        '/draw_cards',
        json={'target_lang': 'deu', 'source_langs': ['eng'], 'cefr_levels': ['A1']},
    )

    assert response.status_code == 200
    assert 'draw_cards requested: target=deu sources=eng cefr_levels=A1 user=1' in caplog.text
    assert 'draw_cards retrieved: target=deu sources=eng cefr_levels=A1' in caplog.text
    assert 'new=0 due=0 total=0' in caplog.text


def test_draw_cards(client):
    response = client.post(
        '/draw_cards',
        json={
            'target_lang': 'deu',
            'source_langs': ['eng', 'jap'],
        },
    )
    assert len(response.json()) == 10
    card = response.json()[0]
    assert 'to_text' in card
    # at least an ideogram or a letter!
    assert len(card['to_text']) > 1
    assert 'from_text' in card
    # at least an ideogram or a letter!
    assert len(card['from_text']) > 1


def test_answer_then_redraw(client):
    initial_cards = client.post(
        '/draw_cards',
        json={
            'target_lang': 'deu',
            'source_langs': ['eng', 'jap'],
        },
    )
    second_draw = client.post(
        '/draw_cards',
        json={
            'target_lang': 'deu',
            'source_langs': ['eng', 'jap'],
        },
    )
    # drawing the cards is not affecting their availability
    assert len(initial_cards.json()) > 1
    assert len(initial_cards.json()) == len(second_draw.json())

    card1 = second_draw.json()[0]
    card2 = second_draw.json()[1]

    # send a correct answer
    ok_response = client.post(
        '/register_answer',
        json={
            'from_id': card1['from_id'],
            'to_id': card1['to_id'],
            'expected_answers': ['SOME', 'token'],
            'given_answers': ['some', 'token'],
            'correct': True,
            'repetition': False,
        },
    )
    assert ok_response.json() == 'OK'
    # send a wrong answer
    ok_response = client.post(
        '/register_answer',
        json={
            'from_id': card2['from_id'],
            'to_id': card2['to_id'],
            'expected_answers': ['another', 'token'],
            'given_answers': ['wrong', 'stuff'],
            'correct': False,
            'repetition': False,
        },
    )
    assert ok_response.json() == 'OK'
    draw_after = client.post(
        '/draw_cards',
        json={
            'target_lang': 'deu',
            'source_langs': ['eng', 'jap'],
        },
    )
    cards = [(card['from_id'], card['to_id']) for card in draw_after.json()]
    # they are, because the test user is anonymous and so is stateless
    # # the answers we already sent are not in the new selection
    assert (card1['from_id'], card1['to_id']) in cards
    assert (card2['from_id'], card2['to_id']) in cards


def _insert_cards(conn, from_lang, to_lang, base_id, count, from_cefr=None):
    cards = [
        (
            from_lang,
            to_lang,
            base_id + idx,
            base_id + 1000 + idx,
            'from text',
            'original text',
            '["token"]',
            from_cefr,
        )
        for idx in range(count)
    ]
    conn.executemany(
        """
        INSERT INTO card (
            from_lang, to_lang, from_id, to_id, from_txt, original_txt, to_tokens, from_cefr
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        cards,
    )
    return [(base_id + idx, base_id + 1000 + idx) for idx in range(count)]


def test_due_cards_are_capped_filtered_and_deterministically_ordered(client):
    conn = sqlite3.connect(os.environ['SQLITE_DB_PATH'])
    conn.execute('PRAGMA foreign_keys=ON')
    try:
        due_pairs = _insert_cards(conn, 0, 6, 9_000_000, 25)  # ara -> ita
        filtered_pairs = _insert_cards(conn, 1, 6, 9_001_000, 3)  # eng -> ita
        conn.commit()
        response = client.post(
            '/register_user',
            json={'username': 'duecapuser', 'password': 'duecappassword'},
        )
        assert response.status_code == 200
        account_id = client.get('/login/whoami').json()['id']
        conn.executemany(
            """
            INSERT INTO card_user_state (
                from_id, to_id, account_id, next_review, i_factor, ef_factor
            ) VALUES (?, ?, ?, '2000-01-01 00:00:00', 1, 2.5)
            """,
            [(from_id, to_id, account_id) for from_id, to_id in due_pairs + filtered_pairs],
        )
        conn.commit()

        cards = client.post(
            '/draw_cards',
            json={'target_lang': 'ita', 'source_langs': ['ara']},
        ).json()
    finally:
        conn.execute(
            'DELETE FROM card_user_state WHERE account_id = (SELECT id FROM account_internal WHERE username = ?)',
            ('duecapuser',),
        )
        conn.execute('DELETE FROM card WHERE from_id BETWEEN 9000000 AND 9001999')
        conn.commit()
        conn.close()

    assert len(cards) == 20
    assert [card['from_id'] for card in cards] == list(range(9_000_000, 9_000_020))
    assert all(card['from_language_code'] == 'ara' for card in cards)
    assert all(card['to_language_code'] == 'ita' for card in cards)


def test_new_cards_are_capped_and_deterministically_ordered(client):
    conn = sqlite3.connect(os.environ['SQLITE_DB_PATH'])
    conn.execute('PRAGMA foreign_keys=ON')
    try:
        _insert_cards(conn, 6, 5, 9_100_000, 25)  # ita -> spa
        conn.commit()
        cards = client.post(
            '/draw_cards',
            json={'target_lang': 'spa', 'source_langs': ['ita']},
        ).json()
    finally:
        conn.execute('DELETE FROM card WHERE from_id BETWEEN 9100000 AND 9100999')
        conn.commit()
        conn.close()

    assert len(cards) == 20
    assert [card['from_id'] for card in cards] == list(range(9_100_000, 9_100_020))


def test_cefr_filter_applies_to_english_source_cards(client):
    conn = sqlite3.connect(os.environ['SQLITE_DB_PATH'])
    conn.execute('PRAGMA foreign_keys=ON')
    try:
        for idx, level in enumerate(('A1', 'A2', 'B1', None)):
            _insert_cards(conn, 1, 5, 9_200_000 + idx, 1, from_cefr=level)  # eng -> spa
        _insert_cards(conn, 0, 5, 9_201_000, 1)  # ara -> spa
        conn.commit()

        filtered = client.post(
            '/draw_cards',
            json={'target_lang': 'spa', 'source_langs': ['eng'], 'cefr_levels': ['A1', 'A2']},
        ).json()
        all_levels = client.post(
            '/draw_cards',
            json={'target_lang': 'spa', 'source_langs': ['eng'], 'cefr_levels': []},
        ).json()
        mixed_sources = client.post(
            '/draw_cards',
            json={'target_lang': 'spa', 'source_langs': ['eng', 'ara'], 'cefr_levels': ['A1']},
        ).json()
    finally:
        conn.execute('DELETE FROM card WHERE from_id BETWEEN 9200000 AND 9202000')
        conn.commit()
        conn.close()

    assert [card['from_id'] for card in filtered] == [9_200_000, 9_200_001]
    assert {card['from_id'] for card in all_levels} == {9_200_000, 9_200_001, 9_200_002, 9_200_003}
    assert {card['from_id'] for card in mixed_sources} == {9_200_000, 9_201_000}


def test_cefr_filter_applies_to_due_cards(client):
    conn = sqlite3.connect(os.environ['SQLITE_DB_PATH'])
    conn.execute('PRAGMA foreign_keys=ON')
    try:
        pairs = []
        for idx, level in enumerate(('A1', 'B1', 'C1')):
            pairs.extend(_insert_cards(conn, 1, 5, 9_300_000 + idx, 1, from_cefr=level))  # eng -> spa
        ara_pairs = _insert_cards(conn, 0, 5, 9_301_000, 1)  # ara -> spa
        conn.commit()
        response = client.post(
            '/register_user',
            json={'username': 'cefrdueuser', 'password': 'cefrduepassword'},
        )
        assert response.status_code == 200
        account_id = client.get('/login/whoami').json()['id']
        conn.executemany(
            """
            INSERT INTO card_user_state (
                from_id, to_id, account_id, next_review, i_factor, ef_factor
            ) VALUES (?, ?, ?, '2000-01-01 00:00:00', 1, 2.5)
            """,
            [(from_id, to_id, account_id) for from_id, to_id in pairs + ara_pairs],
        )
        conn.commit()

        cards = client.post(
            '/draw_cards',
            json={'target_lang': 'spa', 'source_langs': ['eng', 'ara'], 'cefr_levels': ['B1']},
        ).json()
    finally:
        conn.execute(
            'DELETE FROM card_user_state WHERE account_id = (SELECT id FROM account_internal WHERE username = ?)',
            ('cefrdueuser',),
        )
        conn.execute('DELETE FROM card WHERE from_id BETWEEN 9300000 AND 9302000')
        conn.commit()
        conn.close()

    assert {card['from_id'] for card in cards} == {9_300_001, 9_301_000}
