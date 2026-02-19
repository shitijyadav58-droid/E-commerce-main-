from fastapi import APIRouter

from models.schemas import ChatRequest, ChatResponse
from services.chat_service import handle_chat

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    response = handle_chat(req.message)
    return ChatResponse(
        reply=response["reply"],
        intent=response["intent"],
        confidence=float(response["confidence"]),
    )
