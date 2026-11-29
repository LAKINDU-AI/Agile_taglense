from flask import abort, session

from .db import get_db


def own_image_or_404(image_id):
    """Return the image row if it belongs to the logged-in user. Someone else's image looks like it doesn't exist."""
    row = get_db().execute(
        "SELECT * FROM images WHERE id = ? AND user_id = ?", (image_id, session["user_id"])
    ).fetchone()
    if row is None:
        abort(404)
    return row
