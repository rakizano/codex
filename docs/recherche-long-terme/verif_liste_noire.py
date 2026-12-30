"""Effet de la liste noire sur l'historique, et lecture on-chain réelle. Lecture seule sur une copie de la base."""
import asyncio, json, shutil, sqlite3, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from liste_noire import ListeNoire
from fetchers import SolanaRpc
from vigie import PUBLIC_RPC
print("fenêtre : liste noire", flush=True)
a = sqlite3.connect(sys.argv[1]); b = sqlite3.connect("copie.sqlite3"); a.backup(b); b.close(); a.close()
t = time.time(); ln = ListeNoire("copie.sqlite3"); n = ln.importer_audits(); print("repris des audits :", n, "en", round(time.time() - t, 1), "s", ln.report()["motifs"])
q = lambda s: ln.db.execute(s).fetchall()
print("jetons analysés :", q("SELECT COUNT(DISTINCT mint) FROM audits")[0][0])
print("bloqués puis jugés sains plus tard :", q("SELECT COUNT(DISTINCT l.mint), COUNT(DISTINCT CASE WHEN a.verdict='WATCHLIST_PAPER' THEN l.mint END) FROM liste_noire l JOIN audits a ON a.mint=l.mint WHERE a.ts>l.ts AND a.verdict NOT IN ('REJECT','COPYTOP_REJECT')"))
print("bloqués puis achetés :", q("SELECT p.id, p.pnl_pct FROM positions p JOIN liste_noire l ON l.mint=p.mint WHERE p.opened_at>l.ts"))
print("fois où un bloqué a été réanalysé :", q("SELECT COUNT(*) FROM audits a JOIN liste_noire l ON l.mint=a.mint WHERE a.ts>l.ts")[0][0])
for m in ("2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo",): ln.add(m, ["TOKEN2022_PERMANENT_DELEGATE"], "essai", {})
async def go():
    rpc = SolanaRpc(PUBLIC_RPC, retries=1)
    for _ in range(3): print("preuves lues :", await ln.prouver(rpc)); await asyncio.sleep(5)
    await rpc.aclose()
asyncio.run(go())
for m, p in q("SELECT mint, preuve FROM liste_noire WHERE preuve IS NOT NULL LIMIT 4"): print("   ", m[:8], p[:700])
