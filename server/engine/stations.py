"""Static radio assignments. Credentials select the station on every transport."""
import hmac
import json
import re


class Stations:
    def __init__(self, primary, extra):
        self.tokens = {"base1": primary}
        self.routes = {}
        try:
            entries = json.loads(extra)
            if not isinstance(entries, list):
                raise ValueError
            for entry in entries:
                name, token, ids = entry["id"], entry["token"], entry["collars"]
                if (not re.fullmatch(r"[a-zA-Z0-9_-]{1,32}", name) or name in self.tokens
                        or not isinstance(token, str) or len(token) < 16 or not token.isascii()
                        or not token.isprintable() or " " in token or token in self.tokens.values()
                        or not isinstance(ids, list) or not ids):
                    raise ValueError
                self.tokens[name] = token
                for cid in ids:
                    if type(cid) is not int or not 0 < cid < 0xffffffff or cid in self.routes:
                        raise ValueError
                    self.routes[cid] = name
        except (KeyError, TypeError, ValueError):
            raise SystemExit("Invalid OP_EXTRA_BASES. Check station IDs, unique tokens and collar assignments.") from None

    def authenticate(self, bearer):
        return next((name for name, token in self.tokens.items()
                     if hmac.compare_digest(bearer.encode(), token.encode())), None)

    def allows(self, name, msg):
        if not self.routes or msg.get("kind") == "base_status":
            return True
        cid = msg.get("collar")
        return type(cid) is int and self.routes.get(cid, "base1") == name

    def downlinks(self, name, desired):
        if not self.routes:
            return desired
        items = [item for item in desired["items"] if self.allows(name, item)]
        return {"items": items, "blobs": {i["blob"]: desired["blobs"][i["blob"]] for i in items}}


def _count(value):
    return value if type(value) is int and value >= 0 else 0


def health(names, rows, timeout):
    by_id = {r["id"]: r for r in rows}
    stations = []
    for name in names:
        row = by_id.get(name, {})
        age, stats = row.get("ago"), row.get("stats", {})
        stations.append(dict(id=name, online=age is not None and age <= timeout, seen_s_ago=age,
                             radio_connected=stats.get("radio_connected") is True,
                             downlink_ok=stats.get("downlink_ok") if type(stats.get("downlink_ok")) is bool else None,
                             downlink_http=_count(stats.get("downlink_http")),
                             backlog=_count(stats.get("backlog")), dropped=_count(stats.get("dropped"))))
    ages = [s["seen_s_ago"] for s in stations]
    return stations, dict(online=all(s["online"] for s in stations),
                          radio_connected=all(s["radio_connected"] for s in stations),
                          seen_s_ago=None if None in ages else max(ages),
                          backlog=sum(s["backlog"] for s in stations), dropped=sum(s["dropped"] for s in stations))
