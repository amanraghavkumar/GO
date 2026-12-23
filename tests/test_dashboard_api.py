def test_index_served(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "GameOrbit" in res.text


def test_health_empty_library(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["games"] == 1  # the conftest demo definition only


def test_state_shape(client):
    body = client.get("/api/state").json()
    assert body["games"][0]["id"] == "demo"
    assert "themes" in body and body["theme"] == "midnight"


def test_list_and_search_games(client):
    assert len(client.get("/api/games").json()) == 1
    assert client.get("/api/games", params={"query": "zzz"}).json() == []


def test_unknown_game_404(client):
    assert client.get("/api/games/nope").status_code == 404
    assert client.post("/api/games/nope/launch").status_code == 404


def test_settings_get_put_and_validation(client):
    data = client.get("/api/games/demo/settings").json()
    assert data["values"]["speed"] == 10
    assert client.put("/api/games/demo/settings", json={"speed": 25}).json()["values"]["speed"] == 25
    assert client.put("/api/games/demo/settings", json={"speed": 999}).status_code == 422
    assert client.put("/api/games/demo/settings", json={"unknown": 1}).status_code == 422
    assert client.post("/api/games/demo/settings/reset").json()["values"]["speed"] == 10


def test_favorite_toggle_api(client):
    assert client.post("/api/games/demo/favorite").json() == {"game_id": "demo", "favorited": True}
    assert client.get("/api/favorites").json() == ["demo"]


def test_theme_switch(client):
    res = client.put("/api/themes", json={"theme": "ember"})
    assert res.status_code == 200 and res.json()["id"] == "ember"
    assert client.put("/api/themes", json={"theme": "nope"}).status_code == 422


def test_stop_non_running_409(client):
    assert client.post("/api/games/demo/stop").status_code == 409


def test_static_files_served_and_traversal_blocked(client):
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/../config.py").status_code == 404


def test_websocket_rejects_non_loopback_origin(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    # The server closes with 4403 before accepting, so the client raises.
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"Origin": "https://evil.example"}) as ws:
            ws.receive_json()
