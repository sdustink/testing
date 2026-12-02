"""Sign up, log in, log out, and the dependency that protects other routes."""
import sqlite3
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from . import config
from .db import get_db, iso, utcnow
from .schemas import LoginIn, SignupIn
from .security import (DUMMY_HASH, hash_password, login_limiter, new_session_token,
                       token_hash, verify_password)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def user_json(row):
    return {"id": row["id"], "name": row["full_name"], "email": row["email"]}


def _start_session(db, response, user_id):
    token = new_session_token()
    now = utcnow()
    db.execute("INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?,?,?,?)",
               (token_hash(token), user_id, iso(now), iso(now + timedelta(days=config.SESSION_DAYS))))
    response.set_cookie(
        config.SESSION_COOKIE, token, max_age=config.SESSION_DAYS * 86400,
        httponly=True, samesite="lax", secure=config.COOKIE_SECURE, path="/")


def current_user(request: Request, db: sqlite3.Connection = Depends(get_db)):
    """Returns the logged-in user's row, or raises 401."""
    token = request.cookies.get(config.SESSION_COOKIE)
    if token:
        row = db.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = ? AND s.expires_at > ?", (token_hash(token), iso(utcnow()))).fetchone()
        if row:
            return row
    raise HTTPException(status_code=401, detail="Please log in.")


@router.post("/signup", status_code=201)
def signup(body: SignupIn, response: Response, db: sqlite3.Connection = Depends(get_db)):
    try:
        cur = db.execute("INSERT INTO users (full_name, email, password_hash, created_at) VALUES (?,?,?,?)",
                         (body.fullName, body.email, hash_password(body.password), iso(utcnow())))
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="An account with this email already exists. Try logging in.")
    _start_session(db, response, cur.lastrowid)
    user = db.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return {"user": user_json(user)}


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: sqlite3.Connection = Depends(get_db)):
    key = (body.email, request.client.host if request.client else "?")
    if login_limiter.blocked(key):
        raise HTTPException(status_code=429, detail="Too many failed attempts. Please wait a few minutes and try again.")

    user = db.execute("SELECT * FROM users WHERE email = ?", (body.email,)).fetchone()
    ok = verify_password(body.password, user["password_hash"] if user else DUMMY_HASH)
    if not (user and ok):
        login_limiter.record_failure(key)
        # Same message for "no such email" and "wrong password"
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")

    login_limiter.reset(key)
    _start_session(db, response, user["id"])
    return {"user": user_json(user)}


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: sqlite3.Connection = Depends(get_db)):
    token = request.cookies.get(config.SESSION_COOKIE)
    if token:
        db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))
    response.delete_cookie(config.SESSION_COOKIE, path="/")
    response.status_code = 204


@router.get("/me")
def me(user=Depends(current_user)):
    return {"user": user_json(user)}
