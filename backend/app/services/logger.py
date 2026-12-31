import time
from contextlib import contextmanager
from sqlalchemy.orm import Session
from app.models import AgentRunLog


@contextmanager
def track_agent_run(db: Session, agent_name: str, action: str, input_summary: str = "", cost_usd: float = 0.0):
    t0 = time.perf_counter()
    log = AgentRunLog(
        agent_name=agent_name,
        action=action,
        status="running",
        input_summary=input_summary[:500],
        cost_usd=cost_usd,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    result_holder = {"output_summary": "", "cost_usd": cost_usd}
    try:
        yield result_holder
        log.status = "success"
        log.output_summary = str(result_holder.get("output_summary", ""))[:1000]
        log.cost_usd = float(result_holder.get("cost_usd", cost_usd))
        log.duration_ms = int((time.perf_counter() - t0) * 1000)
        db.commit()
    except Exception as exc:
        log.status = "failed"
        log.output_summary = f"ERROR: {exc}"[:1000]
        log.duration_ms = int((time.perf_counter() - t0) * 1000)
        db.commit()
        raise
