import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import re
import unicodedata
import logging
import os
from time import monotonic

from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from langchain.agents import create_agent
from langchain_core.tools import tool
from pydantic import BaseModel, StringConstraints
from typing import Annotated
from uuid import uuid4

from llm import build_model
from read_key import api_key, load_settings, model_settings

logger = logging.getLogger("uvicorn.error")
TOPICS = {
    "aws": "ECR stores the image, ECS schedules the service, Fargate supplies compute, and CloudWatch receives logs.",
    "gcp": "Artifact Registry stores the image, Cloud Run serves the container, and Cloud Logging receives logs.",
    "secret": "Supply credentials when the container starts. Keep their values out of the image and application logs.",
}


@tool
def lookup_lab_topic(topic: str) -> str:
    """Look up Day 16 course notes for aws, gcp, or secret."""
    return TOPICS.get(topic.strip().lower(), "Available topics: aws, gcp, secret.")


VIETNAM_TZ = timezone(timedelta(hours=7), name="Asia/Ho_Chi_Minh")


@tool
def get_current_vietnam_time() -> str:
    """Read the actual current date and time in Vietnam (UTC+7) from the system clock."""
    now = datetime.now(timezone.utc).astimezone(VIETNAM_TZ)
    return now.strftime("Hiện tại là %H:%M:%S (giờ Việt Nam, UTC+7), ngày %d/%m/%Y.")


def is_current_time_question(message: str) -> bool:
    normalized = "".join(
        char for char in unicodedata.normalize("NFD", message.casefold())
        if unicodedata.category(char) != "Mn"
    ).replace("đ", "d")
    normalized = " ".join(re.sub(r"[^\w\s]", " ", normalized).split())
    return re.fullmatch(
        r"(?:(?:bay gio|hien tai|luc nay) (?:la )?may gio(?: roi)?|"
        r"may gio(?: roi)?|hom nay (?:la )?ngay (?:may|bao nhieu))"
        r"(?: (?:o |tai |gio )?(?:viet nam|vn))?", normalized
    ) is not None


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = load_settings()
    app.state.provider, app.state.model = model_settings(settings)
    app.state.release = os.environ.get("APP_VERSION", "local")
    model = build_model(app.state.provider, app.state.model, api_key(settings, app.state.provider))
    app.state.agent = create_agent(
        model=model,
        tools=[lookup_lab_topic, get_current_vietnam_time],
        system_prompt=(
            "You are the Day 16 cloud deployment teaching assistant. "
            "When asked about the Day 16 lab on AWS or Google Cloud, or about its "
            "handling of secrets, use lookup_lab_topic before answering. "
            "For questions about the current time or date, use get_current_vietnam_time. "
            "Never guess the current time or date. This clock tool reports Vietnam time (UTC+7). "
            "Answer briefly in the language of the user's question."
        ),
    )
    logger.info("agent_ready version=%s provider=%s model=%s", app.state.release, app.state.provider, app.state.model)
    yield


app = FastAPI(title="Day 16 Chatbot", version="1.0.0", lifespan=lifespan)


@app.get('/', include_in_schema=False)
def homepage():
    return FileResponse(Path(__file__).with_name('index.html'))


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)]


class ChatResponse(BaseModel):
    reply: str
    version: str
    model: str
    provider: str
    request_id: str


@app.get("/healthz")
@app.get("/ready")
async def health():
    return {"status": "ok"}


@app.get("/version")
async def version(request: Request):
    return {
        "version": request.app.state.release,
        "provider": request.app.state.provider,
        "model": request.app.state.model,
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, request: Request):
    state = request.app.state
    request_id = uuid4().hex
    started = monotonic()

    try:
        if is_current_time_question(payload.message):
            reply = get_current_vietnam_time.invoke({})
            tool_calls = 1
        else:
            async with asyncio.timeout(40):
                result = await state.agent.ainvoke(
                    {"messages": [{"role": "user", "content": payload.message}]},
                    config={"recursion_limit": 8},
                )
            reply = result["messages"][-1].text.strip()
            tool_calls = sum(message.type == "tool" for message in result["messages"])
        if not reply:
            raise ValueError("Empty agent response")
    except Exception as error:
        logger.warning("chat_failed request_id=%s error_type=%s", request_id, type(error).__name__)
        raise HTTPException(
            status_code=502,
            detail={"message": "Chat provider unavailable", "request_id": request_id},
        ) from None

    logger.info(
        "chat_ok request_id=%s version=%s latency_ms=%.0f tool_calls=%d",
        request_id,
        state.release,
        (monotonic() - started) * 1000,
        tool_calls,
    )
    return ChatResponse(
        reply=reply, version=state.release, provider=state.provider, model=state.model, request_id=request_id
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
