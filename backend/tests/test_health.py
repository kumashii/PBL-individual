from fastapi.testclient import TestClient


def test_health_returns_ok_when_db_is_reachable(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}


def test_health_returns_503_when_db_is_unreachable(
    client: TestClient,
    monkeypatch,
) -> None:
    def broken_check_connection() -> None:
        raise ConnectionError("database is down")

    # health.py は check_connection を名前で import しているため、health 側を差し替える。
    monkeypatch.setattr("app.api.health.check_connection", broken_check_connection)

    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json() == {"status": "error", "db": "error"}
