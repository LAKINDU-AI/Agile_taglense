"""Tags on images: add (TS-20), edit (TS-21), remove (TS-22), and the user's tag list for filtering."""
import re
import sqlite3

from flask import Blueprint, abort, jsonify, session

from .access import own_image_or_404
from .auth import login_required
from .db import get_db
from .inputs import json_body

bp = Blueprint("tags", __name__, url_prefix="/api")

MAX_TAG_LENGTH = 40


def normalise(name):
    """'  Golden   Retriever ' -> 'golden retriever'"""
    return re.sub(r"\s+", " ", name if isinstance(name, str) else "").strip().lower()


def clean_name():
    """Read and check the tag name from the request body. Returns (name, error response)."""
    name = normalise(json_body().get("name"))
    if not name:
        return None, (jsonify(error="Tag can't be empty"), 400)
    if len(name) > MAX_TAG_LENGTH:
        return None, (jsonify(error=f"Tag can be at most {MAX_TAG_LENGTH} characters"), 400)
    if "," in name:  # commas separate tags in search and filter, so a tag containing one couldn't be found
        return None, (jsonify(error="Tags can't contain commas"), 400)
    return name, None


def tag_json(row):
    return {"id": row["id"], "name": row["name"], "source": row["source"], "confidence": row["confidence"]}


def tags_for(db, image_ids):
    """{image_id: [tag, ...]} for many images in one query. AI tags come first, most confident first."""
    result = {i: [] for i in image_ids}
    if not image_ids:
        return result
    marks = ",".join("?" * len(image_ids))
    rows = db.execute(
        f"SELECT * FROM tags WHERE image_id IN ({marks})"
        " ORDER BY (source = 'ai') DESC, confidence DESC, name",
        list(image_ids),
    ).fetchall()
    for row in rows:
        result[row["image_id"]].append(tag_json(row))
    return result


def _own_tag_or_404(image_id, tag_id):
    own_image_or_404(image_id)
    row = get_db().execute(
        "SELECT * FROM tags WHERE id = ? AND image_id = ?", (tag_id, image_id)
    ).fetchone()
    if row is None:
        abort(404)
    return row


def _tags_response(image_id, status=200, **extra):
    return jsonify(tags=tags_for(get_db(), [image_id])[image_id], **extra), status


@bp.post("/images/<int:image_id>/tags")
@login_required
def add_tag(image_id):
    own_image_or_404(image_id)
    name, err = clean_name()
    if err:
        return err
    db = get_db()
    try:
        cur = db.execute("INSERT INTO tags (image_id, name, source) VALUES (?, ?, 'manual')", (image_id, name))
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify(error=f"This image already has the tag \"{name}\""), 409
    return _tags_response(image_id, 201, added=cur.lastrowid)


@bp.patch("/images/<int:image_id>/tags/<int:tag_id>")
@login_required
def rename_tag(image_id, tag_id):
    tag = _own_tag_or_404(image_id, tag_id)
    name, err = clean_name()
    if err:
        return err
    if name != tag["name"]:
        db = get_db()
        try:
            # A fixed tag counts as the user's own, so it becomes 'manual' and loses its AI confidence.
            db.execute("UPDATE tags SET name = ?, source = 'manual', confidence = NULL WHERE id = ?", (name, tag_id))
            db.commit()
        except sqlite3.IntegrityError:
            return jsonify(error=f"This image already has the tag \"{name}\""), 409
    return _tags_response(image_id)


@bp.delete("/images/<int:image_id>/tags/<int:tag_id>")
@login_required
def remove_tag(image_id, tag_id):
    _own_tag_or_404(image_id, tag_id)
    db = get_db()
    db.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
    db.commit()
    return _tags_response(image_id)


@bp.get("/tags")
@login_required
def my_tags():
    """Every tag the user has used and how many images carry it, for the filter chips."""
    rows = get_db().execute(
        "SELECT t.name, COUNT(*) AS n FROM tags t JOIN images i ON i.id = t.image_id"
        " WHERE i.user_id = ? GROUP BY t.name ORDER BY n DESC, t.name",
        (session["user_id"],),
    ).fetchall()
    return jsonify(tags=[{"name": r["name"], "count": r["n"]} for r in rows])
