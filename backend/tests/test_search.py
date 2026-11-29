"""TS-23 search by tag keyword, TS-24 filter by several tags."""
import time

from conftest import FakeTagger, build_app, make_image, register, upload

from taglens.db import connect


def upload_tagged(tmp_path_app, client, name, tags):
    """Upload an image and give it exactly these AI tags."""
    tmp_path_app.extensions["taglens_tagger"].tags = [(t, 0.5) for t in tags]
    return upload(client, (make_image(), name)).get_json()["uploaded"][0]


def names(res):
    return [i["name"] for i in res.get_json()["images"]]


# TS-23 search

def test_ts23_search_returns_every_image_with_that_tag(app, client):
    register(client)
    upload_tagged(app, client, "rex.png", ["dog", "grass", "park"])
    upload_tagged(app, client, "tom.png", ["cat", "sofa", "indoor"])
    upload_tagged(app, client, "fido.png", ["dog", "beach", "sea"])
    assert sorted(names(client.get("/api/images?tags=dog"))) == ["fido.png", "rex.png"]


def test_ts23_search_ignores_letter_case(app, client):
    register(client)
    upload_tagged(app, client, "rex.png", ["dog", "grass", "park"])
    assert names(client.get("/api/images?tags=DOG")) == ["rex.png"]


def test_ts23_search_only_returns_the_users_own_images(app, client):
    register(client, email="alice@example.com")
    upload_tagged(app, client, "alice-dog.png", ["dog", "a", "b"])
    client.post("/api/logout")
    register(client, email="bob@example.com")
    upload_tagged(app, client, "bob-dog.png", ["dog", "c", "d"])
    assert names(client.get("/api/images?tags=dog")) == ["bob-dog.png"]


def test_ts23_search_with_no_match_returns_an_empty_list(app, client):
    register(client)
    upload_tagged(app, client, "rex.png", ["dog", "grass", "park"])
    res = client.get("/api/images?tags=unicorn")
    assert res.status_code == 200 and names(res) == []


def test_ts23_search_matches_whole_tags_not_part_of_a_word(app, client):
    register(client)
    upload_tagged(app, client, "lunch.png", ["hotdog", "food", "mustard"])
    assert names(client.get("/api/images?tags=dog")) == []
    assert names(client.get("/api/images?tags=hotdog")) == ["lunch.png"]


def test_ts23_search_requires_login(client):
    assert client.get("/api/images?tags=dog").status_code == 401


def test_ts23_search_500_images_in_under_2_seconds(app, client):
    """Evidence for SMART objective 3: tag search over a library of 500 images takes under 2 seconds."""
    register(client)
    conn = connect(app.config["DATABASE"])
    with conn:
        user = conn.execute("SELECT id FROM users").fetchone()[0]
        for n in range(500):
            cur = conn.execute(
                "INSERT INTO images (user_id, original_name, stored_name, mime_type, width, height, size_bytes, tag_status)"
                " VALUES (?, ?, ?, 'image/png', 64, 48, 100, 'tagged')",
                (user, f"img{n}.png", f"stored{n}.png"),
            )
            tags = [("common", 0.5), (f"group{n % 10}", 0.4), (f"unique{n}", 0.3), ("filler a", 0.2), ("filler b", 0.1)]
            conn.executemany(
                "INSERT INTO tags (image_id, name, source, confidence) VALUES (?, ?, 'ai', ?)",
                [(cur.lastrowid, name, score) for name, score in tags],
            )
    conn.close()

    start = time.perf_counter()
    res = client.get("/api/images?tags=group3")
    elapsed = time.perf_counter() - start
    assert len(res.get_json()["images"]) == 50
    assert elapsed < 2, f"search took {elapsed:.2f}s"

    start = time.perf_counter()
    res = client.get("/api/images?tags=common,group3")
    elapsed = time.perf_counter() - start
    assert len(res.get_json()["images"]) == 50
    assert elapsed < 2, f"filter took {elapsed:.2f}s"


# TS-24 filter by several tags

def test_ts24_filter_by_two_tags_returns_only_images_with_both(app, client):
    register(client)
    upload_tagged(app, client, "dog-beach.png", ["dog", "beach", "sea"])
    upload_tagged(app, client, "dog-park.png", ["dog", "park", "grass"])
    upload_tagged(app, client, "beach-only.png", ["beach", "sand", "sky"])
    assert names(client.get("/api/images?tags=beach,dog")) == ["dog-beach.png"]


def test_ts24_clearing_the_filter_shows_everything_again(app, client):
    register(client)
    upload_tagged(app, client, "a.png", ["dog", "x", "y"])
    upload_tagged(app, client, "b.png", ["cat", "x", "y"])
    assert len(names(client.get("/api/images?tags=dog"))) == 1
    assert len(names(client.get("/api/images"))) == 2
    assert len(names(client.get("/api/images?tags="))) == 2


def test_ts24_repeating_a_tag_in_the_filter_makes_no_difference(app, client):
    register(client)
    upload_tagged(app, client, "a.png", ["dog", "x", "y"])
    assert names(client.get("/api/images?tags=dog,dog,Dog")) == ["a.png"]


def test_ts24_tag_list_shows_each_tag_with_its_count(app, client):
    register(client)
    upload_tagged(app, client, "a.png", ["dog", "park", "grass"])
    upload_tagged(app, client, "b.png", ["dog", "beach", "sea"])
    tags = client.get("/api/tags").get_json()["tags"]
    assert tags[0] == {"name": "dog", "count": 2}
    assert {"name": "park", "count": 1} in tags


def test_ts24_tag_list_only_counts_the_users_own_images(app, client):
    register(client, email="alice@example.com")
    upload_tagged(app, client, "a.png", ["dog", "x", "y"])
    client.post("/api/logout")
    register(client, email="bob@example.com")
    assert client.get("/api/tags").get_json()["tags"] == []
