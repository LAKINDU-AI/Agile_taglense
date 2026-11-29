import os
import secrets
from pathlib import Path

from flask import Flask, jsonify

from . import auth, db, images, resets, tagging, tags

INSTANCE = Path(__file__).resolve().parent.parent / "instance"


def _secret_key():
    """Use SECRET_KEY if set, otherwise create one and keep it in instance/ so logins survive restarts."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    key_file = INSTANCE / "secret_key"
    if not key_file.exists():
        INSTANCE.mkdir(parents=True, exist_ok=True)
        key_file.write_text(secrets.token_hex(32))
    return key_file.read_text().strip()


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=str(INSTANCE / "taglens.db"),
        UPLOAD_FOLDER=str(INSTANCE / "uploads"),
        # Whole request limit: room for a full batch of 20 images at 10 MB each.
        # The 10 MB limit per file is checked in images.py.
        MAX_CONTENT_LENGTH=(images.MAX_FILES_PER_UPLOAD * images.MAX_FILE_BYTES) + 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        # 'clip' = real AI tagging, 'none' = off. Tests pass a fake tagger object here.
        TAGGER=os.environ.get("TAGLENS_TAGGER", "clip"),
        TAGGING_INLINE=False,  # True runs tagging inside the request (tests); False uses the background worker
    )
    if test_config:
        app.config.update(test_config)
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = _secret_key()

    db.init_db(app.config["DATABASE"])
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    app.teardown_appcontext(db.close_db)

    app.extensions["taglens_tagger"] = tagging.make_tagger(app.config["TAGGER"])
    tagging.reset_stuck(app)

    app.register_blueprint(auth.bp)
    app.register_blueprint(images.bp)
    app.register_blueprint(tags.bp)
    app.register_blueprint(resets.bp)

    @app.after_request
    def no_store(response):
        # Stops the browser showing a cached gallery after log out (TS-11).
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(404)
    def not_found(_err):
        return jsonify(error="Not found"), 404

    @app.errorhandler(413)
    def too_large(_err):
        return jsonify(error="Upload is too large"), 413

    return app
