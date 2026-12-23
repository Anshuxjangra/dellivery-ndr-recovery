from app.db.repo import Row, engine, get, history, rows
from app.domain.errors import Failure

from .orchestrator import handoff, serial


async def queue() -> Row:
    async with engine.begin() as c:
        items = await rows(
            c,
            "SELECT id,awb,status,language,brand,reason,outcome,updated FROM threads ORDER BY updated DESC",
        )
        metrics = (
            await rows(
                c,
                """SELECT count(*) contacted,count(*) FILTER(WHERE resolved IS NOT NULL) resolved,
  coalesce(round(100.0*count(*) FILTER(WHERE outcome IN ('reattempt','address','payment-mode'))/nullif(count(*),0),1),0) rescued_pct,
  coalesce(round(avg(extract(epoch from resolved-created))::numeric,1),0) avg_time_to_resolve FROM threads""",
            )
        )[0]
        return dict(items=items, metrics=metrics)


async def thread(id: str, public: bool = False) -> Row:
    async with engine.begin() as c:
        r = await get(c, id, False)
        items = await history(c, id)
        if public:
            items = [
                x for x in items if x["event"] in ("inbound_received", "outbound_sent")
            ]
        return dict(status=r["status"], events=items)


async def takeover(id: str) -> None:
    async with serial(id), engine.begin() as c:
        r = await get(c, id)
        if r["status"] == "human":
            return
        if r["status"] not in ("waiting", "active", "confirming"):
            raise Failure(409)
        await handoff(c, id)
