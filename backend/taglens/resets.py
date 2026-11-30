"""Forgotten password (TS-12): ask for a reset link, then set a new password with it.

There is no email server in this project, so by default the link is written to the server console and to
instance/reset_links.log (a stand-in for the email). To send real email, set app.config["RESET_SENDER"]
to a function (email, link) that sends it.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, jsonify, request
from werkzeug.security import generate_password_hash

from .auth import EMAIL_RE, MIN_PASSWORD_LENGTH
from .db import get_db
from .inputs import json_body, text

bp = Blueprint("resets", __name__, url_prefix="/api/password-reset")

TOKEN_LIFETIME = timedelta(hours=1)
FORMAT = "%Y-%m-%d %H:%M:%S"
SAME_ANSWER = "If that email has an account, a reset link has been sent. It works for 1 hour."


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _now():
    return datetime.now(timezone.utc)


def _deliver(email, link):
    sender = current_app.config.get("RESET_SENDER")
    if sender:
        sender(email, link)
        return
    current_app.logger.warning("Password reset link for %s: %s", email, link)
    log = current_app.config.get("RESET_LOG") or str(current_app.instance_path)
    from pathlib import Path
    path = Path(log) if str(log).endswith(".log") else Path(log) / "reset_links.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(f"{_now().strftime(FORMAT)} UTC  {email}  {link}\n")


@bp.post("/request")
def request_reset():
    """Always answers the same way, so nobody can use this to find out which emails have accounts."""
    email = text(json_body().get("email")).strip().lower()
    if not EMAIL_RE.match(email):
        return jsonify(error="Enter a valid email address"), 400
    db = get_db()
    user = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if user:
        token = secrets.token_urlsafe(32)
        # A new request replaces any link that hasn't been used.
        db.execute("DELETE FROM password_resets WHERE user_id = ? AND used_at IS NULL", (user["id"],))
        db.execute(
            "INSERT INTO password_resets (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
            (user["id"], _hash(token), (_now() + TOKEN_LIFETIME).strftime(FORMAT)),
        )
        db.commit()
        base = current_app.config.get("RESET_BASE_URL", "http://localhost:5173")
        _deliver(email, f"{base}/reset-password?token={token}")
    return jsonify(message=SAME_ANSWER)


@bp.post("/confirm")
def confirm_reset():
    data = json_body()
    token, password = text(data.get("token")), text(data.get("password"))
    if len(password) < MIN_PASSWORD_LENGTH:
        return jsonify(error=f"Password must be at least {MIN_PASSWORD_LENGTH} characters"), 400
    db = get_db()
    now = _now().strftime(FORMAT)
    # Claim the link with one UPDATE. SQLite runs it atomically, so if two requests arrive at the same
    # moment only one changes a row; the other sees rowcount 0 and is refused.
    claimed = db.execute(
        "UPDATE password_resets SET used_at = ? WHERE token_hash = ? AND used_at IS NULL AND expires_at > ?",
        (now, _hash(token), now),
    ).rowcount
    if claimed != 1:
        db.rollback()
        return jsonify(error="This reset link is invalid or has expired. Ask for a new one."), 400
    row = db.execute("SELECT user_id FROM password_resets WHERE token_hash = ?", (_hash(token),)).fetchone()
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(password), row["user_id"]))
    db.commit()
    return jsonify(message="Password changed. You can log in now.")
