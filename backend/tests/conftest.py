import io

import pytest
from PIL import Image

from taglens import create_app


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "test.db"),
        "UPLOAD_FOLDER": str(tmp_path / "uploads"),
    })


@pytest.fixture
def client(app):
    return app.test_client()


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
