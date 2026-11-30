"""Found by exploratory testing (EX-1): JSON fields of the wrong type (a number, a list, null) crashed
some endpoints with a 500 error. Every endpoint should answer 400 and never 500."""
import pytest
from conftest import register, upload_one

WRONG_VALUES = [12345, ["a"], {"x": 1}, None, True]


@pytest.mark.parametrize("value", WRONG_VALUES)
def test_register_and_login_with_wrong_types_are_400_or_401(client, value):
    assert client.post("/api/register", json={"email": value, "password": "password123"}).status_code == 400
    assert client.post("/api/register", json={"email": "a@b.co", "password": value}).status_code == 400
    assert client.post("/api/login", json={"email": value, "password": "password123"}).status_code == 401
    assert client.post("/api/login", json={"email": "a@b.co", "password": value}).status_code == 401


@pytest.mark.parametrize("body", [[1, 2], "text", 5, None])
def test_a_json_body_that_is_not_an_object_is_handled(client, body):
    for url in ("/api/register", "/api/login", "/api/password-reset/request", "/api/password-reset/confirm"):
        assert client.post(url, json=body).status_code in (400, 401)


@pytest.mark.parametrize("value", WRONG_VALUES)
def test_tag_name_of_the_wrong_type_is_400(client, value):
    register(client)
    img = upload_one(client)
    assert client.post(f"/api/images/{img['id']}/tags", json={"name": value}).status_code == 400
    tag = img["tags"][0]
    assert client.patch(f"/api/images/{img['id']}/tags/{tag['id']}", json={"name": value}).status_code == 400


@pytest.mark.parametrize("value", WRONG_VALUES)
def test_password_reset_with_wrong_types_is_400(client, value):
    assert client.post("/api/password-reset/request", json={"email": value}).status_code == 400
    assert client.post("/api/password-reset/confirm", json={"token": value, "password": "password123"}).status_code == 400
    assert client.post("/api/password-reset/confirm", json={"token": "abc", "password": value}).status_code == 400
