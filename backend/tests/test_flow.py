"""TS-31 integration tests: whole user journeys through the real app, database and files.

Each test chains several features (upload, AI tagging, tag editing, search, retry, delete), the way a
person uses them, to catch problems that single-endpoint tests can't. Only the AI model is replaced by a fake.
"""
from pathlib import Path

from conftest import FakeTagger, build_app, make_image, register, tag_names, upload


def names(res):
    return [i["name"] for i in res.get_json()["images"]]


def test_ts31_upload_tag_edit_search_and_delete_journey(app, client):
    register(client)
    # 1. Upload two photos. The fake AI tags both dog, park, grass.
    res = upload(client, (make_image(), "rex.png"), (make_image(color=(10, 90, 200)), "sea.png"))
    rex, sea = res.get_json()["uploaded"]
    assert rex["tagStatus"] == sea["tagStatus"] == "tagged" and len(rex["tags"]) == 3

    # 2. The user adds a tag to one photo and renames an AI tag on the other.
    assert client.post(f"/api/images/{rex['id']}/tags", json={"name": "Holiday"}).status_code == 201
    park = next(t for t in sea["tags"] if t["name"] == "park")
    assert client.patch(f"/api/images/{sea['id']}/tags/{park['id']}", json={"name": "beach"}).status_code == 200

    # 3. Search and filter see the edits straight away.
    assert names(client.get("/api/images?tags=holiday")) == ["rex.png"]
    assert names(client.get("/api/images?tags=beach")) == ["sea.png"]
    assert names(client.get("/api/images?tags=dog,holiday")) == ["rex.png"]
    assert names(client.get("/api/images?tags=beach,holiday")) == []
    counts = {t["name"]: t["count"] for t in client.get("/api/tags").get_json()["tags"]}
    assert counts["dog"] == 2 and counts["holiday"] == 1

    # 4. Delete one photo: it leaves the gallery, search, tag counts and the disk.
    stored_before = len([p for p in Path(app.config["UPLOAD_FOLDER"]).rglob("*") if p.is_file()])
    assert client.delete(f"/api/images/{rex['id']}").status_code == 200
    assert names(client.get("/api/images?tags=holiday")) == []
    assert names(client.get("/api/images")) == ["sea.png"]
    counts = {t["name"]: t["count"] for t in client.get("/api/tags").get_json()["tags"]}
    assert counts["dog"] == 1 and "holiday" not in counts
    assert len([p for p in Path(app.config["UPLOAD_FOLDER"]).rglob("*") if p.is_file()]) == stored_before - 2


def test_ts31_failed_tagging_then_manual_tag_then_retry_journey(tmp_path):
    tagger = FakeTagger(fail=True)
    client = build_app(tmp_path, tagger).test_client()
    register(client)

    # The model fails: the photo is still saved, but untagged.
    img = upload(client, (make_image(), "late.png")).get_json()["uploaded"][0]
    assert img["tagStatus"] == "not tagged" and img["tags"] == []
    assert names(client.get("/api/images?tags=dog")) == []

    # The user tags it by hand, and can find it by that tag.
    client.post(f"/api/images/{img['id']}/tags", json={"name": "mine"})
    assert names(client.get("/api/images?tags=mine")) == ["late.png"]

    # The model recovers and the user retries: AI tags arrive and the manual tag stays.
    tagger.fail = False
    assert client.post(f"/api/images/{img['id']}/retag").status_code == 202
    photo = client.get("/api/images").get_json()["images"][0]
    assert photo["tagStatus"] == "tagged"
    assert sorted(tag_names(photo)) == ["dog", "grass", "mine", "park"]
    assert names(client.get("/api/images?tags=dog,mine")) == ["late.png"]


def test_ts31_two_users_never_see_or_change_each_others_photos(client):
    register(client, email="alice@example.com")
    alice = upload(client, (make_image(), "alice.png")).get_json()["uploaded"][0]
    client.post("/api/logout")

    register(client, email="bob@example.com")
    upload(client, (make_image(), "bob.png"))
    assert names(client.get("/api/images")) == ["bob.png"]
    assert names(client.get("/api/images?tags=dog")) == ["bob.png"]  # Bob's own dog only
    assert client.get(alice["url"]).status_code == 404
    assert client.delete(f"/api/images/{alice['id']}").status_code == 404
    assert client.post(f"/api/images/{alice['id']}/tags", json={"name": "mine"}).status_code == 404
    assert client.post(f"/api/images/{alice['id']}/retag").status_code == 404

    client.post("/api/logout")
    client.post("/api/login", json={"email": "alice@example.com", "password": "password123"})
    assert names(client.get("/api/images")) == ["alice.png"]
    assert "mine" not in [t["name"] for t in client.get("/api/images").get_json()["images"][0]["tags"]]
