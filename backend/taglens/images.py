"""Upload (TS-13, TS-14) and gallery (TS-15)."""
import io
import uuid
from pathlib import Path

from flask import Blueprint, abort, current_app, jsonify, request, send_file, session
from PIL import Image, ImageOps, UnidentifiedImageError

from .auth import login_required
from .db import get_db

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


def _image_json(row):
    return {
        "id": row["id"],
        "name": row["original_name"],
        "width": row["width"],
        "height": row["height"],
        "size": row["size_bytes"],
        "tagStatus": row["tag_status"],
        "uploadedAt": row["uploaded_at"],
        "url": f"/api/images/{row['id']}/file",
        "thumbUrl": f"/api/images/{row['id']}/thumb",
    }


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
    uploaded, failed = [], []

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
            "INSERT INTO images (user_id, original_name, stored_name, mime_type, width, height, size_bytes)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, f.filename, stored, mime, width, height, len(data)),
        )
        db.commit()
        row = db.execute("SELECT * FROM images WHERE id = ?", (cur.lastrowid,)).fetchone()
        uploaded.append(_image_json(row))

    status = 201 if uploaded else 400
    return jsonify(uploaded=uploaded, failed=failed), status


@bp.get("")
@login_required
def gallery():
    rows = get_db().execute(
        "SELECT * FROM images WHERE user_id = ? ORDER BY uploaded_at DESC, id DESC",
        (session["user_id"],),
    ).fetchall()
    return jsonify(images=[_image_json(r) for r in rows])


def _own_image_or_404(image_id):
    row = get_db().execute(
        "SELECT * FROM images WHERE id = ? AND user_id = ?", (image_id, session["user_id"])
    ).fetchone()
    if row is None:
        abort(404)
    return row


@bp.get("/<int:image_id>/file")
@login_required
def image_file(image_id):
    row = _own_image_or_404(image_id)
    return send_file(_user_dir(row["user_id"]) / row["stored_name"], mimetype=row["mime_type"])


@bp.get("/<int:image_id>/thumb")
@login_required
def image_thumb(image_id):
    row = _own_image_or_404(image_id)
    thumb = _user_dir(row["user_id"]) / "thumbs" / f"{Path(row['stored_name']).stem}.jpg"
    return send_file(thumb, mimetype="image/jpeg")
