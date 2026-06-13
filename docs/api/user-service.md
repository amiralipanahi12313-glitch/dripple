# User Service API

Base URL: /users

## Endpoints

### GET /users/{user_id}

Get user profile by ID.

Response (200):

{
    "id": 1,
    "username": "johndoe",
    "email": "john@example.com",
    "bio": "Digital creator based in NYC",
    "profile_pic": "https://cdn.dripple.com/avatars/johndoe.jpg",
    "theme_color": "#0095f6",
    "is_verified": true,
    "is_private": false,
    "is_suspended": false,
    "created_at": "2026-01-15T08:00:00Z"
}

### GET /users/username/{username}

Get user profile by username.

Response: Same as above.

### PUT /users/{user_id}

Update user profile.

Request body:

{
    "bio": "Updated bio text",
    "email": "newemail@example.com",
    "is_private": true
}

Response:

{
    "status": "updated"
}

### POST /users (Internal)

Create a new user (called by Auth Service).

Request body:

{
    "username": "johndoe",
    "email": "john@example.com",
    "password": "StrongP@ssw0rd!"
}

Response (201): User object.
