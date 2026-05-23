# Tests for the Hello World API endpoint
# Uses FastAPI TestClient for HTTP-level testing without a running server

from fastapi.testclient import TestClient

from src.main import app

client = TestClient(app)


class TestHelloWorldAPI:
    def test_get_hello_returns_200_with_default_greeting(self):
        response = client.get("/hello")
        assert response.status_code == 200
        assert response.json() == {"message": "Hello, World!"}

    def test_get_hello_with_name_param_returns_personalized_greeting(self):
        response = client.get("/hello?name=Alice")
        assert response.status_code == 200
        assert response.json() == {"message": "Hello, Alice!"}

    def test_root_endpoint_returns_404(self):
        response = client.get("/")
        assert response.status_code == 404

    def test_hello_response_content_type_is_json(self):
        response = client.get("/hello")
        assert response.headers["content-type"] == "application/json"

    def test_hello_with_empty_name_returns_default(self):
        response = client.get("/hello?name=")
        assert response.status_code == 200
        assert response.json() == {"message": "Hello, World!"}
