"""
Rate Limiting Middleware
"""

from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from datetime import datetime, timedelta
import time
import asyncio


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple in-memory rate limiting middleware."""

    def __init__(self, app, max_requests: int = 100, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = {}

    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host
        now = time.time()
        window_start = now - self.window_seconds

        # Clean old entries
        self.requests = {
            ip: [t for t in times if t > window_start]
            for ip, times in self.requests.items()
        }

        # Get client requests
        client_requests = self.requests.get(client_ip, [])

        if len(client_requests) >= self.max_requests:
            raise HTTPException(status_code=429, detail="Too many requests")

        client_requests.append(now)
        self.requests[client_ip] = client_requests

        response = await call_next(request)
        return response
