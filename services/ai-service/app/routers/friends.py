"""Friend Suggestions Router"""

from fastapi import APIRouter, Request, Query

router = APIRouter()


@router.get("/suggestions")
async def get_friend_suggestions(
    request: Request,
    user_id: int = Query(...),
    limit: int = Query(10, ge=1, le=50)
):
    """Get friend suggestions for a user."""
    rec_service = request.app.state.recommendation_service
    suggestions = await rec_service.get_friend_suggestions(user_id, [], limit)
    return {"user_id": user_id, "suggestions": suggestions}
