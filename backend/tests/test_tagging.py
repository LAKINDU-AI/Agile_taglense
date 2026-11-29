"""TS-17 AI auto-tagging, and TS-30 unit tests for the tagging logic."""
import os
import time

import pytest
from conftest import FakeTagger, build_app, make_image, register, tag_names, upload, upload_one

from taglens import tagging


def test_ts17_upload_saves_at_least_3_tags(client):
    register(client)
    img = upload_one(client)
    assert len(img["tags"]) >= 3
    assert tag_names(img) == ["dog", "park", "grass"]
    assert img["tagStatus"] == "tagged"


def test_ts17_ai_tags_are_labelled_and_have_a_confidence(client):
    register(client)
    img = upload_one(client)
    assert {t["source"] for t in img["tags"]} == {"ai"}
    assert all(0 <= t["confidence"] <= 1 for t in img["tags"])


def test_ts17_model_failure_still_saves_image_and_marks_not_tagged(tmp_path):
    client = build_app(tmp_path, FakeTagger(fail=True)).test_client()
    register(client)
    res = upload(client, (make_image(), "x.png"))
    assert res.status_code == 201
    gallery = client.get("/api/images").get_json()["images"]
    assert [i["name"] for i in gallery] == ["x.png"]
    assert gallery[0]["tagStatus"] == "not tagged"
    assert gallery[0]["tags"] == []


def test_ts17_one_failing_image_does_not_stop_the_rest_of_the_batch(tmp_path):
    class FlakyTagger(FakeTagger):
        def tag(self, path):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("first one fails")
            return list(self.tags)

    client = build_app(tmp_path, FlakyTagger()).test_client()
    register(client)
    upload(client, (make_image(), "a.png"), (make_image(), "b.png"))
    status = {i["name"]: i["tagStatus"] for i in client.get("/api/images").get_json()["images"]}
    assert status == {"a.png": "not tagged", "b.png": "tagged"}


def test_ts17_a_tag_the_user_added_is_not_overwritten_by_the_ai(app, client):
    register(client)
    img = upload_one(client)
    dog = next(t for t in img["tags"] if t["name"] == "dog")
    client.delete(f"/api/images/{img['id']}/tags/{dog['id']}")
    client.post(f"/api/images/{img['id']}/tags", json={"name": "dog"})  # the user's own "dog"

    tagging.run_job(app, img["id"])  # the AI runs again and also suggests "dog"

    tags = client.get("/api/images").get_json()["images"][0]["tags"]
    assert [t["name"] for t in tags].count("dog") == 1
    assert next(t for t in tags if t["name"] == "dog")["source"] == "manual"


def test_ts17_images_stuck_processing_are_reset_when_the_app_starts(tmp_path, fake_tagger):
    app = build_app(tmp_path, fake_tagger)
    client = app.test_client()
    register(client)
    img = upload_one(client)
    from taglens.db import connect
    conn = connect(app.config["DATABASE"])
    with conn:
        conn.execute("UPDATE images SET tag_status = 'processing' WHERE id = ?", (img["id"],))
    conn.close()

    restarted = build_app(tmp_path, fake_tagger)  # same database, as after a server restart
    client = restarted.test_client()
    client.post("/api/login", json={"email": "alice@example.com", "password": "password123"})
    assert client.get("/api/images").get_json()["images"][0]["tagStatus"] == "not tagged"


def test_ts17_tagging_runs_in_the_background_without_blocking_the_upload(tmp_path, fake_tagger):
    app = build_app(tmp_path, fake_tagger, inline=False)
    client = app.test_client()
    register(client)
    res = upload(client, (make_image(), "bg.png"))
    assert res.status_code == 201
    assert res.get_json()["uploaded"][0]["tagStatus"] == "processing"

    deadline = time.time() + 5
    image = None
    while time.time() < deadline:
        image = client.get("/api/images").get_json()["images"][0]
        if image["tagStatus"] != "processing":
            break
        time.sleep(0.05)
    assert image["tagStatus"] == "tagged"
    assert len(image["tags"]) >= 3


# TS-30: unit tests for the tagging logic that doesn't need the model.

def test_ts30_always_keeps_the_best_three_even_when_scores_are_low():
    scored = [(f"label{n}", 0.004 - n * 0.0001) for n in range(50)]
    chosen = tagging.choose_tags(scored)
    assert [name for name, _ in chosen] == ["label0", "label1", "label2"]


def test_ts30_adds_more_tags_only_when_the_model_is_fairly_sure():
    scored = [("beach", 0.5), ("sea", 0.2), ("sky", 0.12), ("sand", 0.11), ("boat", 0.02)]
    assert [n for n, _ in tagging.choose_tags(scored)] == ["beach", "sea", "sky", "sand"]


def test_ts30_never_returns_more_than_the_maximum():
    scored = [(f"l{n}", 0.15) for n in range(20)]
    assert len(tagging.choose_tags(scored)) == tagging.MAX_TAGS


def test_ts30_labels_are_unique_lower_case_and_short():
    from taglens.labels import LABELS
    assert len(LABELS) == len(set(LABELS))
    assert all(label == label.lower() and 0 < len(label) <= 40 for label in LABELS)


def test_ts30_tagging_does_nothing_when_the_image_was_deleted(app, client):
    register(client)
    img = upload_one(client)
    from taglens.db import connect
    conn = connect(app.config["DATABASE"])
    with conn:
        conn.execute("DELETE FROM images WHERE id = ?", (img["id"],))
    conn.close()
    tagging.run_job(app, img["id"])  # must not raise


@pytest.mark.skipif(not os.environ.get("TAGLENS_REAL_MODEL"), reason="set TAGLENS_REAL_MODEL=1 to run the real CLIP model")
def test_ts17_real_model_tags_within_5_seconds_after_warm_up(tmp_path):
    """Evidence for SMART objective 2: at least 3 tags per image, each in under 5 seconds on this laptop."""
    from pathlib import Path

    from PIL import Image
    demo = Path(__file__).resolve().parents[2] / "demo-photos"  # your own photos, kept out of git
    photos = sorted(p for p in demo.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}) if demo.exists() else []
    path = tmp_path / "synthetic.png"
    Image.new("RGB", (640, 480), (30, 120, 200)).save(path)
    paths = photos[:10] or [path]

    tagger = tagging.ClipTagger()
    t0 = time.perf_counter()
    tagger.tag(paths[0])
    cold = time.perf_counter() - t0
    times = []
    for p in paths:
        t0 = time.perf_counter()
        tags = tagger.tag(p)
        times.append(time.perf_counter() - t0)
        print(f"{p.name}: {[n for n, _ in tags]}")
        assert len(tags) >= 3
    print(f"cold start (load model + first image): {cold:.2f}s; warm per image: max {max(times):.2f}s over {len(times)} images")
    assert max(times) < 5


# TS-18 tagging status and retry

def _failing_then_working(tmp_path):
    tagger = FakeTagger(fail=True)
    client = build_app(tmp_path, tagger).test_client()
    register(client)
    img = upload(client, (make_image(), "x.png")).get_json()["uploaded"][0]
    assert img["tagStatus"] == "not tagged"
    tagger.fail = False  # the model "recovers"
    return client, img


def test_ts18_retry_tags_a_photo_that_failed(tmp_path):
    client, img = _failing_then_working(tmp_path)
    res = client.post(f"/api/images/{img['id']}/retag")
    assert res.status_code == 202
    again = client.get("/api/images").get_json()["images"][0]
    assert again["tagStatus"] == "tagged"
    assert tag_names(again) == ["dog", "park", "grass"]


def test_ts18_retry_keeps_tags_the_user_added(tmp_path):
    client, img = _failing_then_working(tmp_path)
    client.post(f"/api/images/{img['id']}/tags", json={"name": "holiday"})
    client.post(f"/api/images/{img['id']}/retag")
    again = client.get("/api/images").get_json()["images"][0]
    assert sorted(tag_names(again)) == ["dog", "grass", "holiday", "park"]
    assert next(t for t in again["tags"] if t["name"] == "holiday")["source"] == "manual"


def test_ts18_retry_that_fails_again_goes_back_to_not_tagged(tmp_path):
    tagger = FakeTagger(fail=True)
    client = build_app(tmp_path, tagger).test_client()
    register(client)
    img = upload(client, (make_image(), "x.png")).get_json()["uploaded"][0]
    assert client.post(f"/api/images/{img['id']}/retag").status_code == 202
    assert client.get("/api/images").get_json()["images"][0]["tagStatus"] == "not tagged"


def test_ts18_cannot_retry_a_photo_that_is_already_tagged(client):
    register(client)
    img = upload_one(client)
    res = client.post(f"/api/images/{img['id']}/retag")
    assert res.status_code == 409


def test_ts18_cannot_retry_while_the_ai_is_working(client, app):
    register(client)
    img = upload_one(client)
    with app.app_context():
        from taglens.db import get_db
        get_db().execute("UPDATE images SET tag_status = 'processing' WHERE id = ?", (img["id"],))
        get_db().commit()
    assert client.post(f"/api/images/{img['id']}/retag").status_code == 409


def test_ts18_retry_is_refused_when_tagging_is_switched_off(client_no_ai):
    register(client_no_ai)
    img = upload_one(client_no_ai)
    res = client_no_ai.post(f"/api/images/{img['id']}/retag")
    assert res.status_code == 409
    assert "switched off" in res.get_json()["error"]


def test_ts18_cannot_retry_someone_elses_photo(tmp_path):
    client, img = _failing_then_working(tmp_path)
    client.post("/api/logout")
    register(client, email="bob@example.com")
    assert client.post(f"/api/images/{img['id']}/retag").status_code == 404


def test_ts18_retry_requires_login(tmp_path):
    client, img = _failing_then_working(tmp_path)
    client.post("/api/logout")
    assert client.post(f"/api/images/{img['id']}/retag").status_code == 401
