from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from elasticsearch import AsyncElasticsearch
from datetime import datetime, timezone
from typing import Optional, List, Dict
import os
import re

app = FastAPI(title="Search Service", version="1.0.0")

ELASTICSEARCH_URL = os.getenv("ELASTICSEARCH_URL", "http://elasticsearch:9200")

es = AsyncElasticsearch([ELASTICSEARCH_URL])

# ========================
# Index Names
# ========================
INDEX_POSTS = "dripple_posts"
INDEX_USERS = "dripple_users"
INDEX_HASHTAGS = "dripple_hashtags"

# ========================
# Schemas
# ========================
class SearchResult(BaseModel):
    id: int
    type: str
    title: str
    description: str = ""
    url: str = ""
    score: float
    thumbnail: Optional[str] = None
    extra: Dict = {}

class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]
    total: int
    took_ms: int
    page: int
    limit: int

class IndexPostRequest(BaseModel):
    post_id: int
    user_id: int
    username: str
    caption: str
    hashtags: List[str] = []
    media_url: Optional[str] = None

class IndexUserRequest(BaseModel):
    user_id: int
    username: str
    bio: str = ""
    profile_pic: Optional[str] = None

class TrendingHashtag(BaseModel):
    tag: str
    count: int

# ========================
# Index Management
# ========================
async def ensure_indices():
    """Create indices with proper mappings if they don't exist"""
    
    # Posts index
    if not await es.indices.exists(index=INDEX_POSTS):
        await es.indices.create(
            index=INDEX_POSTS,
            body={
                "settings": {
                    "number_of_shards": 3,
                    "number_of_replicas": 1,
                    "analysis": {
                        "analyzer": {
                            "dripple_analyzer": {
                                "type": "custom",
                                "tokenizer": "standard",
                                "filter": ["lowercase", "asciifolding", "stop", "snowball"]
                            }
                        }
                    }
                },
                "mappings": {
                    "properties": {
                        "post_id": {"type": "integer"},
                        "user_id": {"type": "integer"},
                        "username": {"type": "keyword"},
                        "caption": {
                            "type": "text",
                            "analyzer": "dripple_analyzer",
                            "fields": {
                                "keyword": {"type": "keyword", "ignore_above": 256}
                            }
                        },
                        "hashtags": {"type": "keyword"},
                        "media_url": {"type": "keyword"},
                        "created_at": {"type": "date"}
                    }
                }
            }
        )

    # Users index
    if not await es.indices.exists(index=INDEX_USERS):
        await es.indices.create(
            index=INDEX_USERS,
            body={
                "settings": {"number_of_shards": 2, "number_of_replicas": 1},
                "mappings": {
                    "properties": {
                        "user_id": {"type": "integer"},
                        "username": {
                            "type": "text",
                            "analyzer": "standard",
                            "fields": {
                                "keyword": {"type": "keyword"},
                                "autocomplete": {"type": "search_as_you_type"}
                            }
                        },
                        "bio": {"type": "text"},
                        "profile_pic": {"type": "keyword"},
                        "follower_count": {"type": "integer"},
                        "verified": {"type": "boolean"}
                    }
                }
            }
        )

    # Hashtags index
    if not await es.indices.exists(index=INDEX_HASHTAGS):
        await es.indices.create(
            index=INDEX_HASHTAGS,
            body={
                "settings": {"number_of_shards": 1, "number_of_replicas": 1},
                "mappings": {
                    "properties": {
                        "tag": {"type": "keyword"},
                        "count": {"type": "integer"},
                        "last_used": {"type": "date"}
                    }
                }
            }
        )

# ========================
# Startup
# ========================
@app.on_event("startup")
async def startup():
    await ensure_indices()

# ========================
# Helper Functions
# ========================
def extract_hashtags(text: str) -> List[str]:
    """Extract hashtags from text"""
    return re.findall(r'#(\w+)', text.lower())

def highlight_results(es_response: dict, field: str = "caption") -> dict:
    """Extract highlighted snippets from ES response"""
    highlights = {}
    if "hits" in es_response and "hits" in es_response["hits"]:
        for hit in es_response["hits"]["hits"]:
            if "highlight" in hit and field in hit["highlight"]:
                highlights[hit["_id"]] = "...".join(hit["highlight"][field])
    return highlights

# ========================
# Routes
# ========================
@app.get("/search", response_model=SearchResponse)
async def search_all(
    q: str = Query(..., min_length=1, max_length=200),
    type: str = Query("all", regex="^(all|posts|users|hashtags)$"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    sort: str = Query("relevance", regex="^(relevance|recent|popular)$")
):
    """
    Unified search across posts, users, and hashtags.
    Returns results in under 50ms.
    """
    if not q.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    start_time = datetime.now(timezone.utc)
    results = []
    total = 0

    # Determine which indices to search
    indices = []
    if type == "all":
        indices = [INDEX_POSTS, INDEX_USERS, INDEX_HASHTAGS]
    elif type == "posts":
        indices = [INDEX_POSTS]
    elif type == "users":
        indices = [INDEX_USERS]
    elif type == "hashtags":
        indices = [INDEX_HASHTAGS]

    # Build query
    must_clauses = []

    # Check if query starts with # (hashtag search)
    if q.startswith("#"):
        tag = q[1:].lower()
        must_clauses.append({"term": {"hashtags": tag}})
    else:
        # Multi-match across fields
        must_clauses.append({
            "multi_match": {
                "query": q,
                "fields": ["caption^3", "username^2", "bio"],
                "type": "best_fields",
                "fuzziness": "AUTO",
                "prefix_length": 1
            }
        })

    # Build sort
    sort_clause = []
    if sort == "recent":
        sort_clause.append({"created_at": {"order": "desc"}})
    elif sort == "popular":
        sort_clause.append({"_score": {"order": "desc"}})
    else:
        sort_clause.append({"_score": {"order": "desc"}})

    # Execute search
    search_body = {
        "query": {
            "bool": {
                "must": must_clauses,
                "should": [
                    {"term": {"hashtags": q.lower()}},
                    {"prefix": {"username": q.lower()}}
                ]
            }
        },
        "from": (page - 1) * limit,
        "size": limit,
        "sort": sort_clause,
        "highlight": {
            "fields": {
                "caption": {"fragment_size": 100, "number_of_fragments": 2},
                "bio": {"fragment_size": 100, "number_of_fragments": 1}
            }
        }
    }

    response = await es.search(index=indices, body=search_body)
    total = response["hits"]["total"]["value"] if "hits" in response else 0
    highlights = highlight_results(response)

    # Parse results
    for hit in response.get("hits", {}).get("hits", []):
        source = hit["_source"]
        index = hit["_index"]
        score = hit["_score"]

        if index == INDEX_POSTS:
            results.append(SearchResult(
                id=source.get("post_id", 0),
                type="post",
                title=source.get("caption", "")[:100] or "Untitled Post",
                description=highlights.get(hit["_id"], source.get("caption", "")[:200]),
                url=f"/post/{source.get('post_id')}",
                score=score,
                thumbnail=source.get("media_url"),
                extra={
                    "username": source.get("username"),
                    "hashtags": source.get("hashtags", [])
                }
            ))
        elif index == INDEX_USERS:
            results.append(SearchResult(
                id=source.get("user_id", 0),
                type="user",
                title=source.get("username", ""),
                description=source.get("bio", "")[:200],
                url=f"/profile/{source.get('username')}",
                score=score,
                thumbnail=source.get("profile_pic"),
                extra={
                    "follower_count": source.get("follower_count", 0),
                    "verified": source.get("verified", False)
                }
            ))
        elif index == INDEX_HASHTAGS:
            results.append(SearchResult(
                id=0,
                type="hashtag",
                title=f"#{source.get('tag', '')}",
                description=f"{source.get('count', 0)} posts",
                url=f"/explore?q=%23{source.get('tag', '')}",
                score=score,
                extra={
                    "count": source.get("count", 0)
                }
            ))

    end_time = datetime.now(timezone.utc)
    took_ms = int((end_time - start_time).total_seconds() * 1000)

    return SearchResponse(
        query=q,
        results=results,
        total=total,
        took_ms=took_ms,
        page=page,
        limit=limit
    )

@app.get("/search/posts", response_model=SearchResponse)
async def search_posts(
    q: str = Query(..., min_length=1),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hashtag: Optional[str] = Query(None)
):
    """Search posts only"""
    start_time = datetime.now(timezone.utc)

    must_clauses = []
    if q:
        must_clauses.append({
            "multi_match": {
                "query": q,
                "fields": ["caption^3", "hashtags^2"],
                "fuzziness": "AUTO"
            }
        })

    if hashtag:
        must_clauses.append({"term": {"hashtags": hashtag.lower()}})

    body = {
        "query": {"bool": {"must": must_clauses}} if must_clauses else {"match_all": {}},
        "from": (page - 1) * limit,
        "size": limit,
        "highlight": {"fields": {"caption": {"fragment_size": 100, "number_of_fragments": 2}}}
    }

    response = await es.search(index=INDEX_POSTS, body=body)
    total = response["hits"]["total"]["value"]
    highlights = highlight_results(response)

    results = []
    for hit in response.get("hits", {}).get("hits", []):
        source = hit["_source"]
        results.append(SearchResult(
            id=source.get("post_id", 0),
            type="post",
            title=source.get("caption", "")[:100] or "Untitled",
            description=highlights.get(hit["_id"], source.get("caption", "")[:200]),
            url=f"/post/{source.get('post_id')}",
            score=hit["_score"]
        ))

    end_time = datetime.now(timezone.utc)
    return SearchResponse(
        query=q,
        results=results,
        total=total,
        took_ms=int((end_time - start_time).total_seconds() * 1000),
        page=page,
        limit=limit
    )

@app.get("/search/users", response_model=SearchResponse)
async def search_users(
    q: str = Query(..., min_length=1),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=50)
):
    """Search users with autocomplete"""
    start_time = datetime.now(timezone.utc)

    body = {
        "query": {
            "bool": {
                "should": [
                    {"prefix": {"username": q.lower()}},
                    {"match": {"username": {"query": q, "fuzziness": "AUTO"}}},
                    {"match": {"bio": q}}
                ]
            }
        },
        "from": (page - 1) * limit,
        "size": limit
    }

    response = await es.search(index=INDEX_USERS, body=body)
    total = response["hits"]["total"]["value"]

    results = []
    for hit in response.get("hits", {}).get("hits", []):
        source = hit["_source"]
        results.append(SearchResult(
            id=source.get("user_id", 0),
            type="user",
            title=source.get("username", ""),
            description=source.get("bio", "")[:200],
            url=f"/profile/{source.get('username')}",
            score=hit["_score"],
            thumbnail=source.get("profile_pic")
        ))

    end_time = datetime.now(timezone.utc)
    return SearchResponse(
        query=q,
        results=results,
        total=total,
        took_ms=int((end_time - start_time).total_seconds() * 1000),
        page=page,
        limit=limit
    )

@app.get("/search/hashtags", response_model=List[TrendingHashtag])
async def search_hashtags(
    q: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=50)
):
    """Search hashtags"""
    # Remove # if present
    tag = q.replace("#", "").lower()

    body = {
        "query": {
            "prefix": {"tag": tag}
        },
        "size": limit,
        "sort": [{"count": {"order": "desc"}}]
    }

    response = await es.search(index=INDEX_HASHTAGS, body=body)

    results = []
    for hit in response.get("hits", {}).get("hits", []):
        source = hit["_source"]
        results.append(TrendingHashtag(
            tag=source.get("tag", ""),
            count=source.get("count", 0)
        ))

    return results

@app.get("/trending/hashtags")
async def get_trending_hashtags(
    limit: int = Query(10, ge=1, le=50)
):
    """Get trending hashtags"""
    body = {
        "query": {"match_all": {}},
        "size": limit,
        "sort": [{"count": {"order": "desc"}}]
    }

    response = await es.search(index=INDEX_HASHTAGS, body=body)

    results = []
    for hit in response.get("hits", {}).get("hits", []):
        source = hit["_source"]
        results.append(TrendingHashtag(
            tag=source.get("tag", ""),
            count=source.get("count", 0)
        ))

    return results

# ========================
# Indexing Routes (for internal use)
# ========================
@app.post("/index/post")
async def index_post(post_data: IndexPostRequest):
    """Index a post in Elasticsearch"""
    doc = {
        "post_id": post_data.post_id,
        "user_id": post_data.user_id,
        "username": post_data.username,
        "caption": post_data.caption,
        "hashtags": post_data.hashtags or extract_hashtags(post_data.caption),
        "media_url": post_data.media_url,
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    await es.index(index=INDEX_POSTS, id=str(post_data.post_id), body=doc)

    # Also index hashtags
    for tag in doc["hashtags"]:
        await increment_hashtag_count(tag)

    return {"status": "indexed", "post_id": post_data.post_id}

@app.post("/index/user")
async def index_user(user_data: IndexUserRequest):
    """Index a user in Elasticsearch"""
    doc = {
        "user_id": user_data.user_id,
        "username": user_data.username,
        "bio": user_data.bio,
        "profile_pic": user_data.profile_pic,
        "follower_count": 0,
        "verified": False
    }

    await es.index(index=INDEX_USERS, id=str(user_data.user_id), body=doc)
    return {"status": "indexed", "user_id": user_data.user_id}

@app.delete("/index/post/{post_id}")
async def delete_post_index(post_id: int):
    """Remove a post from index"""
    await es.delete(index=INDEX_POSTS, id=str(post_id), ignore=[404])
    return {"status": "deleted"}

async def increment_hashtag_count(tag: str):
    """Increment hashtag usage count"""
    try:
        # Try to update existing
        await es.update(
            index=INDEX_HASHTAGS,
            id=tag,
            body={
                "script": {
                    "source": "ctx._source.count += 1; ctx._source.last_used = params.now",
                    "params": {"now": datetime.now(timezone.utc).isoformat()}
                },
                "upsert": {
                    "tag": tag,
                    "count": 1,
                    "last_used": datetime.now(timezone.utc).isoformat()
                }
            }
        )
    except Exception:
        pass

@app.get("/health")
async def health():
    try:
        info = await es.info()
        return {
            "status": "healthy",
            "service": "search-service",
            "elasticsearch": info["version"]["number"]
        }
    except Exception as e:
        return {"status": "degraded", "error": str(e)}
