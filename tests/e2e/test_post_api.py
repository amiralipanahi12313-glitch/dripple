"""
End-to-end tests for Post API.
Requires running services.
"""

import pytest
import httpx

BASE_URL = "http://localhost:8003"


@pytest.mark.e2e
class TestPostAPI:

    @pytest.fixture
    async def client(self):
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=10) as client:
            yield client

    async def test_health_endpoint(self, client):
        """Test health check endpoint."""
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "post-service"

    async def test_create_post(self, client):
        """Test creating a post via API."""
        payload = {
            "user_id": 1,
            "caption": "E2E test post",
            "media_urls": [],
            "post_type": "regular"
        }
        response = await client.post("/posts/", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["user_id"] == 1
        assert data["caption"] == "E2E test post"
        assert "id" in data

    async def test_get_post_not_found(self, client):
        """Test getting non-existent post."""
        response = await client.get("/posts/99999")
        assert response.status_code == 404

    async def test_get_feed(self, client):
        """Test getting feed posts."""
        response = await client.get("/posts?user_id=1&limit=5")
        assert response.status_code == 200
        data = response.json()
        assert "posts" in data
        assert "total" in data
        assert isinstance(data["posts"], list)
