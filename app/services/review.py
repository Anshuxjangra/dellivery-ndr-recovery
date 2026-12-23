"""Manual reconciliation verifies shipment state without replaying a mutation."""

from sqlalchemy import text

from app.db.repo import engine, event, get, rows
from app.domain.errors import Failure
from app.integrations.tms.client import TMS, matches
from app.privacy.vault import reveal

from .orchestrator import serial


async def verify(id: str) -> dict[str, int]:
    async with serial(id):
        async with engine.begin() as c:
            r = await get(c, id)
            pending = await rows(
                c,
                """SELECT action,payload,idempotency_key FROM tms_write_ledger
                WHERE conversation_id=:id AND state='UNCERTAIN_NEEDS_RECONCILE'""",
                id=id,
            )
            if not pending:
                return {"confirmed": 0, "remaining": 0}
            await event(c, id, "desk_verification_started")
        try:
            current = await TMS(reveal(r["secret"])[0]).read("shipments/" + r["awb"])
        except Failure:
            async with engine.begin() as c:
                await event(c, id, "desk_verification_failed")
            raise
        confirmed = 0
        async with engine.begin() as c:
            for w in pending:
                action = w["action"]
                if current.get("awb") != r["awb"] or not matches(
                    current, action, reveal(w["payload"])
                ):
                    await event(c, id, "tms_verification_mismatch", action)
                    continue
                await c.execute(
                    text("""UPDATE tms_write_ledger SET state='COMMITTED',updated=now()
                  WHERE conversation_id=:id AND idempotency_key=:key"""),
                    {"id": id, "key": w["idempotency_key"]},
                )
                if action != "opt-out":
                    await c.execute(
                        text("""UPDATE threads SET outcome=:a,resolved=COALESCE(resolved,now()),
                        updated=now(),status=CASE WHEN status='opted_out' THEN status ELSE 'resolved' END
                        WHERE id=:id"""),
                        {"a": action, "id": id},
                    )
                await event(c, id, "tms_reconciled", action)
                confirmed += 1
        return {"confirmed": confirmed, "remaining": len(pending) - confirmed}
