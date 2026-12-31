import json
import logging
import os
from secrets import compare_digest
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse

from backend.app.investigation import Request, graph
from backend.app.metrics import CATALOG
from backend.app.repository import InvestigationError, database, dates

app = FastAPI(title="Risk Pilot", version="1.0.0")
logger = logging.getLogger(__name__)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


def authorize(authorization: str = Header(default="")) -> None:
    token = os.getenv("RISK_PILOT_API_TOKEN")
    if token and not compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        raise HTTPException(401, "A valid Risk Pilot API token is required.")


@app.get("/api/catalog", dependencies=[Depends(authorize)])
def catalog() -> dict:
    try:
        with database() as connection:
            closes = dates(connection)
            books = connection.execute("""
                SELECT DISTINCT b.book_id, b.book_name FROM dim_book b
                JOIN fact_positions p USING (book_version_id) WHERE p.business_date = %s ORDER BY b.book_name
            """, (closes[0] if closes else None,)).fetchall()
    except (psycopg.Error, InvestigationError) as error:
        logger.warning("Risk Pilot catalog unavailable (%s)", type(error).__name__)
        raise HTTPException(503, "The investigation dataset is unavailable.") from error
    return {"metrics": CATALOG, "dates": closes, "books": books}


@app.post("/api/investigations", dependencies=[Depends(authorize)])
def investigate(request: Request) -> dict:
    try:
        report = graph.invoke({"request": request})["report"]
    except InvestigationError as error:
        raise HTTPException(422, str(error)) from error
    except psycopg.Error as error:
        logger.warning("Risk Pilot investigation database error (%s)", type(error).__name__)
        raise HTTPException(503, "The investigation dataset is unavailable.") from error
    logger.info("Investigation %s metric=%s reconciliation=%s", report["investigation_id"], report["metric"],
                report["reconciliation"]["status"])
    return report


@app.post("/api/investigations/stream", dependencies=[Depends(authorize)])
def stream_investigation(request: Request) -> StreamingResponse:
    def events():
        def line(event: str, data: dict) -> str:
            return json.dumps({"type": event, **data}) + "\n"

        yield line("activity", {"tool": "resolve_intent", "label": "Reading the question",
                                "detail": "Matching the request to the approved metric catalog."})
        try:
            for mode, update in graph.stream({"request": request}, stream_mode=["custom", "updates"]):
                if mode == "custom":
                    yield line("activity", update)
                elif "investigate" in update:
                    yield line("report", {"report": update["investigate"]["report"]})
        except InvestigationError as error:
            yield line("error", {"message": str(error)})
        except psycopg.Error as error:
            logger.warning("Risk Pilot streaming database error (%s)", type(error).__name__)
            yield line("error", {"message": "The investigation dataset is unavailable."})

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"})


@app.get("/api/investigations/{investigation_id}", dependencies=[Depends(authorize)])
def recorded_investigation(investigation_id: UUID) -> dict:
    try:
        with database() as connection:
            row = connection.execute("SELECT report FROM investigation_audit WHERE investigation_id = %s",
                                     (investigation_id,)).fetchone()
    except (InvestigationError, psycopg.Error) as error:
        raise HTTPException(503, "The investigation archive is unavailable.") from error
    if not row:
        raise HTTPException(404, "Investigation not found.")
    return row["report"]
