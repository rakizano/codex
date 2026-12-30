from commun16 import *
print("fenêtre : frais et meilleure vente")
import strategy.backtest as B
def bilan(lab, cost, fee):
    old = (M.COST, B.FEE_PCT); M.COST, B.FEE_PCT = cost, fee
    v = [(t, n) for m, t, p, f in TOK if (n := net_regles(m, t, p, f)) is not None]; M.COST, B.FEE_PCT = old
    x = [n for _, n in v]; print(f"  {lab:34} moyenne {moy(x):+.1f}% | sans 5 meilleurs {moy(sorted(x)[:-5]):+.1f}% | gagnants {100*moy([a>0 for a in x]):.0f}% | P(<=0) {p_jour(v):.3f} | n {len(x)}")
C = M.CostScenario
bilan("sans aucun frais (théorique)", C("zero", slip_mult=0, slip_floor_pct=0, tip_sol=0, size_sol=.05), 0.0)
bilan("2,25 % par côté, tout compris", C("mini", slip_mult=0, slip_floor_pct=1.25, tip_sol=0, size_sol=.05), 1.0)
bilan("coûts habituels des essais", M.COST, B.FEE_PCT)
q = [v for *_, f in TOK if isinstance(v := f.get("rt_quote_pct"), (int, float))]
print("  aller-retour coté par Jupiter pour l'audit : n", len(q), "| quartiles", [round(x, 2) for x in st.quantiles(q, n=4)] if len(q) > 3 else q)
for r in db.execute("SELECT id, mint, opened_at, closed_at, entry_price_usd, size_sol, token_amount, exit_value_sol, realized_sol, pnl_sol, pnl_pct, peak_pnl_pct, tp1_done, exit_reason FROM positions WHERE status='CLOSED' ORDER BY pnl_pct DESC LIMIT 3"):
    i, m, a, b, p, *_ = r; print("  vente", i, JOUR(a), "durée min", round((b - a) / 60), "| mise", r[5], "| pnl SOL", r[9], "% ", round(r[10], 1), "pic", round(r[11], 1), "TP1", r[12], r[13])
    print("     prix relevés / prix d'entrée :", [(round((t - a) / 60, 1), round(x / p, 2)) for t, x, l in M.readings(None, m, a - 60, b + 600) if x][-40:])
