import pytest

from tests.conftest import Shopper, error_code

PROFILE = {"city": "Pune", "diet": "veg", "allergens": ["Peanuts"], "default_budget": 400}


def test_sign_up_then_log_in(client):
    account = {"email": "Asha@Example.com", "password": "correct-horse"}
    assert client.post("/api/auth/signup", json=account | {"profile": PROFILE}).status_code == 200

    again = client.post("/api/auth/signup", json=account | {"profile": PROFILE})
    assert error_code(again) == "EMAIL_TAKEN"

    login = client.post("/api/auth/login", json=account | {"email": "asha@example.com"})
    profile = Shopper(client, login.json()["token"]).get("/profile").json()
    assert (profile["city"], profile["allergens"]) == ("Pune", ["peanut"])


def test_wrong_password_and_unknown_email_look_the_same(client):
    signup = {"email": "ravi@example.com", "password": "correct-horse", "profile": PROFILE}
    client.post("/api/auth/signup", json=signup)

    wrong = client.post(
        "/api/auth/login", json={"email": "ravi@example.com", "password": "wrong-pass"}
    )
    unknown = client.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": "wrong-pass"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
def test_eval_token_contract(client, diet):
    body = {"diet": diet, "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
    response = client.post("/api/eval/token", json=body)
    assert list(response.json()) == ["token"]

    profile = Shopper(client, response.json()["token"]).get("/profile").json()
    assert (profile["diet"], profile["default_budget"]) == (diet, 500)


@pytest.mark.parametrize("token", ["", "garbage", "a.b.c"])
def test_bad_tokens_are_rejected(client, token):
    assert Shopper(client, token).get("/cart").status_code == 401


def test_missing_token_is_rejected(client):
    assert client.get("/api/cart").status_code == 401


def test_untracked_allergen_gives_a_warning(new_shopper):
    assert "sesame" in new_shopper(allergens=["sesame"]).get("/profile").json()["warnings"][0]
