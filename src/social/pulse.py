"""Pouls social d'un jeton : annonces payées, taille et croissance de la communauté, comptes recyclés.

Sources gratuites et sans clé :
  - DexScreener `/orders` : profil payé, publicité, reprise par la communauté (CTO), boosts, tous DATÉS.
    On sait donc ce qui était annoncé au moment de l'audit, sans tricher avec ce qui est arrivé après ;
  - page publique t.me/<groupe> : nombre de membres et de personnes en ligne, remesuré ensuite pour
    obtenir la croissance (un gros groupe immobile et sans personne en ligne est souvent acheté) ;
  - Bluesky (recherche publique) : messages citant l'ADRESSE du jeton, jamais son nom, trop ambigu ;
  - Pump.fun : le jeton est-il diffusé en direct au moment de l'audit ?
  - notre propre base : le même compte X ou Telegram déjà utilisé par un autre jeton.
Ces mesures sont enregistrées pour chaque jeton sain. Elles n'autorisent jamais un achat à elles seules :
elles entrent dans ce que l'apprentissage peut tester (strategy/learner.py).
"""
from __future__ import annotations

import json
import re
import sqlite3
import time
from datetime import datetime
from urllib.parse import urlsplit

import httpx

from db import connect
from fetchers.base import USER_AGENT, TokenBucket

REMEASURE_S = 15 * 60
FOLLOW_S = 6 * 3600
SCHEMA = """
CREATE TABLE IF NOT EXISTS social_links (key TEXT NOT NULL, mint TEXT NOT NULL, ts REAL NOT NULL,
  PRIMARY KEY (key, mint));
CREATE TABLE IF NOT EXISTS social_points (ts REAL NOT NULL, mint TEXT NOT NULL, members INTEGER NOT NULL, online INTEGER);
CREATE INDEX IF NOT EXISTS social_points_mint ON social_points(mint, ts);
"""
KEYS = ("soc_links", "soc_x_kind", "soc_reused", "soc_profile_min", "soc_ad", "soc_cto", "soc_boosts",
        "soc_members", "soc_online", "soc_posts", "soc_authors", "soc_live")
BLUESKY = "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts"
LIVES = "https://frontend-api-v3.pump.fun/coins/currently-live"
LIVES_MAX = 30       # constaté : jamais plus de 30 lives, même en en demandant 100
LIVES_TTL_S = 120
_HANDLE = re.compile(r"[A-Za-z0-9_]{1,32}")
_EXTRA = re.compile(r'<div class="tgme_page_extra">([^<]{1,80})</div>')
_RESERVED = {"i", "search", "home", "hashtag", "intent", "share", "explore", "joinchat", "s", "addlist"}


def parse_links(socials) -> dict:
    """Liens déclarés (NON FIABLES) -> identifiants stricts. Rien d'autre que ces caractères n'est gardé."""
    out: dict = {"x_kind": None, "keys": [], "telegram": None}
    for s in socials if isinstance(socials, list) else []:
        if not isinstance(s, dict):
            continue
        kind = str(s.get("type", "")).lower()
        try:
            url = urlsplit(str(s.get("url", "")))
        except ValueError:
            continue
        host, parts = (url.hostname or "").removeprefix("www."), [p for p in url.path.split("/") if p]
        if not parts:
            continue
        name = parts[0] if _HANDLE.fullmatch(parts[0]) and parts[0].lower() not in _RESERVED else None
        if kind == "twitter" and host in ("x.com", "twitter.com") and out["x_kind"] is None:
            if parts[:2] == ["i", "communities"] and len(parts) > 2 and parts[2].isdigit():
                out["x_kind"] = "community"
                out["keys"].append(f"xc:{parts[2]}")
            elif "status" in parts[1:2] and len(parts) > 2 and parts[2].isdigit():
                out["x_kind"] = "post"
                out["keys"].append(f"xp:{parts[2]}")
            elif name and len(parts) == 1:
                out["x_kind"] = "account"
                out["keys"].append(f"x:{name.lower()}")
        elif kind == "telegram" and host == "t.me" and name and out["telegram"] is None:
            out["telegram"] = name
            out["keys"].append(f"tg:{name.lower()}")
    return out


def parse_members(html: str) -> tuple[int, int | None] | None:
    """« 1 234 members, 56 online » ou « 12 345 subscribers » -> (membres, en ligne)."""
    m = _EXTRA.search(html)
    if not m:
        return None
    text = re.sub(r"(?<=\d)[\s\u00a0\u202f,](?=\d)", "", m.group(1))
    size = re.search(r"(\d+)\s+(?:members?|subscribers?)", text)
    online = re.search(r"(\d+)\s+online", text)
    return (int(size.group(1)), int(online.group(1)) if online else None) if size else None


def parse_orders(data, now: float) -> dict:
    """Annonces payées AVANT `now`. Réponse illisible -> tout inconnu (None), jamais zéro."""
    if not isinstance(data, dict) or not isinstance(data.get("orders"), list):
        return {"soc_profile_min": None, "soc_ad": None, "soc_cto": None, "soc_boosts": None}

    def rows(key):
        for o in data.get(key) or []:
            ts = o.get("paymentTimestamp") if isinstance(o, dict) else None
            if isinstance(ts, (int, float)) and ts / 1000 <= now and o.get("status") not in ("rejected", "cancelled"):
                yield o, ts / 1000
    orders = [(str(o.get("type")), ts) for o, ts in rows("orders")]
    profile = [ts for t, ts in orders if t == "tokenProfile"]
    return {"soc_profile_min": round((now - max(profile)) / 60, 1) if profile else None,
            "soc_ad": int(any(t.endswith("Ad") for t, _ in orders)),
            "soc_cto": int(any(t == "communityTakeover" for t, _ in orders)),
            "soc_boosts": sum(int(o.get("amount") or 0) for o, _ in rows("boosts"))}


def parse_posts(data, now: float) -> dict:
    """Messages publiés AVANT `now` et comptes distincts. Compteurs seulement, jamais le texte."""
    if not isinstance(data, dict) or not isinstance(data.get("posts"), list):
        return {"soc_posts": None, "soc_authors": None}
    n, authors = 0, set()
    for p in data["posts"]:
        try:
            ts = datetime.fromisoformat(p["indexedAt"].replace("Z", "+00:00")).timestamp()
            did = p["author"]["did"]
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
        if ts <= now:
            n += 1
            authors.add(str(did))
    return {"soc_posts": n, "soc_authors": len(authors)}


def parse_lives(data) -> tuple[set[str], bool] | None:
    """(jetons en direct, liste complète ?). Illisible -> None."""
    if not isinstance(data, list):
        return None
    mints = {d["mint"] for d in data if isinstance(d, dict) and isinstance(d.get("mint"), str)}
    return mints, len(data) < LIVES_MAX


class SocialPulse:
    def __init__(self, dex, client: httpx.AsyncClient, db_path: str = ":memory:", clock=time.time,
                 bucket: TokenBucket | None = None):
        self.dex, self.client, self.clock = dex, client, clock
        self.bucket = bucket or TokenBucket(15, 60, burst=3)
        self.web = TokenBucket(30, 60, burst=5)     # Bluesky et Pump.fun, loin de leurs limites
        self._lives: tuple[float, tuple[set[str], bool] | None] = (-1e18, None)
        self.db = connect(str(db_path))
        self.db.executescript(SCHEMA)

    async def telegram(self, handle: str) -> tuple[int, int | None] | None:
        await self.bucket.acquire()
        try:
            r = await self.client.get(f"https://t.me/{handle}", headers={"User-Agent": USER_AGENT})
        except httpx.HTTPError:
            return None
        return parse_members(r.text[:200_000]) if r.status_code == 200 else None

    async def _json(self, url: str, params: dict):
        """Une seule tentative : une source sociale en panne ne doit jamais retarder le bot."""
        await self.web.acquire()
        try:
            r = await self.client.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=8)
            return r.json() if r.status_code == 200 else None
        except (httpx.HTTPError, ValueError):
            return None

    async def live(self, mint: str) -> int | None:
        """1 en direct, 0 non, None inconnu (panne, ou liste tronquée ne contenant pas le jeton)."""
        now = self.clock()
        if now - self._lives[0] >= LIVES_TTL_S:
            self._lives = (now, parse_lives(await self._json(LIVES, {
                "offset": 0, "limit": 100, "sort": "currently_live", "order": "DESC", "includeNsfw": "true"})))
        seen = self._lives[1]
        if seen is None:
            return None
        return 1 if mint in seen[0] else (0 if seen[1] else None)

    async def measure(self, mint: str, links: dict | None) -> dict:
        now, links = self.clock(), links or {}
        keys = links.get("keys") or []
        reused = 0
        for key in keys:
            reused = max(reused, self.db.execute("SELECT COUNT(*) FROM social_links WHERE key=? AND mint!=?",
                                                 (key, mint)).fetchone()[0])
            self.db.execute("INSERT OR IGNORE INTO social_links VALUES (?,?,?)", (key, mint, now))
        self.db.commit()
        out = {"soc_links": len(keys), "soc_x_kind": links.get("x_kind"), "soc_reused": reused,
               "soc_members": None, "soc_online": None, **parse_orders(await self.dex.orders(mint), now),
               **parse_posts(await self._json(BLUESKY, {"q": mint, "limit": 100}), now), "soc_live": await self.live(mint)}
        if links.get("telegram"):
            seen = await self.telegram(links["telegram"])
            if seen:
                self._point(mint, seen)
                out["soc_members"], out["soc_online"] = seen
        return out

    def _point(self, mint: str, seen: tuple[int, int | None]) -> None:
        self.db.execute("INSERT INTO social_points VALUES (?,?,?,?)", (self.clock(), mint, *seen))
        self.db.commit()

    async def follow(self) -> int:
        """Remesure les groupes Telegram des jetons récents : la croissance compte plus que la taille."""
        now, n = self.clock(), 0
        due = self.db.execute(
            "SELECT p.mint, l.key FROM social_points p JOIN social_links l ON l.mint=p.mint AND l.key LIKE 'tg:%' "
            "GROUP BY p.mint HAVING MIN(p.ts)>? AND MAX(p.ts)<=? ORDER BY MAX(p.ts) LIMIT 5",
            (now - FOLLOW_S, now - REMEASURE_S)).fetchall()
        for mint, key in due:
            seen = await self.telegram(key[3:])
            if seen:
                self._point(mint, seen)
                n += 1
        return n

    async def backfill(self, limit: int = 3) -> int:
        """Complète les observations antérieures à ce module. Les annonces sont datées : on ne retient que
        celles déjà payées au moment de l'observation, donc aucune information du futur."""
        rows = self.db.execute("SELECT rowid, ts, mint, features FROM observations WHERE features NOT LIKE '%\"soc_ad\"%' "
                               "ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
        for rowid, ts, mint, raw in rows:
            data = await self.dex.orders(mint)
            if data is None:
                return 0            # panne : on réessaiera, plutôt que d'enregistrer un faux « inconnu »
            feats = {**json.loads(raw or "{}"), **parse_orders(data, ts)}
            self.db.execute("UPDATE observations SET features=? WHERE rowid=?", (json.dumps(feats), rowid))
            self.db.commit()
        return len(rows)

    def growth(self, mint: str) -> dict | None:
        rows = self.db.execute("SELECT ts, members, online FROM social_points WHERE mint=? ORDER BY ts",
                               (mint,)).fetchall()
        if not rows:
            return None
        (t0, first, _), (t1, last, online) = rows[0], rows[-1]
        hours = (t1 - t0) / 3600
        return {"members": last, "online": online, "gained": last - first if hours else None,
                "hours": round(hours, 1)}

    def latest(self, mint: str) -> dict:
        """Dernières mesures enregistrées avec l'observation (pour l'interface)."""
        try:
            row = self.db.execute("SELECT features FROM observations WHERE mint=? ORDER BY ts DESC LIMIT 1",
                                  (mint,)).fetchone()
        except sqlite3.OperationalError:
            row = None
        f = json.loads(row[0]) if row else {}
        return {**{k: f.get(k) for k in KEYS}, "telegram": self.growth(mint)}

    def close(self) -> None:
        self.db.close()
