"""Phone alerts by web push (decision #141, OpenPasture parity): the ranch app itself shows alerts on a phone, with no
account and no extra app. The engine makes its own VAPID key the first time it is asked, the phone subscribes from the
More tab, and each alert batch (alerts.bundle) is encrypted for that phone (RFC 8291, aes128gcm) and handed to the
phone's push service (Google, Mozilla, Apple or Microsoft), which can't read it. ntfy keeps working beside it.

Only the owner of the live ranch subscribes: a sandbox's alerts come from a fast simulated clock. A message holds names
and numbers, never positions (as with ntfy). A subscription the push service says is gone (404, 410) is removed.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import struct
import time
from urllib.parse import urlsplit

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .db import get_meta, set_meta

log = logging.getLogger("engine.webpush")

KEY = "webpush_vapid"
MAX_SUBSCRIPTIONS = 20
RECORD_SIZE = 4096
TTL_S = 24 * 3600
# The push services browsers use. The engine posts only to these, so a subscription can't point it anywhere else.
PUSH_HOSTS = ("fcm.googleapis.com", "android.googleapis.com", "updates.push.services.mozilla.com",
              "push.services.mozilla.com", "push.apple.com", "notify.windows.com")


class Keys(BaseModel):
    model_config = ConfigDict(extra="ignore")
    p256dh: str = Field(min_length=80, max_length=100)
    auth: str = Field(min_length=16, max_length=32)


class SubscriptionIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    endpoint: str = Field(max_length=1000)
    keys: Keys
    label: str = Field(default="", max_length=60)


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64u(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _point(key: ec.EllipticCurvePublicKey) -> bytes:
    return key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def vapid(conn) -> tuple[ec.EllipticCurvePrivateKey, str]:
    """The ranch's VAPID key and its public half (base64url), made and kept on first use."""
    kept = get_meta(conn, KEY)
    if kept:
        key = serialization.load_pem_private_key(kept["private"].encode(), password=None)
        return key, kept["public"]
    key = ec.generate_private_key(ec.SECP256R1())
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption()).decode()
    public = b64u(_point(key.public_key()))
    set_meta(conn, KEY, {"private": pem, "public": public})
    return key, public


def _hkdf(salt: bytes, ikm: bytes, info: bytes, length: int) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=length, salt=salt, info=info).derive(ikm)


def encrypt(p256dh: str, auth: str, plaintext: bytes, *, salt: bytes | None = None,
            server_key: ec.EllipticCurvePrivateKey | None = None) -> bytes:
    """RFC 8291 message encryption, one aes128gcm record (RFC 8188)."""
    ua_public = unb64u(p256dh)
    auth_secret = unb64u(auth)
    salt = salt or os.urandom(16)
    as_key = server_key or ec.generate_private_key(ec.SECP256R1())
    as_public = _point(as_key.public_key())
    ua_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public)
    shared = as_key.exchange(ec.ECDH(), ua_key)
    ikm = _hkdf(auth_secret, shared, b"WebPush: info\x00" + ua_public + as_public, 32)
    cek = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    if len(plaintext) + 17 > RECORD_SIZE:
        raise ValueError("push message too long")
    body = AESGCM(cek).encrypt(nonce, plaintext + b"\x02", None)
    return salt + struct.pack("!IB", RECORD_SIZE, len(as_public)) + as_public + body


def _jwt(key: ec.EllipticCurvePrivateKey, audience: str, contact: str, now: float) -> str:
    head = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    claims = b64u(json.dumps({"aud": audience, "exp": int(now) + 12 * 3600, "sub": contact},
                             separators=(",", ":")).encode())
    der = key.sign(f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    return f"{head}.{claims}.{b64u(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"


def allowed(endpoint: str) -> bool:
    u = urlsplit(endpoint)
    host = (u.hostname or "").lower()
    return u.scheme == "https" and not u.port and any(host == h or host.endswith("." + h) for h in PUSH_HOSTS)


def send(http: httpx.Client, key: ec.EllipticCurvePrivateKey, public: str, contact: str, sub: dict,
         message: dict, urgency: str = "normal") -> str:
    """"ok", "gone" (unsubscribed: remove it) or "error: …" for one phone."""
    if not allowed(sub["endpoint"]):
        return "gone"
    u = urlsplit(sub["endpoint"])
    body = encrypt(sub["p256dh"], sub["auth"], json.dumps(message, separators=(",", ":")).encode())
    headers = {"TTL": str(TTL_S), "Urgency": urgency, "Content-Encoding": "aes128gcm",
               "Content-Type": "application/octet-stream",
               "Authorization": f"vapid t={_jwt(key, f'{u.scheme}://{u.netloc}', contact, time.time())}, k={public}"}
    try:
        r = http.post(sub["endpoint"], content=body, headers=headers)
    except httpx.HTTPError as e:
        return f"error: {type(e).__name__}"
    if r.status_code in (404, 410):
        return "gone"
    if r.status_code >= 300:
        return f"error: {r.status_code} {r.text[:120]}"
    return "ok"


# ---- subscriptions ----

def subscriptions(conn) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT id, endpoint, p256dh, auth, label, created_at, last_ok_at, last_error FROM push_subscription ORDER BY id")]


def listed(conn) -> list[dict]:
    """For the app: no keys, and only the push service's host of each endpoint."""
    return [{"id": s["id"], "label": s["label"], "service": urlsplit(s["endpoint"]).hostname,
             "created": int(s["created_at"].timestamp()),
             "last_ok": int(s["last_ok_at"].timestamp()) if s["last_ok_at"] else None, "last_error": s["last_error"]}
            for s in subscriptions(conn)]


def subscribe(conn, body: SubscriptionIn) -> dict:
    if not allowed(body.endpoint):
        raise HTTPException(422, "that isn't a browser push service this ranch sends to")
    for k, n in (("p256dh", 65), ("auth", 16)):
        try:
            raw = unb64u(getattr(body.keys, k))
        except ValueError:
            raw = b""
        if len(raw) != n:
            raise HTTPException(422, f"the browser's {k} key is not valid")
    try:
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), unb64u(body.keys.p256dh))
    except ValueError:
        raise HTTPException(422, "the browser's p256dh key is not a P-256 point") from None
    if conn.execute("SELECT count(*) AS n FROM push_subscription WHERE endpoint<>%s", (body.endpoint,)).fetchone()["n"] \
            >= MAX_SUBSCRIPTIONS:
        raise HTTPException(409, f"at most {MAX_SUBSCRIPTIONS} phones: remove one first")
    row = conn.execute(
        "INSERT INTO push_subscription (endpoint, p256dh, auth, label) VALUES (%s,%s,%s,%s) "
        "ON CONFLICT (endpoint) DO UPDATE SET p256dh=EXCLUDED.p256dh, auth=EXCLUDED.auth, label=EXCLUDED.label, "
        "last_error=NULL RETURNING id", (body.endpoint, body.keys.p256dh, body.keys.auth,
                                          body.label.strip() or "A phone")).fetchone()
    return {"id": row["id"]}


def unsubscribe(conn, sid: int):
    if conn.execute("DELETE FROM push_subscription WHERE id=%s RETURNING id", (sid,)).fetchone() is None:
        raise HTTPException(404, "no such phone")


def deliver(db, settings, message: dict, urgency: str = "normal", only: int | None = None,
            http: httpx.Client | None = None) -> dict:
    """Send one message to every subscribed phone (or one). {"sent", "gone", "errors": [..]}."""
    with db.connection() as conn:
        subs = [s for s in subscriptions(conn) if only is None or s["id"] == only]
        if not subs:
            return {"sent": 0, "gone": 0, "errors": []}
        key, public = vapid(conn)
    client = http or httpx.Client(timeout=10)
    out = {"sent": 0, "gone": 0, "errors": []}
    try:
        for s in subs:
            result = send(client, key, public, settings.push_contact, s, message, urgency)
            with db.connection() as conn:
                if result == "ok":
                    out["sent"] += 1
                    conn.execute("UPDATE push_subscription SET last_ok_at=now(), last_error=NULL WHERE id=%s", (s["id"],))
                elif result == "gone":
                    out["gone"] += 1
                    conn.execute("DELETE FROM push_subscription WHERE id=%s", (s["id"],))
                else:
                    out["errors"].append(result)
                    log.warning("web push to %s: %s", urlsplit(s["endpoint"]).hostname, result)
                    conn.execute("UPDATE push_subscription SET last_error=%s WHERE id=%s", (result[:200], s["id"]))
    finally:
        if not http:
            client.close()
    return out
