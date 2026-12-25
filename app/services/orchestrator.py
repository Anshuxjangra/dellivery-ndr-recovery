import os
import secrets
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.db.repo import Row, engine, event, get, history, rows, update
from app.domain.address import missing
from app.domain.copy import opener, proposal, say
from app.domain.errors import Failure
from app.domain.identity import write_key
from app.domain.state_machine import Decision, lang
from app.integrations.tms.client import TMS
from app.privacy.tokenizer import mask
from app.privacy.vault import reveal, seal

from .config import policy
from .understanding import understand

locks = create_async_engine(
    os.environ["DATABASE_URL"],
    pool_size=6,
    max_overflow=0,
    pool_timeout=90,
    connect_args={"timeout": 8, "command_timeout": 120},
)


@asynccontextmanager
async def serial(id: str) -> AsyncGenerator[None, None]:
    async with locks.begin() as c:
        await c.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:id,0))"), {"id": id}
        )
        yield


async def reply(c: AsyncConnection, id: str, msg: str) -> list[str]:
    await event(c, id, "outbound_sent", msg)
    return [msg]


async def start(
    t: TMS, key: str, awb: str, ndr: Row | None = None
) -> tuple[str, list[str]]:
    if ndr is None:
        ndr = await anext(t.feed(awb), None)
    if not ndr:
        raise Failure(404)
    cfg = policy(ndr["brand"])
    l = ndr["customer"].get("preferred_language")
    if l not in cfg.languages:
        l = cfg.languages[0]
    id = secrets.token_urlsafe(24)
    async with engine.begin() as c:
        created = await rows(
            c,
            """INSERT INTO threads(id,tenant,awb,secret,brand,reason,language)
 VALUES(:id,:t,:a,:s,:b,:r,:l) ON CONFLICT DO NOTHING RETURNING id""",
            id=id,
            t=t.tenant,
            a=awb,
            s=seal([key, ndr["address"]["city"]]),
            b=ndr["brand"],
            r=ndr["reason_code"],
            l=l,
        )
        if not created:
            old = (
                await rows(
                    c,
                    "SELECT id,status FROM threads WHERE tenant=:t AND awb=:a",
                    t=t.tenant,
                    a=awb,
                )
            )[0]
            if old["status"] != "waiting" or ndr.get("_poll"):
                return old["id"], []
            return old["id"], [str((await history(c, old["id"]))[1]["body"])]
        await event(c, id, "ndr_ingested")
        return id, await reply(
            c, id, (cfg.greeting + " " + opener(ndr["reason_code"], l)).strip()
        )


async def handoff(c: AsyncConnection, id: str) -> None:
    await update(c, id, "human")
    await event(c, id, "human_takeover")


async def execute(
    r: Row, t: TMS, action: str, data: Row, idem: str, recover: bool
) -> list[str]:
    id = r["id"]

    async def audit(name: str) -> None:
        async with engine.begin() as c:
            await event(c, id, name, action + " " + idem[:12])
            if name == "tms_write_attempt":
                await c.execute(
                    text(
                        "UPDATE tms_write_ledger SET attempts=attempts+1,updated=now() WHERE tenant=:t AND idempotency_key=:k"
                    ),
                    {"t": t.tenant, "k": idem},
                )

    ok = await t.write(r["awb"], action, data, idem, audit, recover)
    async with engine.begin() as c:
        state = "COMMITTED" if ok else "UNCERTAIN_NEEDS_RECONCILE"
        await c.execute(
            text(
                "UPDATE tms_write_ledger SET state=:s,updated=now() WHERE tenant=:t AND idempotency_key=:k"
            ),
            {"s": state, "t": t.tenant, "k": idem},
        )
        await event(c, id, "tms_" + state.lower(), action)
        if action == "opt-out":
            return []
        if ok:
            await update(c, id, "resolved", outcome=action)
        else:
            await handoff(c, id)
        return await reply(
            c, id, say("done_" + action if ok else "human", r["language"])
        )


async def turn(id: str, raw: str) -> list[str]:
    async with serial(id):
        async with engine.begin() as c:
            r = await get(c, id)
            if r["status"] == "opted_out":
                return []
            p = reveal(r["pending"]) if r["pending"] else {}
            private = mask(raw)
            automation = r["status"] in ("waiting", "confirming", "active")
            d, model_event = await understand(
                private.restore(),
                p,
                datetime.now(ZoneInfo("Asia/Kolkata")).date(),
                r["reason"] if r["status"] == "waiting" else "",
                use_model=automation,
            )
            await event(c, id, "inbound_received", raw)
            await event(c, id, "pii_masked", private.display)
            if model_event:
                await event(c, id, model_event)
            if d.kind != "opt-out" and not automation:
                return []
            key, city = reveal(r["secret"])
            t = TMS(key)
            l = lang(raw.lower(), r["language"])
            cfg = policy(r["brand"])
            if d.kind != "opt-out" and (
                l not in cfg.languages
                or (
                    d.kind in ("address", "reattempt", "payment-mode", "rto")
                    and d.kind not in cfg.actions
                )
            ):
                d = Decision("human")
            r["language"] = l
            await c.execute(
                text("UPDATE threads SET language=:l WHERE id=:i"), {"l": l, "i": id}
            )
            idem = write_key(r["awb"], d.kind, d.data) if d.execute else None
            if idem is not None:
                if d.kind == "opt-out":
                    await event(c, id, "opt_out")
                await update(c, id, "opted_out" if d.kind == "opt-out" else "writing")
                await c.execute(
                    text("""INSERT INTO tms_write_ledger(tenant,idempotency_key,conversation_id,action,payload,state)
 VALUES(:t,:k,:i,:a,:p,'PENDING')"""),
                    {"t": t.tenant, "k": idem, "i": id, "a": d.kind, "p": seal(d.data)},
                )
                await event(c, id, "tms_pending", d.kind)
            elif d.kind == "address":
                await update(c, id, "active", dict(d.data, draft="address"))
            else:
                return await respond(c, r, d)
        if idem is not None:
            return await execute(r, t, d.kind, d.data, idem, False)
        d.data["city"] = city
        try:
            if (await t.read("pincodes/" + d.data["pincode"])).get(
                "serviceable"
            ) is not True:
                d = Decision("unserved", dict(d.data, draft="address", pincode=""))
        except Failure as e:
            d = (
                Decision("unserved", dict(d.data, draft="address", pincode=""))
                if e.status in (400, 404, 422)
                else Decision("human")
            )
        async with engine.begin() as c:
            return await respond(c, r, d)


async def respond(c: AsyncConnection, r: Row, d: Decision) -> list[str]:
    id, l, k = r["id"], r["language"], d.kind
    if k in ("address", "payment-mode", "reattempt", "rto"):
        await update(c, id, "confirming", dict(d.data, action=k))
        return await reply(c, id, proposal(k, d.data, l))
    if k == "human":
        await handoff(c, id)
    elif k == "close_politely":
        await update(c, id, "closed")
    else:
        await update(c, id, "active", d.data)
    if k == "details":
        k = missing(d.data)
    if k == "slot" and d.data:
        k = "ask_time" if "date" in d.data else "ask_day"
    msg = say("redirect" if k == "reset" else k, l)
    if k == "invalid":
        msg += " " + say("slot", l)
    return await reply(c, id, msg)


async def recover_one(id: str) -> None:
    async with serial(id):
        async with engine.begin() as c:
            r = await get(c, id)
            pending = await rows(
                c,
                "SELECT * FROM tms_write_ledger WHERE conversation_id=:i AND state='PENDING'",
                i=id,
            )
        for w in pending:
            if r["status"] == "opted_out" and w["action"] != "opt-out":
                async with engine.begin() as c:
                    await c.execute(
                        text(
                            "UPDATE tms_write_ledger SET state='UNCERTAIN_NEEDS_RECONCILE' WHERE conversation_id=:i AND idempotency_key=:k"
                        ),
                        {"i": id, "k": w["idempotency_key"]},
                    )
                    await event(c, id, "tms_uncertain_needs_reconcile")
                continue
            await execute(
                r,
                TMS(reveal(r["secret"])[0]),
                w["action"],
                reveal(w["payload"]),
                w["idempotency_key"],
                True,
            )
