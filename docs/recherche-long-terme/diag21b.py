"""Suite du diagnostic 21 : les plus gros écarts de vente, et l'effet de chaque délai jeton par jeton."""
import contextlib, io, sys
from pathlib import Path
src = Path(__file__).with_name("diag21.py").read_text().split('table("(b) relevés de 5 s"')[0]
with contextlib.redirect_stdout(io.StringIO()):
    exec(src)
print("fenêtre : diagnostic 21, suite", flush=True)
cols = {r[1] for r in db.execute("PRAGMA table_info(positions)")}
print("(a) écart enregistré par vente, du pire au meilleur ; prix relevés de -3 à +3 min (en % du prix d'achat) et liquidité")
for i, m, o, c, slip, why, pnl, p0 in db.execute("SELECT id, mint, opened_at, closed_at, exit_slippage_pct, exit_reason, pnl_pct, entry_price_usd "
        "FROM positions WHERE status='CLOSED' AND exit_slippage_pct IS NOT NULL ORDER BY exit_slippage_pct DESC").fetchall()[:8]:
    s = [(round((t - c) / 60, 1), round(100 * p / p0) if p and p0 else None, round(l) if l else l) for t, p, l in
         db.execute("SELECT ts, price_usd, liquidity_usd FROM snapshots WHERE mint=? AND ts BETWEEN ? AND ? ORDER BY ts", (m, c - 180, c + 180))]
    print(f"    vente {i} {why} écart {slip:.1f}% net {pnl:+.1f}% durée {(c-o)/60:.0f} min | {s}")
print("    zéro exactement (écart favorable, ramené à 0) :", sum(r[0] == 0 for r in v), "sur", len(v))
L = [(P, F.get(m, {})) for m, P in pts.items() if len(P) > 30]
R = [[vente(P, f, r) for r in (0, 5, 15, 30, 60)] for P, f in L]
ok = [r for r in R if None not in r]
print("(b) jetons suivis toutes les 5 s :", len(R), "| non terminés, exclus :", len(R) - len(ok))
for k, d in enumerate((5, 15, 30, 60), 1):
    x = sorted(r[k] - r[0] for r in ok)
    print(f"    immédiat contre {d} s : n {len(x)} | moyenne {moy(x):+.1f} | médiane {st.median(x):+.1f} | pire {x[0]:+.0f} | meilleur {x[-1]:+.0f} | "
          f"perdent plus de 5 points {sum(z < -5 for z in x)} | gagnent plus de 5 points {sum(z > 5 for z in x)}")
