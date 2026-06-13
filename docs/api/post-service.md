# Post Service API

Base URL: /posts

## Endpoints

### GET /posts

Get personalized feed for a user.

Query Parameters:

- user_id (int, required): User ID
- page (int, default: 1): Page number
- limit (int, default: 20, max: 100): Items per page

Response (200):

{
    "posts": [
        {
            "id": 1,
            "user_id": 5,
            "caption": "Beautiful sunset",
            "post_type": "regular",
            "media_urls": ["https://cdn.dripple.com/posts/abc.jpg"],
            "likes_count": 42,
            "comments_count": 7,
            "view_count": 150,
            "created_at": "2026-06-13T10:30:00Z",
            "hashtags": ["nature", "sunset"]
        }
    ],
    "total": 150,
    "page": 1,
    "limit": 20,
    "has_more": true
}

### POST /posts

Create a new post.

Request body:

{
    "user_id": 1,
    "caption": "My first Dripple post!",
    "media_urls": ["https://cdn.dripple.com/posts/abc.jpg"],
    "post_type": "regular"
}

post_type options: regular, story, reel, audio

Response (201):

{
    "id": 1,
    "user_id": 1,
    "caption": "My first Dripple post!",
    "post_type": "regular",
    "media_count": 1,
    "created_at": "2026-06-13T10:30:00Z",
    "hashtags": []
}

### GET /posts/{post_id}

Get a single post by ID.

Response (200): Post object with all details.

### DELETE /posts/{post_id}

Soft delete a post (owner only).

Query Parameters:

- user_id (int, required): Owner user ID

Response:

{
    "status": "deleted",
    "post_id": 1
}

### POST /posts/{post_id}/like

Toggle like on a post.

Response:

{
    "status": "liked",
    "count": 43
}

### POST /posts/{post_id}/bookmark

Toggle bookmark on a post.

Response:

{
    "status": "bookmarked"
}

### POST /posts/{post_id}/comment

Add a comment to a post.

Request body:

{
    "user_id": 2,
    "text": "Great post!"
}

### POST /posts/{post_id}/report

Report a post.

Request body:

{
    "reporter_id": 3,
    "reason": "spam"
}

## Post Types

| Type | Description | Expiry |
|------|-------------|--------|
| regular | Standard post | Never |
| story | 24-hour story | 24 hours |
| reel | Short video | Never |
| audio | Audio post | Never |
