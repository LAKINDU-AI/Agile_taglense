"""TS-9 register, TS-10 log in, TS-11 log out. Test names map to the Jira acceptance criteria."""
from conftest import register


def test_ts9_register_creates_account_and_signs_in(client):
    res = register(client)
    assert res.status_code == 201
    assert res.get_json()["user"]["email"] == "alice@example.com"
    assert client.get("/api/me").status_code == 200


def test_ts9_duplicate_email_is_rejected(client):
    register(client)
    client.post("/api/logout")
    res = register(client, email="Alice@Example.com")
    assert res.status_code == 409
    assert res.get_json()["error"] == "Email already in use"


def test_ts9_password_must_be_at_least_8_characters(client):
    res = register(client, password="short")
    assert res.status_code == 400
    assert client.get("/api/me").status_code == 401


def test_ts9_invalid_email_is_rejected(client):
    assert register(client, email="not-an-email").status_code == 400


def test_ts9_password_is_not_stored_in_plain_text(app, client):
    register(client, password="password123")
    with app.app_context():
        from taglens.db import get_db
        stored = get_db().execute("SELECT password_hash FROM users").fetchone()[0]
    assert stored != "password123"
    assert "password123" not in stored


def test_ts10_login_with_correct_details(client):
    register(client)
    client.post("/api/logout")
    res = client.post("/api/login", json={"email": "alice@example.com", "password": "password123"})
    assert res.status_code == 200
    assert client.get("/api/me").get_json()["user"]["email"] == "alice@example.com"


def test_ts10_wrong_password_shows_generic_error(client):
    register(client)
    client.post("/api/logout")
    res = client.post("/api/login", json={"email": "alice@example.com", "password": "wrongpass1"})
    assert res.status_code == 401
    assert res.get_json()["error"] == "Incorrect email or password"


def test_ts10_unknown_email_shows_same_error(client):
    res = client.post("/api/login", json={"email": "nobody@example.com", "password": "password123"})
    assert res.get_json()["error"] == "Incorrect email or password"


def test_ts10_gallery_requires_login(client):
    assert client.get("/api/images").status_code == 401


def test_ts11_logout_ends_session(client):
    register(client)
    assert client.post("/api/logout").status_code == 200
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/images").status_code == 401


def test_ts11_responses_are_not_cached(client):
    register(client)
    assert client.get("/api/images").headers["Cache-Control"] == "no-store"
