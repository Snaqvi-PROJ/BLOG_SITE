import re

import pytest

from app import create_app, db


@pytest.fixture
def app(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.sqlite'}",
        }
    )
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def csrf_token(client, path):
    response = client.get(path)
    if response.status_code in {301, 302}:
        response = client.get("/posts/new")
    assert response.status_code == 200
    match = re.search(rb'<input[^>]*name="csrf_token"[^>]*value="([^"]+)"', response.data)
    assert match, "CSRF token input not found"
    return match.group(1).decode()


@pytest.fixture
def csrf_token_for():
    return csrf_token
