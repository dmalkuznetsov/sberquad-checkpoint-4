import os
from secrets import token_hex

import jwt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def test_app(tmp_path_factory):
    # Все запросы тестов идут в отдельную временную базу.
    path = tmp_path_factory.mktemp("db") / "tests.db"
    with pytest.MonkeyPatch.context() as env:
        env.setenv("DATABASE_URL", f"sqlite:///{path}")
        env.setenv("ADMIN_USER", "tester")
        env.setenv("ADMIN_PASSWORD", token_hex(12))
        env.setenv("JWT_SECRET", token_hex(32))
        from main import app, engine

        assert engine.url.database == str(path)
        yield app
        engine.dispose()


@pytest.fixture
def client(test_app):
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    with TestClient(test_app) as api:
        yield api
    command.downgrade(config, "base")


def login(client):
    data = {"username": "tester", "password": os.environ["ADMIN_PASSWORD"]}
    response = client.post("/token", json=data)
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_info_and_health(client):
    response = client.get("/info")
    assert response.status_code == 200
    assert len(response.json()["labels"]) == 5
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert paths["/history"]["delete"]["security"]
    assert paths["/experiments"]["post"]["security"]


def test_bad_input(client):
    for text in ["", "   ", "а" * 501, None]:
        assert client.post("/forward", json={"question": text}).status_code == 422
    assert client.post("/forward", json={"question": "???"}).status_code == 400
    assert client.get("/history?limit=0").status_code == 422
    assert client.get("/history?offset=-1").status_code == 422
    assert client.get("/history?label=no").status_code == 422
    assert client.get("/history").json() == []


def test_auth(client):
    wrong = {"username": "tester", "password": "wrong"}
    assert client.post("/token", json=wrong).status_code == 401
    assert client.delete("/history").status_code == 401
    assert client.delete("/history", headers={"Authorization": "Bearer bad"}).status_code == 401
    assert client.post("/experiments", json={"method": "BoW", "c": 2}).status_code == 401
    expired = jwt.encode({"sub": "tester", "exp": 1}, os.environ["JWT_SECRET"], algorithm="HS256")
    assert client.delete("/history", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_prediction_history_and_delete(client):
    data = {"question": " Где умер Рафаэль Санти? "}
    response = client.post("/forward", json=data)
    assert response.status_code == 200
    item = response.json()
    assert item["question"] == data["question"].strip()
    assert item["label"] == "Место"
    assert 0 < item["confidence"] <= 1
    url = f"/history/{item['id']}"
    assert client.get(url).json() == item
    assert client.delete("/history").status_code == 401
    assert client.get("/history").json() == [item]
    assert client.delete("/history", headers=login(client)).json() == {"deleted": 1}
    assert client.get("/history").json() == []
    assert client.get(url).status_code == 404


def test_filter_and_pages(client):
    items = []
    for question in ["Когда родился Пушкин?", "Сколько дней в году?", "Когда открыли музей?"]:
        items.append(client.post("/forward", json={"question": question}).json())
    assert client.get("/history?limit=1&offset=1").json() == [items[1]]
    params = {"label": "Время", "limit": 1, "offset": 1}
    assert client.get("/history", params=params).json() == [items[0]]


def test_experiments(client):
    models = client.get("/experiments").json()
    assert [row["method"] for row in models] == ["BoW", "TF-IDF"]
    assert client.get("/experiments/1/metrics").json()["macro_f1"] > 0.7
    assert client.get("/experiments/99/metrics").status_code == 404
    headers = login(client)
    data = {"method": "TF-IDF", "c": 0.5}
    response = client.post("/experiments", json=data, headers=headers)
    assert response.status_code == 201
    assert client.post("/experiments", json=data, headers=headers).status_code == 400
    model_id = response.json()["id"]
    request = {"question": "Сколько дней в году?", "experiment_id": model_id}
    assert client.post("/forward", json=request).json()["experiment_id"] == model_id
    rows = client.get("/models/compare?metric=accuracy").json()
    scores = [row["accuracy"] for row in rows]
    assert len(rows) == 3
    assert scores == sorted(scores, reverse=True)
