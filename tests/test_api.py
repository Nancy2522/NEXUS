from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_home_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["project"] == "NEXUS"


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_project_info():
    response = client.get("/api/v1/info")

    assert response.status_code == 200
    assert response.json()["name"] == "NEXUS"


def test_get_workflows():
    response = client.get("/api/v1/workflows")

    assert response.status_code == 200
    assert isinstance(response.json(), list)