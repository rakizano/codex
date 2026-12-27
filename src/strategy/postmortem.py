"""Post-mortem des opportunités manquées, sans biais de rétrospective.

Chaque fiche sépare `t0` (ce qui était connu au moment du rejet, figé en base) de `outcome` (ce que
les prix ont fait ensuite). Les taux par motif portent sur TOUS les jetons rejetés pour ce motif, et
pas seulement sur ceux qui ont monté : c'est ce dénominateur qui évite de croire qu'un x10 était
« évident ». Rien ici ne modifie un filtre.

Limites : prix relevés à la minute pendant 24 h au plus ; un prix affiché n'est pas une exécution.
Les jetons rejetés pour raison de SÉCURITÉ ne sont pas suivis en prix, volontairement : un x10 sur
un jeton dangereux ne justifie pas d'assouplir un filtre anti-rug.
"""
from __future__ import annotations

import json
import time

from .backtest import RUG_LIQUIDITY_USD
from .entry import is_selection_only_rejection

MIN_SAMPLE = 30          # en dessous : aucune conclusion sur un motif
SECURITY_LESSON = ("Rejet de sécurité : ne pas assouplir le filtre, même si le jeton a monté. "
                   "Un gain ponctuel ne change pas le risque de rug.")


def outcome(t0: float, p0: float, snaps: list, target_x: float, stop_pct: float) -> dict | None:
    """Trajectoire après T0. Les relevés sans liquidité réelle sont ignorés (prix non exécutable)."""
    pts = [(ts, p / p0) for ts, p, liq in snaps if p and liq is not None and liq >= RUG_LIQUIDITY_USD]
    if not pts:
        return None
    peak_ts, peak = max(pts, key=lambda x: x[1])
    hit = next((i for i, (_, m) in enumerate(pts) if m >= target_x), None)
    low = min(m for _, m in (pts if hit is None else pts[:hit + 1]))
    if hit is None:
        verdict = "REJET_SANS_REGRET"
    elif (low - 1) * 100 <= -stop_pct:
        verdict = "MONTEE_APRES_STOP"      # le stop aurait vendu avant la hausse
    else:
        verdict = "MANQUE"
    last_liq = snaps[-1][2]
    return {"verdict": verdict, "peak_x": round(peak, 2), "min_to_peak": round((peak_ts - t0) / 60),
            "low_before_target_pct": round((low - 1) * 100, 1), "last_x": round(pts[-1][1], 2),
            "liquidity_gone": last_liq is not None and last_liq < RUG_LIQUIDITY_USD,
            "samples": len(pts), "observed_h": round((pts[-1][0] - t0) / 3600, 1)}


class PostMortem:
    def __init__(self, shadow_db, data_db, audit_db, window_h: float = 24.0, target_x: float = 2.0,
                 stop_pct: float = 38.0, clock=time.time):
        self.shadow_db, self.data_db, self.audit_db = shadow_db, data_db, audit_db
        self.window_h, self.target_x, self.stop_pct, self.clock = window_h, target_x, stop_pct, clock

    def _outcome(self, mint: str, t0: float, p0: float) -> dict | None:
        snaps = self.data_db.execute(
            "SELECT ts, price_usd, liquidity_usd FROM snapshots WHERE mint=? AND ts>? AND ts<=? ORDER BY ts",
            (mint, t0, t0 + self.window_h * 3600)).fetchall()
        return outcome(t0, p0, snaps, self.target_x, self.stop_pct) if snaps else None

    def cases(self, since: float = 0.0, mint: str | None = None, finished_only: bool = True) -> list[dict]:
        """Jetons sains écartés par la sélection. Par défaut, seulement ceux dont la fenêtre est finie."""
        until = self.clock() - (self.window_h * 3600 if finished_only else 0)
        q, args = "SELECT id, mint, ts, source, reasons, price_usd, features FROM shadow WHERE ts>=? AND ts<=?", [since, until]
        if mint is not None:
            q, args = q + " AND mint=?", args + [mint]
        return [{"id": rid, "mint": m,
                 "t0": {"ts": ts, "source": source, "reasons": json.loads(reasons), "price_usd": p0,
                        **json.loads(feats or "{}")},
                 "outcome": self._outcome(m, ts, p0)}
                for rid, m, ts, source, reasons, p0, feats in self.shadow_db.execute(q + " ORDER BY ts", args)]

    def by_reason(self, cases: list[dict]) -> dict:
        out: dict[str, dict] = {}
        for c in cases:
            if c["outcome"] is None:
                continue
            for r in {f.split("(")[0].split("<")[0] for f in c["t0"]["reasons"]}:
                d = out.setdefault(r, {"n": 0, "missed": 0, "sole_reason_missed": 0})
                missed = c["outcome"]["verdict"] == "MANQUE"
                d["n"] += 1
                d["missed"] += missed
                d["sole_reason_missed"] += missed and len(c["t0"]["reasons"]) == 1
        for d in out.values():
            d["missed_rate_pct"] = round(100 * d["missed"] / d["n"], 1)
            d["conclusion"] = ("PAS_ASSEZ_DE_DONNEES" if d["n"] < MIN_SAMPLE
                               else "A_TESTER_HORS_ECHANTILLON" if d["sole_reason_missed"]
                               else "RIEN_A_CHANGER")
        return dict(sorted(out.items(), key=lambda kv: -kv[1]["missed"]))

    def report(self, limit: int = 10) -> dict:
        cases = self.cases()
        measured = [c for c in cases if c["outcome"]]
        missed = sorted((c for c in measured if c["outcome"]["verdict"] == "MANQUE"),
                        key=lambda c: -c["outcome"]["peak_x"])
        return {"window_h": self.window_h, "target_x": self.target_x, "rejected": len(cases),
                "measured": len(measured), "without_price_data": len(cases) - len(measured),
                "missed": len(missed),
                "rose_after_stop": sum(c["outcome"]["verdict"] == "MONTEE_APRES_STOP" for c in measured),
                "by_reason": self.by_reason(cases), "top_missed": missed[:limit],
                "note": "N'assouplissez un seuil qu'après « optimize » positif hors échantillon ; jamais un filtre de sécurité."}

    def token(self, mint: str) -> dict:
        """Mode 3 pour un jeton précis : pourquoi n'y est-on pas entré ?"""
        audits = [{"ts": ts, "verdict": v, "flags": [f for f in (flags or "").split(",") if f]}
                  for ts, v, flags in self.audit_db.execute(
                      "SELECT ts, verdict, flags FROM audits WHERE mint=? ORDER BY ts", (mint,))]
        positions = [{"id": i, "opened_at": o, "status": s} for i, o, s in self.audit_db.execute(
            "SELECT id, opened_at, status FROM positions WHERE mint=? ORDER BY opened_at", (mint,))]
        cases = self.cases(mint=mint, finished_only=False)
        if positions:
            why, lesson = "ENTERED", "Une position a été ouverte : voir `report`."
        elif not audits:
            why, lesson = "NEVER_SEEN", "Jeton jamais audité : problème de découverte, pas de filtre."
        elif any(a["verdict"] == "REJECT" for a in audits):
            why, lesson = "SECURITY", SECURITY_LESSON
        elif cases or any(is_selection_only_rejection(a["flags"]) for a in audits):
            why, lesson = "SELECTION", "Rejet de sélection : voir le taux du motif dans `postmortem`, pas ce seul cas."
        else:
            why, lesson = "OTHER", "Signal, social, LLM ou plafond de risque : voir les drapeaux de l'audit."
        return {"mint": mint, "why_not_entered": why, "lesson": lesson, "audits": audits,
                "positions": positions, "cases": cases}


def digest_message(cases: list[dict], target_x: float) -> str:
    """Bilan des fenêtres terminées. Affiche toujours le dénominateur, pas seulement les ratés."""
    measured = [c for c in cases if c["outcome"]]
    missed = sorted((c for c in measured if c["outcome"]["verdict"] == "MANQUE"),
                    key=lambda c: -c["outcome"]["peak_x"])
    lines = [f"🧾 Post-mortem : {len(missed)} hausse(s) ≥ x{target_x:g} manquée(s) sur {len(measured)} jetons "
             "écartés par la sélection"]
    for c in missed[:5]:
        o = c["outcome"]
        lines.append(f"\n{c['mint']}\nx{o['peak_x']:g} en {o['min_to_peak']} min, puis x{o['last_x']:g}"
                     f"\nÉcarté pour : {', '.join(c['t0']['reasons'])}")
    lines.append("\nNe changez pas un seuil sur ces seuls cas : voir `run_bot.py postmortem`.")
    return "\n".join(lines)
