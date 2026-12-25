import os
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.db.repo import Row
from app.domain.errors import Failure
from app.integrations.tms.client import TMS
from app.services import ops, orchestrator, review
from app.services.demo import walkthrough
from app.services.preview import practice


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Start(Input):
    awb: str = Field(pattern="^[A-Za-z0-9_-]{1,80}$")
    tms_api_key: SecretStr = Field(min_length=1, max_length=500)


class Message(Input):
    text: str = Field(min_length=1, max_length=1200)


class Replies(BaseModel):
    messages: list[Message]


class Started(Replies):
    conversation_id: str


def guard(authorization: Annotated[str, Header()] = "") -> None:
    if not secrets.compare_digest(
        authorization.encode(), ("Bearer " + os.environ["OPS_TOKEN"]).encode()
    ):
        raise Failure(401)


def enabled() -> None:
    if os.getenv("ENABLE_EVAL_HOOKS", "false").lower() != "true":
        raise Failure(404)


router = APIRouter(prefix="/api")
admin = APIRouter(prefix="/ops", dependencies=[Depends(guard)])


@router.post("/eval/conversations", dependencies=[Depends(enabled)])
async def create(body: Start) -> Started:
    key = body.tms_api_key.get_secret_value()
    if not key.isascii() or not key.isprintable() or " " in key:
        raise Failure(422)
    id, msg = await orchestrator.start(TMS(key), key, body.awb)
    return Started(conversation_id=id, messages=[Message(text=m) for m in msg])


@router.post("/eval/conversations/{id}/messages", dependencies=[Depends(enabled)])
@router.post("/chat/{id}/messages")
async def message(id: str, body: Message) -> Replies:
    return Replies(
        messages=[Message(text=m) for m in await orchestrator.turn(id, body.text)]
    )


@router.get("/chat/{id}")
async def chat(id: str) -> Row:
    return await ops.thread(id, True)


@admin.get("/queue")
async def queue() -> Row:
    return await ops.queue()


@admin.get("/threads/{id}")
async def thread(id: str) -> Row:
    return await ops.thread(id)


@admin.post("/threads/{id}/takeover")
async def take(id: str) -> None:
    await ops.takeover(id)


@admin.post("/threads/{id}/messages")
async def desk_reply(id: str, body: Message) -> None:
    await ops.send(id, body.text)


@admin.post("/threads/{id}/verify")
async def verify(id: str) -> dict[str, int]:
    return await review.verify(id)


router.include_router(admin)


@router.get("/demo/{case}")
async def demo_case(
    case: Literal["retry", "address", "prepaid", "stop", "intent"],
    fault: Literal["saved", "conflict", "blocked", "normal"] = "saved",
) -> list[Row]:
    return await walkthrough(case, fault)


class PracticeInput(Input):
    reason: Literal[
        "CUSTOMER_NOT_REACHABLE",
        "ADDRESS_ISSUE",
        "COD_NOT_READY",
        "CUSTOMER_REFUSED",
        "CUSTOMER_NOT_ORDERED",
    ] = "CUSTOMER_NOT_REACHABLE"
    language: Literal["en", "hi", "hinglish", "ta"] = "en"
    cursor: str | None = Field(default=None, max_length=16384)
    text: str | None = Field(default=None, min_length=1, max_length=500)


@router.post("/preview")
async def preview(body: PracticeInput) -> dict[str, object]:
    return await practice(body.reason, body.language, body.cursor, body.text)
