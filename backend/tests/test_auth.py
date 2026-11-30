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


# TS-12 reset a forgotten password

from datetime import datetime, timedelta, timezone

import pytest

from taglens.db import connect


@pytest.fixture
def sent(app):
    """Collects the reset 'emails' instead of sending them."""
    box = []
    app.config["RESET_SENDER"] = lambda email, link: box.append((email, link))
    return box


def _token(link):
    return link.split("token=")[1]


def _forgot(client, email="alice@example.com"):
    return client.post("/api/password-reset/request", json={"email": email})


def _reset(client, token, password="brand-new-pw"):
    return client.post("/api/password-reset/confirm", json={"token": token, "password": password})


def _login(client, password, email="alice@example.com"):
    return client.post("/api/login", json={"email": email, "password": password})


def test_ts12_reset_link_lets_the_user_set_a_new_password(client, sent):
    register(client)
    client.post("/api/logout")
    assert _forgot(client).status_code == 200
    assert sent[0][0] == "alice@example.com"
    assert _reset(client, _token(sent[0][1])).status_code == 200
    assert _login(client, "password123").status_code == 401
    assert _login(client, "brand-new-pw").status_code == 200


def test_ts12_unknown_email_gets_the_same_answer_and_no_link(client, sent):
    known = _forgot(client, "nobody@example.com")
    register(client)
    client.post("/api/logout")
    real = _forgot(client)
    assert known.status_code == real.status_code == 200
    assert known.get_json() == real.get_json()
    assert len(sent) == 1  # only the real account got a link


def test_ts12_invalid_email_is_rejected(client, sent):
    assert _forgot(client, "not-an-email").status_code == 400
    assert sent == []


def test_ts12_a_link_can_only_be_used_once(client, sent):
    register(client)
    client.post("/api/logout")
    _forgot(client)
    token = _token(sent[0][1])
    assert _reset(client, token).status_code == 200
    again = _reset(client, token, "another-pw-123")
    assert again.status_code == 400
    assert _login(client, "brand-new-pw").status_code == 200


def test_ts12_an_expired_link_is_refused(app, client, sent):
    register(client)
    client.post("/api/logout")
    _forgot(client)
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S")
    conn = connect(app.config["DATABASE"])
    with conn:
        conn.execute("UPDATE password_resets SET expires_at = ?", (past,))
    conn.close()
    res = _reset(client, _token(sent[0][1]))
    assert res.status_code == 400 and "expired" in res.get_json()["error"]
    assert _login(client, "password123").status_code == 200


def test_ts12_a_made_up_token_is_refused(client, sent):
    assert _reset(client, "not-a-real-token").status_code == 400
    assert _reset(client, "").status_code == 400


def test_ts12_new_password_must_be_at_least_8_characters_and_the_link_survives(client, sent):
    register(client)
    client.post("/api/logout")
    _forgot(client)
    token = _token(sent[0][1])
    assert _reset(client, token, "short").status_code == 400
    assert _reset(client, token).status_code == 200  # same link still works after the typo


def test_ts12_asking_again_cancels_the_earlier_link(client, sent):
    register(client)
    client.post("/api/logout")
    _forgot(client)
    _forgot(client)
    assert _reset(client, _token(sent[0][1])).status_code == 400
    assert _reset(client, _token(sent[1][1])).status_code == 200


def test_ts12_the_token_is_not_stored_in_plain_text(app, client, sent):
    register(client)
    client.post("/api/logout")
    _forgot(client)
    token = _token(sent[0][1])
    conn = connect(app.config["DATABASE"])
    stored = conn.execute("SELECT token_hash FROM password_resets").fetchone()[0]
    conn.close()
    assert stored != token and token not in stored


def test_ts12_without_a_mail_sender_the_link_is_written_to_a_log_file(app, client, tmp_path):
    app.config["RESET_LOG"] = str(tmp_path / "links.log")
    register(client)
    client.post("/api/logout")
    _forgot(client)
    text = (tmp_path / "links.log").read_text()
    assert "alice@example.com" in text and "/reset-password?token=" in text


def test_ts12_a_link_used_by_two_requests_at_the_same_moment_works_only_once(app, client, sent):
    """Found by system testing (SYS-9): two requests using one link at the same moment both succeeded."""
    import threading

    register(client)
    client.post("/api/logout")
    _forgot(client)
    token = _token(sent[0][1])
    start = threading.Barrier(8)
    codes = []

    def use_link(n):
        c = app.test_client()
        start.wait()
        codes.append(_reset(c, token, f"password-from-request-{n}").status_code)

    threads = [threading.Thread(target=use_link, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [200] + [400] * 7


def test_ts12_the_link_expires_after_one_hour(app, client, sent):
    """Acceptance criterion of TS-12: a single-use link that expires after 1 hour."""
    register(client)
    client.post("/api/logout")
    _forgot(client)
    conn = connect(app.config["DATABASE"])
    expires = conn.execute("SELECT expires_at FROM password_resets").fetchone()[0]
    conn.close()
    left = datetime.strptime(expires, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc) - datetime.now(timezone.utc)
    assert timedelta(minutes=59) < left <= timedelta(hours=1)
