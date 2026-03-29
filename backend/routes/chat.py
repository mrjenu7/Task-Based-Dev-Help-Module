from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from services.chat_service import get_chat_response

router = APIRouter()


class ChatRequest(BaseModel):
    query: str
    room_id: Optional[str] = None
    chat_id: Optional[str] = None


@router.post("")
@router.post("/")
async def chat_endpoint(data: ChatRequest):
    room_id = data.room_id or data.chat_id
    if not room_id:
        raise HTTPException(status_code=422, detail="room_id is required")

    return await get_chat_response(
        user_message=data.query,
        room_id=room_id
    )
