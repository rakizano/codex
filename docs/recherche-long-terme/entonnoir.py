from commun16 import *
print("fenêtre : entonnoir,", JOUR(TOK[0][1]), "->", JOUR(END), "| jetons sains", len(TOK))
A = db.execute("SELECT ts, mint, verdict, flags FROM audits ORDER BY ts").fetchall()
fl = lambda s: json.loads(s) if s and s.startswith("[") else [x for x in (s or "").split(",") if x]
nom = lambda x: x.split("(")[0].split(":")[0].strip()
par = defaultdict(list)
for t, m, v, f in A: par[m].append((t, v, [nom(x) for x in fl(f)]))
MIN = {m for m, *_ in TOK}; D = {}
SEL = M.__dict__ and __import__("strategy.entry", fromlist=["x"])
achat = {m for m, a in par.items() if any(v == "WATCHLIST_PAPER" for _, v, _ in a)}
rejet = {m: a[0][2] for m, a in par.items() if m not in MIN}
hors = {m: a for m, a in par.items() if all(v == "COPYTOP_REJECT" for _, v, _ in a)}
don = {m for m, f in rejet.items() if m not in hors and f and all(x.startswith("UNKNOWN") for x in f)}
sec = set(rejet) - don - set(hors)
print("analyses", len(A), "| jetons différents", len(par), "| écartés avant audit (signal copy.top)", len(hors), "| sécurité", len(sec), "| données absentes", len(don), "| sains", len(MIN), "| achetables", len(achat))
def compte(ms, titre, k=14):
    c, seul = defaultdict(int), defaultdict(int)
    for m in ms:
        f = set(x for x in par[m][0][2])
        for x in f: c[x] += 1
        if len(f) == 1: seul[next(iter(f))] += 1
    print(titre, "|", "; ".join(f"{x} {n} (seul motif {seul[x]})" for x, n in sorted(c.items(), key=lambda z: -z[1])[:k]))
compte(sec, "SECURITE motifs"); compte(don, "DONNEES motifs")
revus = [m for m in sec if len(par[m]) > 1]
print("refusés sécurité analysés plus d'une fois", len(revus), "| devenus sains plus tard", sum(any(v == "REJECT" for _, v, _ in par[m]) for m in MIN))
liq = [m for m in sec if set(par[m][0][2]) <= {"LOW_LIQUIDITY<15000USD"}]
print("refusés uniquement pour liquidité", len(liq), "| réanalysés ensuite", sum(len(par[m]) > 1 for m in liq))
H = [(5, "5min"), (15, "15min"), (30, "30min"), (60, "1h"), (120, "2h"), (360, "6h"), (1440, "24h")]
prem = {m: next((f for _, v, f in par.get(m, []) if v not in ("REJECT", "COPYTOP_REJECT")), []) for m in MIN}
verd = {m: next((v for _, v, _ in par.get(m, []) if v not in ("REJECT", "COPYTOP_REJECT")), "?") for m in MIN}
FEAT = {m: (t, p, f) for m, t, p, f in TOK}
def devenir(ms, titre):
    out = []
    for h, n in H:
        x = [q / FEAT[m][1] - 1 for m in ms if FEAT[m][1] and (q := prix(m, FEAT[m][0] + 60 * h + 90, 240))]
        out.append(f"{n} {100*st.median(x):+.0f}% (+: {100*moy([a>0 for a in x]):.0f}%)" if len(x) > 4 else f"{n} –")
    x2 = [max((r[1] for r in M.readings(None, m, FEAT[m][0], FEAT[m][0] + 86400) if r[1]), default=0) >= 2 * (FEAT[m][1] or 1e99) for m in ms]
    nets = [n for m in ms if (n := net_regles(m, *FEAT[m])) is not None]
    print(f"{titre} | n {len(ms)} | x2 en 24h {100*moy(x2):.0f}% | médiane brute " + " ".join(out) + f" | net règles actuelles {moy(nets):+.1f}% (sans 5 meilleurs {moy(sorted(nets)[:-5]):+.1f}%, n {len(nets)})")
devenir(list(MIN), "TOUS les sains"); devenir([m for m in MIN if verd[m] == "WATCHLIST_PAPER"], "ACHETABLES dès le 1er regard")
devenir([m for m in MIN if verd[m] != "WATCHLIST_PAPER"], "ECARTES au 1er regard")
mot = defaultdict(list)
for m in MIN:
    for x in {x for x in prem[m] if verd[m] != "WATCHLIST_PAPER"}: mot[x].append(m)
for x, ms in sorted(mot.items(), key=lambda z: -len(z[1])):
    if len(ms) >= 15 and not x.startswith(("SMART_WALLETS", "CHASE")): devenir(ms, "  " + x)
seuls = defaultdict(list)
for m in MIN:
    e = [x for x in prem[m] if not x.startswith(("SMART_WALLETS", "CHASE"))]
    if verd[m] != "WATCHLIST_PAPER" and len(e) == 1: seuls[e[0]].append(m)
print("un seul motif d'écart :", {k: len(v) for k, v in sorted(seuls.items(), key=lambda z: -len(z[1]))})
# --- deuxième regard : critères normaux remplis plus tard ---
from dataclasses import replace
R = replace(Settings.from_env().entry_rules, max_announce_min=None, min_community=0, reject_reused_accounts=False, min_authors=0)
ticks = defaultdict(list)
for t, m, f in db.execute("SELECT ts, mint, features FROM ticks ORDER BY ts"): ticks[m].append((t, json.loads(f)))
nt = [len(v) for v in ticks.values()]
print("relevés d'activité", sum(nt), "sur", len(ticks), "jetons, du", JOUR(min(v[0][0] for v in ticks.values())) if nt else "-", "| médiane par jeton", st.median(nt) if nt else 0)
bon, res = [], []
for m, v in ticks.items():
    if m not in FEAT or m in {x for x in MIN if verd[x] == "WATCHLIST_PAPER"}: continue
    k = next(((t, f) for t, f in v if SEL.evaluate_entry(f, R, "scan")[0]), None)
    if k: bon.append((m, k[0], (k[0] - FEAT[m][0]) / 60, m in achat, k[1]))
print("jetons suivis", len(ticks), "| critères remplis plus tard", len(bon), "| dont achetables d'après le bot", sum(b[3] for b in bon), "| délai médian min", round(st.median(b[2] for b in bon)) if bon else "-")
for lab, sel in (("tous", bon), ("jamais retenus", [b for b in bon if not b[3]])):
    n = [x for m, t, _, _, f in sel if (x := net_regles(m, t, f.get("price_usd") or prix(m, t), FEAT[m][2])) is not None]
    if len(n) > 5: print(f"   net à partir de ce moment, {lab} : {moy(n):+.1f}% médiane {st.median(n):+.1f}% gagnants {100*moy([x>0 for x in n]):.0f}% n {len(n)} sans 5 meilleurs {moy(sorted(n)[:-5]):+.1f}%")
rate = defaultdict(int)
for m, t, _, ok, _ in bon:
    if not ok:
        a = next(((v, f) for ts, v, f in par[m] if ts >= t - 60), ("AUCUNE NOUVELLE ANALYSE", []))
        rate[(a[0], tuple(sorted(a[1]))[:3])] += 1
print("   pourquoi pas retenus :", sorted(rate.items(), key=lambda z: -z[1])[:14])
# --- places ---
S = [(t, m) for t, m, v, _ in A if v == "WATCHLIST_PAPER"]
pos = db.execute("SELECT opened_at, COALESCE(closed_at,?) FROM positions", (END,)).fetchall()
print("signaux", len(S), "| positions ouvertes en même temps, maximum", max(sum(a <= t < b for a, b in pos) for t, _ in pos), "| signaux arrivés dans les 15 min d'un autre", sum(any(0 < abs(t - u) < 900 for u, _ in S) for t, _ in S))
src = defaultdict(int)
for m in MIN: src[FEAT[m][2].get("source")] += 1
print("sains par source", dict(src), "| dex", {k: sum(FEAT[m][2].get("dex_id") == k for m in MIN) for k in {FEAT[m][2].get("dex_id") for m in MIN}})
ages = [FEAT[m][2].get("pair_age_min") for m in MIN if FEAT[m][2].get("pair_age_min") is not None]
print("âge à la détection, minutes, quartiles", [round(x) for x in st.quantiles(ages, n=4)])
for a, b, n in ((0, 30, "<30 min"), (30, 120, "30-120 min"), (120, 1440, "2-24 h"), (1440, 1e9, ">24 h")):
    devenir([m for m in MIN if a <= (FEAT[m][2].get("pair_age_min") if FEAT[m][2].get("pair_age_min") is not None else -1) < b], "  âge " + n)
