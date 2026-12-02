"""Prediction, history and dashboard endpoints (all require login)."""
import json
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from .auth import current_user
from .db import get_db, iso, utcnow
from .features import FEATURES, value_text
from .model_service import model_service
from .schemas import Answers

router = APIRouter(prefix="/api", tags=["predictions"])


def _readable_answers(answers):
    return [{"feature": f, "label": FEATURES[f]["label"], "value": answers[f], "valueText": value_text(f, answers[f])}
            for f in model_service.feature_order]


def _full(row):
    """Rebuild the full response for one stored prediction."""
    answers = json.loads(row["answers_json"])
    result = json.loads(row["result_json"])
    return {"id": row["id"], "createdAt": row["created_at"], **result,
            "answers": answers, "answersReadable": _readable_answers(answers)}


def _summary(row):
    return {"id": row["id"], "createdAt": row["created_at"], "riskLevel": row["risk_level"],
            "riskScore": row["risk_score"], "confidence": row["confidence"]}


@router.post("/predictions", status_code=201)
def create_prediction(body: Answers, user=Depends(current_user), db: sqlite3.Connection = Depends(get_db)):
    answers = body.model_dump()
    result = model_service.predict(answers)
    cur = db.execute(
        "INSERT INTO predictions (user_id, created_at, answers_json, result_json, risk_level, risk_score, "
        "confidence, model_version) VALUES (?,?,?,?,?,?,?,?)",
        (user["id"], iso(utcnow()), json.dumps(answers), json.dumps(result), result["riskLevel"],
         result["riskScore"], result["confidence"], result["modelDetails"]["modelVersion"]))
    row = db.execute("SELECT * FROM predictions WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _full(row)


@router.get("/predictions")
def list_predictions(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                     user=Depends(current_user), db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute("SELECT * FROM predictions WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
                      (user["id"], limit, offset)).fetchall()
    total = db.execute("SELECT COUNT(*) FROM predictions WHERE user_id = ?", (user["id"],)).fetchone()[0]
    return {"total": total, "items": [_summary(r) for r in rows]}


@router.get("/predictions/latest")
def latest_prediction(user=Depends(current_user), db: sqlite3.Connection = Depends(get_db)):
    row = db.execute("SELECT * FROM predictions WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 1",
                     (user["id"],)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="No results yet. Take the questionnaire first.")
    return _full(row)


@router.get("/predictions/{prediction_id}")
def get_prediction(prediction_id: int, user=Depends(current_user), db: sqlite3.Connection = Depends(get_db)):
    row = db.execute("SELECT * FROM predictions WHERE id = ? AND user_id = ?", (prediction_id, user["id"])).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Result not found.")
    return _full(row)


@router.delete("/predictions/{prediction_id}", status_code=204)
def delete_prediction(prediction_id: int, response: Response, user=Depends(current_user),
                      db: sqlite3.Connection = Depends(get_db)):
    cur = db.execute("DELETE FROM predictions WHERE id = ? AND user_id = ?", (prediction_id, user["id"]))
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Result not found.")
    response.status_code = 204


@router.get("/dashboard")
def dashboard(user=Depends(current_user), db: sqlite3.Connection = Depends(get_db)):
    """Everything the dashboard needs in one call: latest result plus the trend."""
    rows = db.execute("SELECT * FROM predictions WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 12",
                      (user["id"],)).fetchall()
    total = db.execute("SELECT COUNT(*) FROM predictions WHERE user_id = ?", (user["id"],)).fetchone()[0]
    if not rows:
        return {"hasResult": False, "total": 0, "latest": None, "trend": [], "changeSincePrevious": None}
    change = round(rows[0]["risk_score"] - rows[1]["risk_score"], 1) if len(rows) > 1 else None
    return {
        "hasResult": True,
        "total": total,
        "latest": _full(rows[0]),
        "trend": [_summary(r) for r in reversed(rows)],     # oldest -> newest, ready for a line chart
        "changeSincePrevious": change,                     # percentage points; negative = improving
    }
