from datetime import date

from sqlalchemy import text

from app.db.repo import Row, engine, event, get, history, rows
from app.domain.errors import Failure
from app.domain.state_machine import decide
from app.integrations.tms.observations import traffic

from .orchestrator import handoff, reply, serial


async def queue() -> Row:
    async with engine.begin() as c:
        items = await rows(
            c,
            """SELECT t.id,awb,status,language,brand,reason,outcome,updated,created,reminder_sent,
            (SELECT e.event FROM timeline_events e WHERE e.conversation_id=t.id
             AND e.event IN ('inbound_received','outbound_sent') ORDER BY e.id DESC LIMIT 1) AS last_direction,
            EXISTS (SELECT 1 FROM tms_write_ledger w WHERE w.conversation_id=t.id
                    AND w.state='PENDING' AND w.updated<now()-interval '2 minutes') AS stale_write,
            extract(epoch FROM resolved-created)::float AS resolution_seconds,
            EXISTS (SELECT 1 FROM timeline_events e WHERE e.conversation_id=t.id
                    AND e.event='inbound_received') AS replied,
            EXISTS (SELECT 1 FROM tms_write_ledger w WHERE w.conversation_id=t.id
                    AND w.state='UNCERTAIN_NEEDS_RECONCILE') AS uncertain
            FROM threads t ORDER BY uncertain DESC, updated DESC, t.id""",
        )
        metrics = (
            await rows(
                c,
                """SELECT count(*) contacted,count(*) FILTER(WHERE resolved IS NOT NULL) resolved,
  coalesce(round(100.0*count(*) FILTER(WHERE outcome IN ('reattempt','address','payment-mode'))/nullif(count(*),0),1),0) rescued_pct,
  coalesce(round(avg(extract(epoch from resolved-created))::numeric,1),0) avg_time_to_resolve FROM threads""",
            )
        )[0]
        return {"items": items, "metrics": metrics, "traffic": traffic.snapshot()}


async def thread(id: str, public: bool = False) -> Row:
    async with engine.begin() as c:
        r = await get(c, id, False)
        items = await history(c, id)
        if public:
            items = [
                x for x in items if x["event"] in ("inbound_received", "outbound_sent")
            ]
        return {"status": r["status"], "events": items}


async def takeover(id: str) -> None:
    async with serial(id), engine.begin() as c:
        r = await get(c, id)
        if r["status"] == "human":
            return
        if r["status"] not in ("waiting", "active", "confirming"):
            raise Failure(409)
        await handoff(c, id)


async def send(id: str, message: str) -> None:
    async with serial(id), engine.begin() as c:
        if (await get(c, id))["status"] != "human":
            raise Failure(409)
        if decide(message, {}, date.today()).kind in (
            "no_promise",
            "close_politely",
            "opt-out",
        ):
            raise Failure(422)
        await c.execute(
            text("UPDATE threads SET updated=clock_timestamp() WHERE id=:id"),
            {"id": id},
        )
        await event(c, id, "desk_reply")
        await reply(c, id, message)
