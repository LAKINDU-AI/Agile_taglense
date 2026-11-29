"""AI auto-tagging (TS-17).

Uploads return straight away. A single background worker then tags each image, so the first
upload doesn't hang while the model loads. While it works the image's tag_status is
'processing'; it ends as 'tagged', or 'not tagged' if anything went wrong (the image is kept).

The model sits behind a tiny interface (a tag(path) method), so tests can swap in a fake
and never load CLIP.
"""
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import db
from .labels import LABELS

log = logging.getLogger(__name__)

# LAION's CLIP ViT-B/32 (MIT licence, about 605 MB). It ships safe .safetensors weights, which the
# OpenAI repo of the same model doesn't. The revision is pinned so the files never change under us.
MODEL_REPO = "laion/CLIP-ViT-B-32-laion2B-s34B-b79K"
MODEL_REVISION = "1a25a446712ba5ee05982a381eed697ef9b435cf"

MIN_TAGS = 3          # every image gets at least this many tags (TS-17 acceptance criterion)
MAX_TAGS = 6
EXTRA_TAG_SCORE = 0.10  # beyond the top MIN_TAGS, keep labels the model is at least this sure of


class ClipTagger:
    """Zero-shot tagging: pick the labels whose text is closest to the photo."""

    def __init__(self):
        self._lock = threading.Lock()
        self._loaded = False

    def _load(self):
        with self._lock:
            if self._loaded:
                return
            import torch  # imported here because it's slow and tests never need it
            from transformers import CLIPModel, CLIPProcessor

            self._torch = torch
            self._model = CLIPModel.from_pretrained(MODEL_REPO, revision=MODEL_REVISION, use_safetensors=True).eval()
            self._processor = CLIPProcessor.from_pretrained(MODEL_REPO, revision=MODEL_REVISION)
            prompts = [f"a photo of {label}" for label in LABELS]
            with torch.no_grad():
                text = self._processor(text=prompts, return_tensors="pt", padding=True)
                feats = self._features(self._model.get_text_features(**text))
                self._text_feats = feats / feats.norm(dim=-1, keepdim=True)
            self._loaded = True

    def _features(self, out):
        # transformers 5 returns an output object (the projected vector is pooler_output); older versions return the tensor.
        return out if isinstance(out, self._torch.Tensor) else out.pooler_output

    def tag(self, path):
        from PIL import Image, ImageOps

        self._load()
        with Image.open(path) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
        torch = self._torch
        with torch.no_grad():
            inputs = self._processor(images=img, return_tensors="pt")
            feats = self._features(self._model.get_image_features(**inputs))
            feats = feats / feats.norm(dim=-1, keepdim=True)
            probs = (100.0 * feats @ self._text_feats.T).softmax(dim=-1)[0]
        return choose_tags(zip(LABELS, probs.tolist()))


def choose_tags(scored):
    """From (label, score) pairs pick the tags to keep: the best MIN_TAGS always, plus up to MAX_TAGS
    in total if the model is reasonably sure (EXTRA_TAG_SCORE). With ~200 labels the scores are small,
    so a fixed top-3 is what guarantees every image gets tags."""
    ranked = sorted(scored, key=lambda p: p[1], reverse=True)
    chosen = ranked[:MIN_TAGS] + [p for p in ranked[MIN_TAGS:MAX_TAGS] if p[1] >= EXTRA_TAG_SCORE]
    return [(name, round(score, 4)) for name, score in chosen]


def make_tagger(setting):
    """TAGGER config: 'clip', 'none' (tagging off), or an object with a tag(path) method."""
    if setting == "clip":
        return ClipTagger()
    if setting in (None, "none"):
        return None
    return setting


def enabled(app):
    return app.extensions.get("taglens_tagger") is not None


_executor = None
_executor_lock = threading.Lock()


def _get_executor():
    """One worker, created on first use (not at import, so the debug reloader doesn't start two)."""
    global _executor
    with _executor_lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tagger")
        return _executor


def enqueue(app, image_id):
    if app.config.get("TAGGING_INLINE"):
        run_job(app, image_id)
    else:
        _get_executor().submit(run_job, app, image_id)


def run_job(app, image_id):
    """Tag one image. Uses its own database connection because this runs outside a request."""
    conn = db.connect(app.config["DATABASE"])
    try:
        row = conn.execute("SELECT user_id, stored_name FROM images WHERE id = ?", (image_id,)).fetchone()
        if row is None:  # deleted while it waited
            return
        path = Path(app.config["UPLOAD_FOLDER"]) / str(row["user_id"]) / row["stored_name"]
        tags = app.extensions["taglens_tagger"].tag(path)
        with conn:
            # INSERT OR IGNORE: a tag the user added while this was running is kept, not overwritten.
            conn.executemany(
                "INSERT OR IGNORE INTO tags (image_id, name, source, confidence) VALUES (?, ?, 'ai', ?)",
                [(image_id, name, score) for name, score in tags],
            )
            conn.execute("UPDATE images SET tag_status = 'tagged' WHERE id = ?", (image_id,))
    except Exception:
        log.exception("Tagging image %s failed; leaving it as 'not tagged'", image_id)
        try:
            with conn:
                conn.execute("UPDATE images SET tag_status = 'not tagged' WHERE id = ?", (image_id,))
        except Exception:
            log.exception("Couldn't reset the tag status of image %s", image_id)
    finally:
        conn.close()


def reset_stuck(app):
    """On start-up, anything still 'processing' lost its job (the server stopped), so mark it not tagged."""
    conn = db.connect(app.config["DATABASE"])
    try:
        with conn:
            conn.execute("UPDATE images SET tag_status = 'not tagged' WHERE tag_status = 'processing'")
    finally:
        conn.close()
