from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
import uuid
import json
from datetime import datetime

from models.schemas import ChatRequest, ChatResponse, LLMTier
from config import settings

router = APIRouter(prefix="/api/chat", tags=["chat"])

# Simple in-memory conversation store
conversations: dict[str, list[dict]] = {}


@router.post("", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Send a message to the Agentic Node agent and get a response."""
    from services.agent_service import agent_service

    # Create or retrieve conversation
    conv_id = request.conversation_id or str(uuid.uuid4())
    if conv_id not in conversations:
        conversations[conv_id] = []

    # Add user message to history
    conversations[conv_id].append({
        "role": "user",
        "content": request.message,
        "timestamp": datetime.utcnow().isoformat(),
    })

    # Determine LLM tier
    tier = request.llm_tier
    if tier == LLMTier.CLOUD and not settings.is_cloud_llm_configured():
        tier = LLMTier.LOCAL

    # Process through the Agent (Conductor)
    result = await agent_service.process_query(
        query=request.message,
        conversation_history=conversations[conv_id],
        llm_tier=tier,
    )

    # Add assistant response to history
    conversations[conv_id].append({
        "role": "assistant",
        "content": result.response,
        "timestamp": datetime.utcnow().isoformat(),
    })

    result.conversation_id = conv_id
    return result


@router.post("/stream")
async def chat_stream(request: ChatRequest):
    """Stream a response from the Agentic Node agent using SSE."""
    from services.agent_service import agent_service

    conv_id = request.conversation_id or str(uuid.uuid4())
    if conv_id not in conversations:
        conversations[conv_id] = []

    conversations[conv_id].append({
        "role": "user",
        "content": request.message,
        "timestamp": datetime.utcnow().isoformat(),
    })

    tier = request.llm_tier
    if tier == LLMTier.CLOUD and not settings.is_cloud_llm_configured():
        tier = LLMTier.LOCAL

    async def event_generator():
        full_response = ""
        async for chunk in agent_service.process_query_stream(
            query=request.message,
            conversation_history=conversations[conv_id],
            llm_tier=tier,
        ):
            if chunk.get("type") == "token":
                full_response += chunk["content"]
                yield f"data: {json.dumps(chunk)}\n\n"
            elif chunk.get("type") in ("sources", "privacy_report", "done"):
                yield f"data: {json.dumps(chunk)}\n\n"

        conversations[conv_id].append({
            "role": "assistant",
            "content": full_response,
            "timestamp": datetime.utcnow().isoformat(),
        })

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@router.get("/history/{conversation_id}")
async def get_history(conversation_id: str):
    """Get conversation history."""
    if conversation_id not in conversations:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"conversation_id": conversation_id, "messages": conversations[conversation_id]}
