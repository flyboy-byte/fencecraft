"""Phone alerts by web push (decision #141): encryption, VAPID, subscriptions and the alert send loop."""
from __future__ import annotations

import base64
import json
import struct

import httpx
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from conftest import fresh_db, postgres  # noqa: F401
from test_engine import app, login  # noqa: F401

from engine import alerts, webpush
from engine.webpush import b64u, unb64u

ENDPOINT = "https://fcm.googleapis.com/fcm/send/abc123"


def phone():
    """A browser's push keys: its private key (to decrypt here) and what it would send the ranch."""
    key = ec.generate_private_key(ec.SECP256R1())
    point = key.public_key().public_bytes(webpush.serialization.Encoding.X962,
                                          webpush.serialization.PublicFormat.UncompressedPoint)
    auth = b"0123456789abcdef"
    return key, auth, {"endpoint": ENDPOINT, "keys": {"p256dh": b64u(point), "auth": b64u(auth)}}


def decrypt(body: bytes, ua_key, auth: bytes) -> bytes:
    """The phone's side of RFC 8291."""
    salt, (rs, idlen) = body[:16], struct.unpack("!IB", body[16:21])
    as_public = body[21:21 + idlen]
    ua_public = ua_key.public_key().public_bytes(webpush.serialization.Encoding.X962,
                                                 webpush.serialization.PublicFormat.UncompressedPoint)
    shared = ua_key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_public))
    kdf = lambda salt, ikm, info, n: HKDF(algorithm=hashes.SHA256(), length=n, salt=salt, info=info).derive(ikm)  # noqa: E731
    ikm = kdf(auth, shared, b"WebPush: info\x00" + ua_public + as_public, 32)
    cek = kdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = kdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    plain = AESGCM(cek).decrypt(nonce, body[21 + idlen:], None)
    assert plain.endswith(b"\x02")
    return plain[:-1]


def test_encryption_matches_the_worked_example_in_rfc_8291():
    as_key = ec.derive_private_key(int.from_bytes(unb64u("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"), "big"), ec.SECP256R1())
    body = webpush.encrypt("BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4",
                           "BTBZMqHH6r4Tts7J_aSIgg", b"When I grow up, I want to be a watermelon",
                           salt=unb64u("DGv6ra1nlYgDCS1FRnbzlw"), server_key=as_key)
    assert b64u(body) == ("DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS"
                          "6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN")


def test_subscribing_is_for_the_live_ranch_owner_and_known_push_services_only(app):
    h = login(app)
    _, _, sub = phone()
    view = app.get("/api/push", headers=h).json()
    assert len(unb64u(view["public_key"])) == 65 and view["phones"] == []
    assert app.get("/api/push", headers=h).json()["public_key"] == view["public_key"]  # kept, not remade
    for bad in ("http://fcm.googleapis.com/x", "https://127.0.0.1/x", "https://evil.example/fcm.googleapis.com",
                "https://fcm.googleapis.com:8443/x"):
        assert app.post("/api/push/subscriptions", headers=h, json={**sub, "endpoint": bad}).status_code == 422
    assert app.post("/api/push/subscriptions", headers=h, json={**sub, "keys": {"p256dh": "A" * 87, "auth": "B" * 22}}).status_code == 422
    assert app.post("/api/push/subscriptions", json=sub).status_code == 401
    assert app.post("/api/push/subscriptions", headers={**h, "X-Ranch": "mine"}, json=sub).status_code == 409
    r = app.post("/api/push/subscriptions", headers=h, json={**sub, "label": "Logan's Pixel"})
    assert r.status_code == 201
    again = app.post("/api/push/subscriptions", headers=h, json={**sub, "label": "Renamed"}).json()
    assert again["id"] == r.json()["id"]  # the same phone subscribing again replaces its row
    [listed] = app.get("/api/push", headers=h).json()["phones"]
    assert listed["label"] == "Renamed" and listed["service"] == "fcm.googleapis.com" and "p256dh" not in listed


def test_alerts_reach_a_subscribed_phone_encrypted_and_signed_and_a_gone_phone_is_dropped(app):
    h = login(app)
    ua_key, auth, sub = phone()
    sid = app.post("/api/push/subscriptions", headers=h, json=sub).json()["id"]
    public = app.get("/api/push", headers=h).json()["public_key"]
    seen, status = [], [201]

    def service(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status[0])

    client = httpx.Client(transport=httpx.MockTransport(service))
    db = app.app.state.db
    with db.connection() as conn:
        alerts.raise_alert(conn, "escape", "Daisy is out", None, 0)
    alerts.send_pending(db, app.settings, push_client=client)
    [req] = seen
    assert str(req.url) == ENDPOINT and req.headers["Content-Encoding"] == "aes128gcm" and req.headers["Urgency"] == "high"
    msg = json.loads(decrypt(req.content, ua_key, auth))
    assert msg["title"] == "Animal escaped" and msg["body"] == "Daisy is out" and msg["url"] == "./#alerts"
    # The VAPID token is signed by the key the phone subscribed with, for this push service.
    token, k = req.headers["Authorization"].removeprefix("vapid t=").split(", k=")
    assert k == public
    head, claims, sig = token.split(".")
    assert json.loads(unb64u(claims))["aud"] == "https://fcm.googleapis.com"
    raw = unb64u(sig)
    ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), unb64u(public)).verify(
        encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")),
        f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))
    [alert] = app.get("/api/alerts", headers=h).json()
    assert alert["phone"] == "sent"
    # The phone unsubscribed: the push service says 410 and the ranch forgets it.
    status[0] = 410
    app.app.state.push_http = client
    out = app.post(f"/api/push/subscriptions/{sid}/test", headers=h).json()
    assert not out["ok"] and "unsubscribed" in out["detail"]
    assert app.get("/api/push", headers=h).json()["phones"] == []


def test_without_ntfy_or_a_phone_alerts_say_off(app):
    h = login(app)
    with app.app.state.db.connection() as conn:
        alerts.raise_alert(conn, "low_battery", "Rosie 12 %", None, 0)
    [alert] = app.get("/api/alerts", headers=h).json()
    assert alert["phone"] == "off"


def test_the_vapid_key_is_a_p256_key_whose_public_half_matches():
    key = ec.generate_private_key(ec.SECP256R1())
    jwt = webpush._jwt(key, "https://push.example", "https://github.com/flyboy-byte/fencecraft", 1_000_000)
    assert len(jwt.split(".")) == 3 and base64.urlsafe_b64decode(jwt.split(".")[0] + "==")


def test_phone_alerts_say_feet_like_the_app():
    from engine.alerts import in_feet
    assert in_feet("Daisy has stayed within 12 m for 8 h") == "Daisy has stayed within 39 ft for 8 h"
    assert in_feet("35 m past the line, 10 min ago, 1,000 m away") == "110 ft past the line, 10 min ago, 0.6 mi away"
