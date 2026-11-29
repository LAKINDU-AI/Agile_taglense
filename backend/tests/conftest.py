import io

import pytest
from PIL import Image

from taglens import create_app


class FakeTagger:
    """Stands in for the CLIP model so tests are fast and never download anything."""

    def __init__(self, tags=None, fail=False):
        self.tags = tags or [("dog", 0.8), ("park", 0.1), ("grass", 0.05)]
        self.fail = fail
        self.calls = 0

    def tag(self, path):
        self.calls += 1
        if self.fail:
            raise RuntimeError("model broke")
        return list(self.tags)


@pytest.fixture
def fake_tagger():
    return FakeTagger()


def build_app(tmp_path, tagger, inline=True):
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "test.db"),
        "UPLOAD_FOLDER": str(tmp_path / "uploads"),
        "TAGGER": tagger,
        "TAGGING_INLINE": inline,
    })


@pytest.fixture
def app(tmp_path, fake_tagger):
    return build_app(tmp_path, fake_tagger)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def client_no_ai(tmp_path):
    """An app with tagging switched off, as it was in Sprint 1."""
    return build_app(tmp_path / "noai", "none").test_client()


def register(client, email="alice@example.com", password="password123"):
    return client.post("/api/register", json={"email": email, "password": password})


def make_image(fmt="PNG", size=(64, 48), color=(200, 30, 30)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    buf.seek(0)
    return buf


def upload(client, *files):
    """files: (bytes_io, filename) pairs."""
    return client.post(
        "/api/images",
        data={"files": list(files)},
        content_type="multipart/form-data",
    )


def upload_one(client, name="photo.png"):
    """Upload one image and return its JSON."""
    return upload(client, (make_image(), name)).get_json()["uploaded"][0]


def tag_names(image):
    return [t["name"] for t in image["tags"]]
