"""Accounts: register (TS-9), log in (TS-10), log out (TS-11)."""
import re
import sqlite3
from functools import wraps

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db
from .inputs import json_body, text

bp = Blueprint("auth", __name__, url_prefix="/api")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return jsonify(error="Please log in"), 401
        return view(*args, **kwargs)

    return wrapped


def _credentials():
    data = json_body()
    return text(data.get("email")).strip().lower(), text(data.get("password"))


def _user_json(row):
    return {"id": row["id"], "email": row["email"]}


@bp.post("/register")
def register():
    email, password = _credentials()
    if not EMAIL_RE.match(email):
        return jsonify(error="Enter a valid email address"), 400
    if len(password) < MIN_PASSWORD_LENGTH:
        return jsonify(error=f"Password must be at least {MIN_PASSWORD_LENGTH} characters"), 400

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO users (email, password_hash) VALUES (?, ?)",
            (email, generate_password_hash(password)),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify(error="Email already in use"), 409

    session.clear()
    session["user_id"] = cur.lastrowid
    return jsonify(user={"id": cur.lastrowid, "email": email}), 201


@bp.post("/login")
def login():
    email, password = _credentials()
    row = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if row is None or not check_password_hash(row["password_hash"], password):
        return jsonify(error="Incorrect email or password"), 401

    session.clear()
    session["user_id"] = row["id"]
    return jsonify(user=_user_json(row))


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@bp.get("/me")
@login_required
def me():
    row = get_db().execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    if row is None:  # account no longer exists
        session.clear()
        return jsonify(error="Please log in"), 401
    return jsonify(user=_user_json(row))
