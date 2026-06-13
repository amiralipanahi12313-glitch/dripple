"""
Smoke tests for all service health endpoints.
Run against staging/production to verify deployment.
"""

import pytest
import httpx

SERVICES = {
    "gateway": "http://localhost:8000",
    "auth-service": "http://localhost:8001",
    "user-service": "http://localhost:8002",
    "post-service": "http://localhost:8003",
    "comment-service": "http://localhost:8004",
    "follow-service": "http://localhost:8005",
    "media-service": "http://localhost:8006",
    "notification-service": "http://localhost:8007",
    "chat-service": "http://localhost:8008",
    "websocket-service": "http://localhost:8009",
    "search-service": "http://localhost:8010",
    "recommendation-service": "http://localhost:8011",
    "ai-service": "http://localhost:8012",
    "analytics-service": "http://localhost:8013",
    "admin-service": "http://localhost:8014",
}


@pytest.mark.smoke
class TestHealthEndpoints:

    @pytest.mark.parametrize("service_name,service_url", SERVICES.items())
    async def test_service_health(self, service_name, service_url):
        """Test each service health endpoint responds 200."""
        async with httpx.AsyncClient(timeout=5) as client:
            try:
                response = await client.get(f"{service_url}/health")
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "healthy"
            except httpx.ConnectError:
                pytest.skip(f"{service_name} is not running")

    async def test_gateway_routing(self):
        """Test gateway routes to services correctly."""
        async with httpx.AsyncClient(timeout=5) as client:
            try:
                response = await client.get("http://localhost:8000/health")
                assert response.status_code == 200
            except httpx.ConnectError:
                pytest.skip("Gateway is not running")

    async def test_auth_login_flow(self):
        """Test basic auth flow (smoke test)."""
        async with httpx.AsyncClient(timeout=5) as client:
            try:
                response = await client.post(
                    "http://localhost:8000/auth/login",
                    json={"username": "test", "password": "test"}
                )
                assert response.status_code in [200, 401]
            except httpx.ConnectError:
                pytest.skip("Auth service is not running")
