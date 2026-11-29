"""TS-20 add a tag, TS-21 edit a tag, TS-22 remove a tag."""
from conftest import make_image, register, tag_names, upload, upload_one


def tags_url(image, tag=None):
    base = f"/api/images/{image['id']}/tags"
    return f"{base}/{tag['id']}" if tag else base


def gallery_tags(client):
    return client.get("/api/images").get_json()["images"][0]["tags"]


# TS-20 add a tag manually

def test_ts20_add_a_tag_saves_and_shows_it(client):
    register(client)
    img = upload_one(client)
    res = client.post(tags_url(img), json={"name": "holiday"})
    assert res.status_code == 201
    assert "holiday" in [t["name"] for t in res.get_json()["tags"]]
    assert "holiday" in [t["name"] for t in gallery_tags(client)]
    assert next(t for t in gallery_tags(client) if t["name"] == "holiday")["source"] == "manual"


def test_ts20_tag_is_trimmed_and_lower_cased(client):
    register(client)
    img = upload_one(client)
    client.post(tags_url(img), json={"name": "  Summer   Trip "})
    assert "summer trip" in [t["name"] for t in gallery_tags(client)]


def test_ts20_duplicate_tag_is_not_added(client):
    register(client)
    img = upload_one(client)
    client.post(tags_url(img), json={"name": "holiday"})
    res = client.post(tags_url(img), json={"name": "HOLIDAY"})
    assert res.status_code == 409
    assert [t["name"] for t in gallery_tags(client)].count("holiday") == 1


def test_ts20_adding_a_tag_the_ai_already_gave_is_not_duplicated(client):
    register(client)
    img = upload_one(client)  # the fake AI tags it "dog"
    assert client.post(tags_url(img), json={"name": "dog"}).status_code == 409
    assert [t["name"] for t in gallery_tags(client)].count("dog") == 1


def test_ts20_empty_or_too_long_tag_is_rejected(client):
    register(client)
    img = upload_one(client)
    assert client.post(tags_url(img), json={"name": "   "}).status_code == 400
    assert client.post(tags_url(img), json={}).status_code == 400
    assert client.post(tags_url(img), json={"name": "x" * 41}).status_code == 400


def test_ts20_tag_with_a_comma_is_rejected(client):
    # Commas separate tags in search and filter, so a tag containing one could never be found.
    register(client)
    img = upload_one(client)
    res = client.post(tags_url(img), json={"name": "rock, paper"})
    assert res.status_code == 400
    assert res.get_json()["error"] == "Tags can't contain commas"
    tag = img["tags"][0]
    assert client.patch(tags_url(img, tag), json={"name": "a,b"}).status_code == 400


def test_ts20_cannot_tag_someone_elses_image(client):
    register(client, email="alice@example.com")
    img = upload_one(client)
    client.post("/api/logout")
    register(client, email="bob@example.com")
    assert client.post(tags_url(img), json={"name": "mine"}).status_code == 404


def test_ts20_adding_a_tag_requires_login(client):
    register(client)
    img = upload_one(client)
    client.post("/api/logout")
    assert client.post(tags_url(img), json={"name": "x"}).status_code == 401


# TS-21 edit a tag

def test_ts21_rename_saves_the_new_name_and_search_uses_it(client):
    register(client)
    img = upload_one(client)
    tag = next(t for t in img["tags"] if t["name"] == "park")
    res = client.patch(tags_url(img, tag), json={"name": "Garden"})
    assert res.status_code == 200
    assert "garden" in [t["name"] for t in gallery_tags(client)]
    assert len(client.get("/api/images?tags=garden").get_json()["images"]) == 1
    assert client.get("/api/images?tags=park").get_json()["images"] == []


def test_ts21_empty_name_is_rejected_and_the_tag_is_unchanged(client):
    register(client)
    img = upload_one(client)
    tag = img["tags"][0]
    assert client.patch(tags_url(img, tag), json={"name": "  "}).status_code == 400
    assert gallery_tags(client)[0]["name"] == tag["name"]


def test_ts21_renaming_to_a_tag_the_image_already_has_is_rejected(client):
    register(client)
    img = upload_one(client)
    park = next(t for t in img["tags"] if t["name"] == "park")
    res = client.patch(tags_url(img, park), json={"name": "dog"})
    assert res.status_code == 409
    assert sorted(tag_names({"tags": gallery_tags(client)})) == ["dog", "grass", "park"]


def test_ts21_a_corrected_ai_tag_becomes_the_users_own(client):
    register(client)
    img = upload_one(client)
    tag = next(t for t in img["tags"] if t["name"] == "park")
    client.patch(tags_url(img, tag), json={"name": "garden"})
    fixed = next(t for t in gallery_tags(client) if t["name"] == "garden")
    assert fixed["source"] == "manual" and fixed["confidence"] is None


def test_ts21_cannot_edit_someone_elses_tag(client):
    register(client, email="alice@example.com")
    img = upload_one(client)
    client.post("/api/logout")
    register(client, email="bob@example.com")
    assert client.patch(tags_url(img, img["tags"][0]), json={"name": "mine"}).status_code == 404


# TS-22 remove a tag

def test_ts22_remove_a_tag_and_it_no_longer_matches_in_search(client):
    register(client)
    img = upload_one(client)
    dog = next(t for t in img["tags"] if t["name"] == "dog")
    assert len(client.get("/api/images?tags=dog").get_json()["images"]) == 1
    res = client.delete(tags_url(img, dog))
    assert res.status_code == 200
    assert "dog" not in [t["name"] for t in gallery_tags(client)]
    assert client.get("/api/images?tags=dog").get_json()["images"] == []


def test_ts22_removing_a_tag_does_not_touch_the_others(client):
    register(client)
    img = upload_one(client)
    client.delete(tags_url(img, img["tags"][0]))
    assert len(gallery_tags(client)) == 2


def test_ts22_removing_a_tag_that_does_not_exist_is_not_found(client):
    register(client)
    img = upload_one(client)
    assert client.delete(tags_url(img, {"id": 9999})).status_code == 404


def test_ts22_cannot_remove_someone_elses_tag(client):
    register(client, email="alice@example.com")
    img = upload_one(client)
    client.post("/api/logout")
    register(client, email="bob@example.com")
    assert client.delete(tags_url(img, img["tags"][0])).status_code == 404
    client.post("/api/logout")
    client.post("/api/login", json={"email": "alice@example.com", "password": "password123"})
    assert len(gallery_tags(client)) == 3
