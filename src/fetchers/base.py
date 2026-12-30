"""Token bucket asynchrone + client GET/POST avec backoff exponentiel sur 429/5xx."""
from __future__ import annotations

import asyncio
import logging
import time

import httpx

log = logging.getLogger(__name__)
USER_AGENT = "memecoin-paper-bot/0.2"


class TokenBucket:
    """`rate` jetons par `per` secondes, capacité `burst` (par défaut = rate)."""

    def __init__(self, rate: float, per: float = 60.0, burst: float | None = None,
                 clock=time.monotonic, sleep=asyncio.sleep):
        self.capacity = float(burst if burst is not None else rate)
        self.tokens = self.capacity
        self.fill_rate = rate / per
        self._clock, self._sleep = clock, sleep
        self._last = clock()
        self._lock, self._urgent_lock, self._urgent = asyncio.Lock(), asyncio.Lock(), 0

    def _refill(self) -> None:
        now = self._clock()
        self.tokens = min(self.capacity, self.tokens + (now - self._last) * self.fill_rate)
        self._last = now

    async def acquire(self, n: float = 1.0, urgent: bool = False) -> None:
        """`urgent` : passe devant les demandes ordinaires en attente (une vente avant une analyse)."""
        self._urgent += urgent
        try:
            async with self._urgent_lock if urgent else self._lock:
                while True:
                    self._refill()
                    if self.tokens >= n and (urgent or not self._urgent):
                        self.tokens -= n
                        return
                    await self._sleep(max(0.05, (n - self.tokens) / self.fill_rate))
        finally:
            self._urgent -= urgent


def _erreur(r) -> str | None:
    """Motif court d'une réponse en erreur : statut HTTP et code donné par le service."""
    if r.status_code < 400:
        return None
    try:
        d = r.json()
        code = d.get("errorCode") or d.get("error") or "" if isinstance(d, dict) else ""
    except ValueError:
        code = ""
    return f"HTTP_{r.status_code} {''.join(c for c in str(code) if c.isalnum() or c in ' _-')[:80]}".strip()


class ApiClient:
    def __init__(self, base_url: str, bucket: TokenBucket, client: httpx.AsyncClient | None = None,
                 retries: int = 4, backoff_s: float = 1.0, timeout_s: float = 15.0,
                 headers: dict | None = None, sleep=asyncio.sleep):
        self.base_url = base_url.rstrip("/")
        self.bucket = bucket
        self.retries, self.backoff_s = retries, backoff_s
        self._sleep = sleep
        self._own = client is None
        self.client = client or httpx.AsyncClient(timeout=timeout_s)
        self.headers = {"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})}

    async def request(self, method: str, path: str, *, params=None, json=None, urgent: bool = False,
                      trace: dict | None = None, essais: int | None = None):
        """Renvoie le JSON décodé, ou None après épuisement des tentatives / 4xx.
        `trace`, si fourni, reçoit ce qui s'est passé (essais, erreur, attente) : pour la mesure seulement."""
        trace = {} if trace is None else trace
        trace.update(essais=0, erreur=None, attente_s=0.0)
        url = path if path.startswith("http") else f"{self.base_url}/{path.lstrip('/')}"
        delay = self.backoff_s
        for attempt in range(essais or self.retries):
            debut = time.time()
            await self.bucket.acquire(urgent=urgent)
            trace["attente_s"] += time.time() - debut
            trace["essais"] += 1
            try:
                r = await self.client.request(method, url, params=params, json=json, headers=self.headers)
            except httpx.HTTPError as e:
                trace.update(erreur=type(e).__name__, reponse=time.time())
                log.warning("%s %s: %s (tentative %d)", method, url, type(e).__name__, attempt + 1)
                await self._sleep(delay)
                delay *= 2
                continue
            trace.update(erreur=_erreur(r), reponse=time.time())
            if r.status_code == 429 or r.status_code >= 500:
                retry_after = r.headers.get("Retry-After")
                wait = float(retry_after) if retry_after and retry_after.isdigit() else delay
                log.info("%s %s -> %d, attente %.1fs", method, url, r.status_code, wait)
                await self._sleep(wait)
                delay *= 2
                continue
            if r.status_code >= 400:
                log.info("%s %s -> %d", method, url, r.status_code)
                return None
            try:
                return r.json()
            except ValueError:
                trace["erreur"] = "JSON_ILLISIBLE"
                return None
        return None

    async def get(self, path: str, **params):
        return await self.request("GET", path, params=params or None)

    async def aclose(self) -> None:
        if self._own:
            await self.client.aclose()
