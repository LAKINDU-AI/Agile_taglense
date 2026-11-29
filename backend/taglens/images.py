"""Upload (TS-13, TS-14), gallery (TS-15), and search / filter by tag (TS-23, TS-24)."""
import io
import uuid
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file, session
from PIL import Image, ImageOps, UnidentifiedImageError

from . import tagging
from .access import own_image_or_404
from .auth import login_required
from .db import get_db
from .tags import normalise, tags_for

bp = Blueprint("images", __name__, url_prefix="/api/images")

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_FILES_PER_UPLOAD = 20
THUMB_SIZE = (400, 400)
# Pillow format name -> (MIME type, file extension). Anything else is rejected.
ALLOWED_FORMATS = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}


def _user_dir(user_id):
    path = Path(current_app.config["UPLOAD_FOLDER"]) / str(user_id)
    (path / "thumbs").mkdir(parents=True, exist_ok=True)
    return path


def _check_image(data):
    """Return (format, width, height) if data is an allowed image, else raise ValueError."""
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("File is larger than 10 MB")
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = img.format
            img.verify()
        # verify() leaves the image unusable, so reopen to read the size.
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("Not a valid image file")
    if fmt not in ALLOWED_FORMATS:
        raise ValueError("Only JPG, PNG and WebP images are allowed")
    return fmt, width, height


def _make_thumbnail(data):
    """Return JPEG thumbnail bytes. Decoding the whole image also catches damaged files
    that verify() lets through (it checks very little for JPEG)."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            img = ImageOps.exif_transpose(img)
            img.thumbnail(THUMB_SIZE)
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            out = io.BytesIO()
            img.save(out, "JPEG", quality=85)
    except (OSError, ValueError, Image.DecompressionBombError):
        raise ValueError("Image file is damaged or incomplete")
    return out.getvalue()


def _images_json(db, rows):
    """Turn image rows into JSON, loading all their tags in one query."""
    tags = tags_for(db, [r["id"] for r in rows])
    return [
        {
            "id": r["id"],
            "name": r["original_name"],
            "width": r["width"],
            "height": r["height"],
            "size": r["size_bytes"],
            "tagStatus": r["tag_status"],
            "tags": tags[r["id"]],
            "uploadedAt": r["uploaded_at"],
            "url": f"/api/images/{r['id']}/file",
            "thumbUrl": f"/api/images/{r['id']}/thumb",
        }
        for r in rows
    ]


@bp.post("")
@login_required
def upload():
    files = [f for f in request.files.getlist("files") if f and f.filename]
    if not files:
        return jsonify(error="Choose at least one image to upload"), 400
    if len(files) > MAX_FILES_PER_UPLOAD:
        return jsonify(error=f"You can upload up to {MAX_FILES_PER_UPLOAD} images at once"), 400

    user_id = session["user_id"]
    folder = _user_dir(user_id)
    db = get_db()
    ai_on = tagging.enabled(current_app)
    new_ids, failed = [], []

    for f in files:
        data = f.read()
        try:
            fmt, width, height = _check_image(data)
            thumb = _make_thumbnail(data)
        except ValueError as err:
            failed.append({"name": f.filename, "error": str(err)})
            continue

        # Only write files once the image is known to be good, so a bad file leaves nothing behind.
        mime, ext = ALLOWED_FORMATS[fmt]
        stored = f"{uuid.uuid4().hex}.{ext}"
        (folder / stored).write_bytes(data)
        (folder / "thumbs" / f"{Path(stored).stem}.jpg").write_bytes(thumb)

        cur = db.execute(
            "INSERT INTO images (user_id, original_name, stored_name, mime_type, width, height, size_bytes, tag_status)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, f.filename, stored, mime, width, height, len(data), "processing" if ai_on else "not tagged"),
        )
        db.commit()
        new_ids.append(cur.lastrowid)
        if ai_on:
            tagging.enqueue(current_app._get_current_object(), cur.lastrowid)

    rows = []
    if new_ids:
        marks = ",".join("?" * len(new_ids))
        rows = db.execute(f"SELECT * FROM images WHERE id IN ({marks}) ORDER BY id", new_ids).fetchall()
    status = 201 if rows else 400
    return jsonify(uploaded=_images_json(db, rows), failed=failed), status


@bp.get("")
@login_required
def gallery():
    """The user's images, newest first. ?tags=beach,dog keeps only images that have ALL of those tags."""
    wanted = list(dict.fromkeys(
        t for t in (normalise(p) for p in request.args.get("tags", "").split(",")) if t
    ))
    db = get_db()
    if wanted:
        marks = ",".join("?" * len(wanted))
        rows = db.execute(
            f"SELECT i.* FROM images i JOIN tags t ON t.image_id = i.id"
            f" WHERE i.user_id = ? AND t.name IN ({marks})"
            f" GROUP BY i.id HAVING COUNT(DISTINCT t.name) = ?"
            f" ORDER BY i.uploaded_at DESC, i.id DESC",
            [session["user_id"], *wanted, len(wanted)],
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT * FROM images WHERE user_id = ? ORDER BY uploaded_at DESC, id DESC",
            (session["user_id"],),
        ).fetchall()
    return jsonify(images=_images_json(db, rows))


@bp.post("/<int:image_id>/retag")
@login_required
def retag(image_id):
    """Run the AI again on an image that isn't tagged (it failed, or it was uploaded before the AI existed) (TS-18)."""
    own_image_or_404(image_id)
    if not tagging.enabled(current_app):
        return jsonify(error="AI tagging is switched off on this server"), 409
    db = get_db()
    # Claim the image in one statement so two quick clicks can't queue it twice.
    claimed = db.execute(
        "UPDATE images SET tag_status = 'processing' WHERE id = ? AND tag_status = 'not tagged'", (image_id,)
    ).rowcount
    db.commit()
    if not claimed:
        return jsonify(error="This photo is already tagged or being tagged"), 409
    tagging.enqueue(current_app._get_current_object(), image_id)
    row = db.execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone()
    return jsonify(image=_images_json(db, [row])[0]), 202


@bp.delete("/<int:image_id>")
@login_required
def delete_image(image_id):
    """Delete one of the user's images, its tags (by cascade) and its files (TS-16)."""
    row = own_image_or_404(image_id)
    db = get_db()
    db.execute("DELETE FROM images WHERE id = ?", (image_id,))
    db.commit()
    # The row is gone, so the image is deleted for the user even if a file can't be removed.
    folder = _user_dir(row["user_id"])
    for path in (folder / row["stored_name"], folder / "thumbs" / f"{Path(row['stored_name']).stem}.jpg"):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            current_app.logger.exception("Couldn't remove %s after deleting image %s", path, image_id)
    return jsonify(deleted=image_id)


@bp.get("/<int:image_id>/file")
@login_required
def image_file(image_id):
    row = own_image_or_404(image_id)
    return send_file(_user_dir(row["user_id"]) / row["stored_name"], mimetype=row["mime_type"])


@bp.get("/<int:image_id>/thumb")
@login_required
def image_thumb(image_id):
    row = own_image_or_404(image_id)
    thumb = _user_dir(row["user_id"]) / "thumbs" / f"{Path(row['stored_name']).stem}.jpg"
    return send_file(thumb, mimetype="image/jpeg")
