"""Content Moderation Router"""

from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

router = APIRouter()


class ModerateTextRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)
    user_id: Optional[int] = None


class ModerateImageRequest(BaseModel):
    image_url: str


@router.post("/text")
async def moderate_text(request: Request, data: ModerateTextRequest):
    """Moderate text content for NSFW, violence, hate speech, and spam."""
    moderation_service = request.app.state.moderation_service
    spam_service = request.app.state.spam_service

    # Run moderation
    mod_result = await moderation_service.moderate_text(data.text, data.user_id)

    # Run spam detection
    spam_result = await spam_service.detect_spam(data.text, data.user_id, "comment")

    return {
        "moderation": mod_result,
        "spam_detection": spam_result,
        "final_action": "block" if (
            mod_result["action"] == "block" or spam_result["action"] == "block"
        ) else ("flag" if (
            mod_result["action"] == "flag" or spam_result["action"] == "flag"
        ) else "allow")
    }


@router.post("/batch")
async def moderate_batch(request: Request, texts: list[str]):
    """Moderate multiple texts in batch."""
    moderation_service = request.app.state.moderation_service
    spam_service = request.app.state.spam_service

    results = []
    for text in texts:
        mod_result = await moderation_service.moderate_text(text)
        spam_result = await spam_service.detect_spam(text)
        results.append({
            "text": text[:100],
            "moderation": mod_result,
            "spam": spam_result
        })

    return {"results": results, "total": len(results)}


@router.post("/image")
async def moderate_image(request: Request, data: ModerateImageRequest):
    """Moderate image content."""
    moderation_service = request.app.state.moderation_service
    return await moderation_service.moderate_image(b"")  # In production: fetch image
