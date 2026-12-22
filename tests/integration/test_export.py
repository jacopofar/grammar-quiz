import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def test_review_export_is_zip_with_license_readme(client):
    response = client.post(
        '/register_user',
        json={'username': 'exportuser', 'password': 'exportpassword'},
    )
    assert response.status_code == 200
    response = client.post(
        '/register_answer',
        json={
            'from_id': 1,
            'to_id': 2,
            'expected_answers': ['answer'],
            'given_answers': ['answer'],
            'correct': True,
            'repetition': False,
        },
    )
    assert response.status_code == 200

    response = client.get('/download/revision_logs.zip')

    assert response.status_code == 200
    assert response.headers['content-type'].startswith('application/zip')
    assert 'attachment; filename="grammar-quiz-review-logs.zip"' in response.headers['content-disposition']

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert set(archive.namelist()) == {'revision_logs.jsonl', 'README.md'}
        readme = archive.read('README.md').decode('utf-8')
        records = [json.loads(line) for line in archive.read('revision_logs.jsonl').decode('utf-8').splitlines()]

    assert 'Tatoeba' in readme
    assert 'CC BY 2.0 FR' in readme
    assert 'https://tatoeba.org/' in readme
    assert 'https://creativecommons.org/licenses/by/2.0/fr/' in readme
    assert 'https://tatoeba.org/en/terms_of_use#section-6' in readme
    assert len(records) == 1
    assert records[0]['from_id'] == 1
    assert records[0]['to_id'] == 2
    assert records[0]['answers'] == ['answer']
