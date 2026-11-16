"""TS-13 single upload, TS-14 multiple upload, TS-15 gallery."""
import io

from conftest import make_image, register, upload


def test_ts13_upload_png_appears_in_gallery(client):
    register(client)
    res = upload(client, (make_image("PNG"), "red.png"))
    assert res.status_code == 201
    body = res.get_json()
    assert len(body["uploaded"]) == 1 and body["failed"] == []
    gallery = client.get("/api/images").get_json()["images"]
    assert [i["name"] for i in gallery] == ["red.png"]


def test_ts13_jpg_and_webp_are_accepted(client):
    register(client)
    res = upload(client, (make_image("JPEG"), "a.jpg"), (make_image("WEBP"), "b.webp"))
    assert len(res.get_json()["uploaded"]) == 2


def test_ts13_non_image_is_rejected_and_not_saved(client):
    register(client)
    res = upload(client, (io.BytesIO(b"hello, not an image"), "notes.png"))
    assert res.status_code == 400
    assert res.get_json()["failed"][0]["error"] == "Not a valid image file"
    assert client.get("/api/images").get_json()["images"] == []


def test_ts13_unsupported_image_format_is_rejected(client):
    register(client)
    res = upload(client, (make_image("GIF"), "anim.gif"))
    assert res.get_json()["failed"][0]["error"] == "Only JPG, PNG and WebP images are allowed"


def test_ts13_file_over_10mb_is_rejected(client):
    register(client)
    big = io.BytesIO(make_image("PNG").getvalue() + b"\0" * (10 * 1024 * 1024))
    res = upload(client, (big, "huge.png"))
    assert res.get_json()["failed"][0]["error"] == "File is larger than 10 MB"


def test_ts13_upload_requires_login(client):
    assert upload(client, (make_image(), "x.png")).status_code == 401


def test_ts14_batch_with_one_invalid_file_still_uploads_the_rest(client):
    register(client)
    res = upload(
        client,
        (make_image("PNG"), "one.png"),
        (io.BytesIO(b"broken"), "bad.jpg"),
        (make_image("JPEG"), "two.jpg"),
    )
    body = res.get_json()
    assert res.status_code == 201
    assert sorted(i["name"] for i in body["uploaded"]) == ["one.png", "two.jpg"]
    assert [f["name"] for f in body["failed"]] == ["bad.jpg"]
    assert len(client.get("/api/images").get_json()["images"]) == 2


def test_ts14_truncated_jpeg_fails_alone(app, client):
    register(client)
    whole = make_image("JPEG", size=(800, 600)).getvalue()
    damaged = io.BytesIO(whole[: len(whole) // 2])
    res = upload(client, (damaged, "cut.jpg"), (make_image("PNG"), "fine.png"))
    body = res.get_json()
    assert res.status_code == 201
    assert [i["name"] for i in body["uploaded"]] == ["fine.png"]
    assert [f["name"] for f in body["failed"]] == ["cut.jpg"]
    # Nothing from the damaged file is left on disk: one image plus its thumbnail.
    from pathlib import Path
    files = [p for p in Path(app.config["UPLOAD_FOLDER"]).rglob("*") if p.is_file()]
    assert len(files) == 2


def test_ts14_more_than_20_files_is_rejected(client):
    register(client)
    files = [(make_image(), f"{n}.png") for n in range(21)]
    assert upload(client, *files).status_code == 400


def test_ts15_gallery_is_newest_first(client):
    register(client)
    for name in ("first.png", "second.png", "third.png"):
        upload(client, (make_image(), name))
    names = [i["name"] for i in client.get("/api/images").get_json()["images"]]
    assert names == ["third.png", "second.png", "first.png"]


def test_ts15_empty_gallery(client):
    register(client)
    assert client.get("/api/images").get_json()["images"] == []


def test_ts15_thumbnail_and_full_image_are_served(client):
    register(client)
    img = upload(client, (make_image("PNG", size=(1200, 800)), "big.png")).get_json()["uploaded"][0]
    full = client.get(img["url"])
    thumb = client.get(img["thumbUrl"])
    assert full.status_code == 200 and full.mimetype == "image/png"
    assert thumb.status_code == 200 and thumb.mimetype == "image/jpeg"
    assert len(thumb.data) < len(full.data)


def test_ts15_users_only_see_their_own_images(client):
    register(client, email="alice@example.com")
    img = upload(client, (make_image(), "alice.png")).get_json()["uploaded"][0]
    client.post("/api/logout")

    register(client, email="bob@example.com")
    assert client.get("/api/images").get_json()["images"] == []
    assert client.get(img["url"]).status_code == 404
    assert client.get(img["thumbUrl"]).status_code == 404


def test_ts17_prep_new_images_are_marked_not_tagged(client):
    register(client)
    img = upload(client, (make_image(), "x.png")).get_json()["uploaded"][0]
    assert img["tagStatus"] == "not tagged"
