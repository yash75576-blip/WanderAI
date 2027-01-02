import pytest

from app.core.config import Settings


def test_register_login_and_me(client):
    register = client.post(
        "/api/auth/register",
        json={"name": "Yash", "email": "yash@example.com", "password": "password123"},
    )
    assert register.status_code == 201
    assert "access_token" in register.json()
    assert register.json()["user"]["email"] == "yash@example.com"
    assert "hashed_password" not in register.json()["user"]

    duplicate = client.post(
        "/api/auth/register",
        json={"name": "Yash", "email": "yash@example.com", "password": "password123"},
    )
    assert duplicate.status_code == 409

    login = client.post(
        "/api/auth/login",
        json={"email": "yash@example.com", "password": "password123"},
    )
    assert login.status_code == 200

    token = login.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["name"] == "Yash"


def test_preferences(client, auth_headers):
    payload = {
        "preferred_categories": ["Relaxation", "Culture"],
        "budget_min": 5000,
        "budget_max": 25000,
        "preferred_travel_type": "Family",
        "preferred_locations": ["West India"],
        "interests": ["food", "beaches"],
        "age_group": "18-25",
        "metadata": {"pace": "slow"},
    }
    update = client.put("/api/preferences", json=payload, headers=auth_headers)
    assert update.status_code == 200
    assert update.json()["preferred_categories"] == ["Relaxation", "Culture"]
    assert update.json()["metadata"]["pace"] == "slow"

    get_response = client.get("/api/preferences", headers=auth_headers)
    assert get_response.status_code == 200
    assert get_response.json()["budget_max"] == 25000


def test_interactions_and_saved_places(client, auth_headers):
    interaction = client.post(
        "/api/interactions",
        json={
            "interaction_type": "viewed_place",
            "place_id": "place-1",
            "metadata": {"screen": "recommendations"},
        },
        headers=auth_headers,
    )
    assert interaction.status_code == 201
    assert interaction.json()["metadata"]["screen"] == "recommendations"

    saved = client.post(
        "/api/saved-places",
        json={"place_id": "place-1", "place_data": {"name": "Solang Valley"}},
        headers=auth_headers,
    )
    assert saved.status_code == 201

    list_response = client.get("/api/saved-places", headers=auth_headers)
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1

    delete_response = client.delete("/api/saved-places/place-1", headers=auth_headers)
    assert delete_response.status_code == 204


def recommend(client, headers, query=None, **filters):
    response = client.post(
        "/api/recommendations", json={"query": query, "filters": filters, "context": {}}, headers=headers
    )
    assert response.status_code == 200
    return response.json()["recommendations"]


def test_recommendations_come_from_the_dataset(client, auth_headers):
    results = recommend(client, auth_headers, "heritage places in Jaipur", category="All")
    assert results[0]["city"] == "Jaipur"
    assert results[0]["category"] == "Heritage"
    assert results[0]["id"].startswith("poi_")
    assert results[0]["isTopPick"] and results[0]["matchReasons"]
    assert len(results[0]["cost"].split(".")[1]) == 2


def test_region_filter(client, auth_headers):
    results = recommend(client, auth_headers, "quiet weekend", region="West India")
    assert results
    assert {r["region"] for r in results} == {"West India"}


def test_disliked_place_drops_and_likes_personalise(client, auth_headers):
    before = recommend(client, auth_headers)
    client.post(
        "/api/interactions", json={"interaction_type": "disliked_place", "place_id": before[0]["id"]}, headers=auth_headers
    )
    liked = recommend(client, auth_headers, "places in Gokarna")[0]
    client.post(
        "/api/interactions", json={"interaction_type": "liked_place", "place_id": liked["id"]}, headers=auth_headers
    )
    after = recommend(client, auth_headers)
    assert not {before[0]["id"], liked["id"]} & {r["id"] for r in after}
    assert {r["region"] for r in after[:5]} == {"South India"} != {r["region"] for r in before[:5]}


def test_demo_accounts_are_private_and_personal(client):
    first, second = (client.post("/api/auth/demo").json() for _ in range(2))
    assert first["user"]["id"] != second["user"]["id"]
    assert client.post("/api/auth/login", json={"email": first["user"]["email"], "password": "anything-at-all"}).status_code == 401
    headers = {"Authorization": f"Bearer {first['access_token']}"}
    top = recommend(client, headers)[:5]
    assert {place["region"] for place in top} == {"South India"}


def test_production_refuses_a_public_signing_key():
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(_env_file=None, app_env="production", jwt_secret_key="replace-with-a-long-random-secret")
    assert len(Settings(_env_file=None, app_env="development", jwt_secret_key="").jwt_secret_key) >= 32


def test_evaluation_report(client, auth_headers):
    assert client.get("/api/evaluation").status_code in (401, 403)
    report = client.get("/api/evaluation", headers=auth_headers).json()
    assert report["search"]["queries"] == 120


def test_deleting_an_account_removes_everything_and_nobody_else(client):
    from app.core.database import get_db
    from app.main import app
    from app.models import Interaction, Preference, SavedPlace, User

    tokens = [client.post("/api/auth/demo").json()["access_token"] for _ in range(2)]
    gone, kept = ({"Authorization": f"Bearer {t}"} for t in tokens)
    place = client.post("/api/recommendations", json={}, headers=gone).json()["recommendations"][0]["id"]
    for who in (gone, kept):
        assert client.post("/api/saved-places", json={"place_id": place}, headers=who).status_code == 201

    assert client.delete("/api/users/me").status_code == 401
    assert client.delete("/api/users/me", headers=gone).status_code == 204
    assert client.get("/api/users/me", headers=gone).status_code == 401
    assert client.get("/api/users/me", headers=kept).status_code == 200
    db = next(app.dependency_overrides[get_db]())
    left = db.query(User).one().id
    for table in (Interaction, Preference, SavedPlace):
        assert {row.user_id for row in db.query(table)} == {left}
