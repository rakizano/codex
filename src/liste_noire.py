"""Liste noire définitive : une adresse de jeton refusée pour un risque grave ne sera plus jamais analysée ni achetée.

Règle fixée par l'utilisateur le 30/12/2026. Sont définitifs : créateur pouvant encore créer des jetons ou geler les comptes,
extension Token-2022 permettant de saisir ou bloquer les jetons, et « rugged » RugCheck confirmé par un pool vide. Une alerte
RugCheck seule, une liquidité ou un volume trop faible et un jeton trop récent restent des refus temporaires.
Le blocage tient même si l'autorité est révoquée ensuite : aucune fonction ne retire un jeton de la liste."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import Counter

from db import connect

log = logging.getLogger("bot")
POOL_VIDE_USD = 1_000.0
TICK_S, MAX_ESSAIS, PAR_PASSAGE = 60.0, 20, 5
PERSONNE = (None, "", "11111111111111111111111111111111")
AUTORITES = ("MINT_AUTHORITY_ACTIVE", "FREEZE_AUTHORITY_ACTIVE")
EXTENSIONS_GRAVES = ("TOKEN2022_PERMANENT_DELEGATE", "TOKEN2022_TRANSFER_HOOK", "TOKEN2022_NON_TRANSFERABLE",
                     "TOKEN2022_FROZEN_BY_DEFAULT", "TOKEN2022_PAUSABLE")
RUG = "RUG_CONFIRMED"
SCHEMA = """
CREATE TABLE IF NOT EXISTS liste_noire (
  mint TEXT PRIMARY KEY, ts REAL NOT NULL, motifs TEXT NOT NULL, source TEXT NOT NULL, details TEXT NOT NULL,
  preuve TEXT, essais INTEGER NOT NULL DEFAULT 0
);
"""


def _gele(etat) -> bool | None:
    """État par défaut des comptes : True = gelés, False = libres, None = format inconnu."""
    if isinstance(etat, dict):
        etat = next((etat[k] for k in ("accountState", "state", "defaultState") if k in etat), None)
    s = str(etat).strip().lower()
    return True if s in ("frozen", "2") else False if s in ("initialized", "1") else None


def extension_flags(rapport: dict) -> list[str]:
    """Drapeaux des extensions Token-2022 dangereuses, d'après RugCheck. Extensions illisibles : inconnu, donc refus."""
    ext = rapport.get("token_extensions")
    if ext is None:
        return ["UNKNOWN_TOKEN2022_EXTENSIONS"] if str(rapport.get("tokenProgram") or "").startswith("Tokenz") else []
    if not isinstance(ext, dict):
        return ["UNKNOWN_TOKEN2022_EXTENSIONS"]

    def bloc(nom: str) -> dict | None:
        x = ext.get(nom)
        return x if isinstance(x, dict) else {"?": x} if x else None
    out = []
    d = bloc("permanentDelegate")
    if d and d.get("delegate", "?") not in PERSONNE:
        out.append("TOKEN2022_PERMANENT_DELEGATE")
    h = bloc("transferHook")
    if h and h.get("programId", "?") not in PERSONNE:
        out.append("TOKEN2022_TRANSFER_HOOK")
    elif h and h.get("authority") not in PERSONNE:
        out.append("TOKEN2022_HOOK_POSSIBLE")           # un programme peut être ajouté plus tard : refus, pas liste noire
    if ext.get("nonTransferable"):
        out.append("TOKEN2022_NON_TRANSFERABLE")
    if ext.get("defaultAccountState"):
        g = _gele(ext["defaultAccountState"])
        out += ["TOKEN2022_FROZEN_BY_DEFAULT"] if g else ["UNKNOWN_TOKEN2022_DEFAULT_STATE"] if g is None else []
    p = bloc("pausableConfig")
    if p and (p.get("authority", "?") not in PERSONNE or p.get("paused")):
        out.append("TOKEN2022_PAUSABLE")
    f = bloc("transferFeeConfig")
    if f and (f.get("transferFeeConfigAuthority", "?") not in PERSONNE or any(
            (f.get(k) or {}).get("transferFeeBasisPoints") for k in ("olderTransferFee", "newerTransferFee"))):
        out.append("TOKEN2022_TRANSFER_FEE")            # taxe présente ou modifiable : refus, pas liste noire
    return out


def motifs_graves(flags: list[str], liquidite_usd: float | None) -> list[str]:
    out = [f for f in flags if f in AUTORITES or f in EXTENSIONS_GRAVES]
    if "RUGCHECK_RUGGED" in flags and liquidite_usd is not None and liquidite_usd < POOL_VIDE_USD:
        out.append(RUG)
    return out


def lire_preuve(res) -> dict | None:
    """Résumé de la lecture on-chain du jeton ; None si le compte est illisible."""
    try:
        v = res["value"]
        info = v["data"]["parsed"]["info"]
        return {"slot": (res.get("context") or {}).get("slot"), "programme": v.get("owner"),
                "mintAuthority": info.get("mintAuthority"), "freezeAuthority": info.get("freezeAuthority"),
                "extensions": [e for e in info.get("extensions") or [] if isinstance(e, dict) and e.get("extension") in (
                    "permanentDelegate", "transferHook", "nonTransferable", "defaultAccountState", "pausableConfig", "transferFeeConfig")]}
    except (TypeError, KeyError, AttributeError):
        return None


class ListeNoire:
    def __init__(self, db_path: str, clock=time.time):
        self.db = connect(str(db_path))
        self.db.executescript(SCHEMA)
        self.clock = clock

    def __contains__(self, mint: str) -> bool:
        return self.db.execute("SELECT 1 FROM liste_noire WHERE mint=?", (mint,)).fetchone() is not None

    def motifs(self, mint: str) -> list[str]:
        r = self.db.execute("SELECT motifs FROM liste_noire WHERE mint=?", (mint,)).fetchone()
        return json.loads(r[0]) if r else []

    def add(self, mint: str, motifs: list[str], source: str, details: dict, ts: float | None = None) -> bool:
        """Le premier constat fait foi : ni la date ni le motif ne sont réécrits."""
        if not motifs:
            return False
        n = self.db.execute("INSERT OR IGNORE INTO liste_noire (mint, ts, motifs, source, details) VALUES (?,?,?,?,?)",
                            (mint, self.clock() if ts is None else ts, json.dumps(motifs), source, json.dumps(details, default=str))).rowcount
        self.db.commit()
        return n > 0

    def importer_audits(self) -> int:
        """Reprend les jetons déjà refusés pour une autorité active avant la création de la liste."""
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='audits'").fetchone():
            return 0
        n = 0
        for mint, ts, brut in self.db.execute("SELECT mint, MIN(ts), flags FROM audits WHERE flags LIKE '%_AUTHORITY_ACTIVE%' GROUP BY mint").fetchall():
            motifs = [a for a in AUTORITES if a in (brut or "")]
            n += self.add(mint, motifs, "historique", {"drapeaux": brut}, ts)
        return n

    async def prouver(self, rpc) -> int:
        """Ajoute la preuve on-chain aux nouveaux inscrits. Une panne laisse le jeton bloqué et sera réessayée."""
        n = 0
        for mint, in self.db.execute("SELECT mint FROM liste_noire WHERE preuve IS NULL AND essais<? ORDER BY essais, ts DESC LIMIT ?",
                                     (MAX_ESSAIS, PAR_PASSAGE)).fetchall():
            try:
                preuve = lire_preuve(await rpc.call("getAccountInfo", [mint, {"encoding": "jsonParsed"}]))
            except Exception:
                preuve = None
            if preuve:
                preuve["lu"] = self.clock()
            self.db.execute("UPDATE liste_noire SET essais=essais+1, preuve=? WHERE mint=?", (json.dumps(preuve) if preuve else None, mint))
            self.db.commit()
            n += preuve is not None
        return n

    def report(self) -> dict:
        lignes = self.db.execute("SELECT mint, ts, motifs, source, preuve IS NOT NULL FROM liste_noire ORDER BY ts DESC").fetchall()
        return {"n": len(lignes), "prouves": sum(x[4] for x in lignes), "motifs": dict(Counter(m for x in lignes for m in json.loads(x[2]))),
                "derniers": [{"mint": m, "ts": t, "motifs": json.loads(f), "source": s} for m, t, f, s, _ in lignes[:5]]}

    def close(self) -> None:
        self.db.close()


async def watch_liste_noire(bot) -> None:
    """Tâche indépendante : va chercher les preuves on-chain."""
    while True:
        try:
            await bot.liste_noire.prouver(bot.rpc_public)
        except Exception:
            log.exception("preuves de la liste noire en échec (les jetons restent bloqués)")
        await asyncio.sleep(TICK_S)
