"""Local private-ranch accounts. The existing OP_PASSWORD owner is never a member row."""
import hashlib
import hmac
import re
import secrets
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr

ITERATIONS = 600_000


class NewMember(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,39}$")
    role: Literal["viewer", "hand"]
    password: SecretStr


def create(db, body, owner_password):
    username = body.username.lower()
    password = body.password.get_secret_value()
    if username == "owner":
        raise HTTPException(400, "Choose a different username")
    if not 15 <= len(password) <= 200 or not password.strip():
        raise HTTPException(400, "Use a password of 15 to 200 characters")
    if hmac.compare_digest(password.encode(), owner_password.encode()):
        raise HTTPException(400, "Choose a separate password")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    with db.connection() as conn:
        row = conn.execute(
            "INSERT INTO public.ranch_member (username, role, salt, password_hash, iterations) "
            "VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id, username, role",
            (username, body.role, salt, digest, ITERATIONS)).fetchone()
    if not row:
        raise HTTPException(409, "Username already taken")
    return row


def login(db, username, password, expires):
    with db.connection() as conn:
        row = conn.execute("SELECT * FROM public.ranch_member WHERE username=%s", (username.lower(),)).fetchone()
    # Do the expensive work outside the pool, including on unknown names.
    salt, rounds = (row["salt"], row["iterations"]) if row else (bytes(16), ITERATIONS)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, rounds)
    if not row or not hmac.compare_digest(row["password_hash"], digest):
        return None
    token = "m_" + secrets.token_hex(32)
    with db.connection() as conn:
        conn.execute("DELETE FROM public.member_session WHERE expires_at<=now()")
        # Removing and recreating a username during password verification changes its id.
        if not conn.execute("SELECT 1 FROM public.ranch_member WHERE id=%s FOR KEY SHARE", (row["id"],)).fetchone():
            return None
        conn.execute("INSERT INTO public.member_session VALUES (%s,%s,to_timestamp(%s))",
                     (token_hash(token), row["id"], expires))
    return token


def token_hash(token):
    return hashlib.sha256(token.encode()).digest() if re.fullmatch(r"m_[a-f0-9]{64}", token) else None


def lookup(db, digest):
    with db.connection() as conn:
        return conn.execute(
            "SELECT username, role FROM public.member_session s JOIN public.ranch_member m ON m.id=s.member_id "
            "WHERE s.digest=%s AND s.expires_at>now()", (digest,)).fetchone()
