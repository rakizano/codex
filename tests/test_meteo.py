"""Météo du marché : jamais vert sans données, jamais de donnée postérieure à minuit, jamais d'effet sur le bot."""
import hashlib
import json

import pytest

from meteo import (DAY_S, INCONNU, LOST, MIN_COLOR_DAYS, MIN_DAYS, ORANGE, ROUGE, SEUILS, VERT, Meteo, calibrate, classify,
                   day_gap, day_measure, net_pct, portfolio, replay, results, shuffled_p, token_net, without_best)
from paper_trader import PaperTrader
from strategy.backtest import DataStore, TokenPath, simulate
from strategy.exit import ExitRules
from meteo import COST

J0 = 20_000 * DAY_S
LIMITS = {"daily_max_loss_sol": 1.0, "max_open_positions": 5, "reentry_cooldown_h": 24.0, "bankroll_sol": 1.0, "source_cb_max_losses": 25}
REF = {"parts": [10.0, 20.0, 30.0, 40.0, 50.0], "medianes": [-80.0, -60.0, -40.0, -20.0, 0.0], "rouge_max": 0.35, "vert_min": 0.65}
RULES = ExitRules()


@pytest.fixture
def base(tmp_path):
    path = str(tmp_path / "b.sqlite3")
    store = DataStore(path)
    PaperTrader(path).close_db()                      # crée la table audits, comme dans le bot
    yield path, store.db
    store.close()


def token(db, mint, t0, f, minutes=130, price=1.0, liq=20_000.0, feats=None):
    """Jeton sain détecté à t0, dont le prix vaut f(minute). None = relevé sans prix."""
    db.execute("INSERT INTO observations VALUES (?,?,?,?,?)", (t0, mint, price, 0, json.dumps({"impact_pct": 0.1, **(feats or {})})))
    db.executemany("INSERT INTO snapshots VALUES (?,?,?,?)",
                   [(t0 + 60 * i, mint, f(i), liq if f(i) else None) for i in range(1, minutes + 1)])
    db.commit()


def crowd(db, day, good, n=10):
    """n jetons sains comptés dans l'indice du jour `day`, dont `good` gagnants."""
    for i in range(n):
        token(db, f"C{day}{i}", day - 20 * 3600 + 600 * i, lambda _, i=i: 1.5 if i < good else 0.5)


# --- coûts et mesure ----------------------------------------------------------------
def test_costs_are_at_least_2_25_pct_per_side_and_match_the_backtest():
    assert net_pct(1.0, 0.0) < -2 * 2.25
    assert net_pct(1.0, 3.0) < net_pct(1.0, 0.0)                             # l'impact estimé s'ajoute
    path = TokenPath("m", 0, 1.0, 0, {"impact_pct": 3.0}, [(7200, 1.7, None)])
    hold = ExitRules(exit_mode="FIXED", stop_loss_pct=-1e9, take_profit_pct=1e9, tp1_pct=None, stagnation_min=1e9)
    assert simulate(path, hold, COST).pnl_pct == pytest.approx(net_pct(1.7, 3.0))


def test_token_outcomes(base):
    _, db = base
    token(db, "ok", J0, lambda i: 2.0)
    token(db, "vide", J0, lambda i: 1.0 if i < 100 else None)               # plus aucun prix : disparu
    token(db, "tari", J0, lambda i: 1.0, liq=500.0)
    token(db, "arret", J0, lambda i: 1.0, minutes=60)                        # collecte arrêtée : on ne sait pas
    assert token_net(db, "ok", J0, 1.0, {}) > 80
    assert token_net(db, "vide", J0, 1.0, {}) == token_net(db, "tari", J0, 1.0, {}) == LOST
    assert token_net(db, "arret", J0, 1.0, {}) is None and token_net(db, "ok", J0, None, {}) is None


def test_index_never_reads_after_midnight(base):
    _, db = base
    crowd(db, J0, 4)
    before = day_measure(db, J0)
    assert before["exploitables"] == before["detectes"] == 10 and before["part"] == 40
    db.execute("INSERT INTO snapshots SELECT ts+86400, mint, price_usd*100, liquidity_usd FROM snapshots")
    for i in range(20):                                                      # détectés après la limite de 21 h 50
        token(db, f"T{i}", J0 - 7800 + i, lambda _: 9.0)
    assert day_measure(db, J0) == before


# --- états --------------------------------------------------------------------------
def _m(part, med, n=20, seen=20):
    return {"part": part, "mediane": med, "exploitables": n, "detectes": seen}


def test_states_are_explained_and_reproducible():
    assert classify(REF, _m(50, 0))[0] == VERT and classify(REF, _m(30, -40))[0] == ORANGE and classify(REF, _m(10, -80))[0] == ROUGE
    assert "50 %" in classify(REF, _m(50, 0))[2] and classify(REF, _m(50, 0)) == classify(REF, _m(50, 0))


@pytest.mark.parametrize("m", [_m(None, None, 0, 0), _m(100, 90, 7, 7), _m(100, 90, 15, 20)])
def test_missing_data_is_unknown_never_green(m):
    state, note, why = classify(REF, m)
    assert state == INCONNU and note is None and "il en faut" in why


def test_calibration_ignores_poor_days_and_makes_thirds():
    days = [_m(i, i - 100.0) for i in range(30)] + [_m(99, 99, 3, 3)]
    ref = calibrate(days)
    assert len(ref["parts"]) == 30
    states = [classify(ref, d)[0] for d in days[:30]]
    assert states.count(ROUGE) == states.count(VERT) == 10


def test_thresholds_are_frozen():
    """Les seuils ne changent plus après le début du test : modifier ce fichier doit faire échouer la suite."""
    raw = json.loads(SEUILS.read_text(encoding="utf-8"))
    assert hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest() == "97b2ffe8907f7b14dfef9b7c67a00a4176d6947e37f6db175fc32a0b357877af"
    assert raw["rouge_max"] < raw["vert_min"] and len(raw["parts"]) == len(raw["medianes"]) >= 25


# --- rejeu et portefeuilles -----------------------------------------------------------
def test_replay_uses_current_exits_and_refuses_gaps(base):
    _, db = base
    token(db, "stop", J0, lambda i: 1.0 if i < 5 else 0.5)
    token(db, "trou", J0, lambda i: 1.0, minutes=5)
    token(db, "mort", J0, lambda i: 1.0 if i < 5 else None)
    until = J0 + 7800
    assert replay(db, "stop", J0, 1.0, {}, RULES, until)[2] == "STOP_LOSS"
    assert replay(db, "trou", J0, 1.0, {}, RULES, until) is None
    assert replay(db, "mort", J0, 1.0, {}, RULES, until)[0] < -99


def sig(i, etat=VERT, pnl=10.0, start=None, hold=3600.0, mint=None, source="scan"):
    ts = J0 + 60 * i if start is None else start
    return {"ts": ts, "mint": mint or f"M{i}", "source": source, "jour": J0, "etat": etat, "pnl_pct": pnl, "sortie": ts + hold}


def test_b_only_skips_new_red_entries_and_never_closes_early():
    signals = [sig(0, VERT, 20.0, hold=7200), sig(1, ROUGE, -30.0), sig(2, INCONNU, 5.0), sig(3, ORANGE, -5.0)]
    a, b = portfolio(signals, LIMITS, False), portfolio(signals, LIMITS, True)
    assert {t["mint"] for t in a} == {"M0", "M1", "M2", "M3"} and {t["mint"] for t in b} == {"M0", "M2", "M3"}
    kept = next(t for t in b if t["mint"] == "M0")
    assert kept["sortie"] == signals[0]["sortie"] and kept["pnl_sol"] == pytest.approx(0.05 * 0.2)


def test_portfolios_respect_five_positions_and_free_the_slot_for_b():
    signals = [sig(i, ROUGE if i == 0 else VERT) for i in range(6)]
    a, b = portfolio(signals, LIMITS, False), portfolio(signals, LIMITS, True)
    assert len(a) == 5 and "M5" not in {t["mint"] for t in a}
    assert "M5" in {t["mint"] for t in b}                                     # indépendants : B avait encore une place


def test_portfolios_keep_the_bot_limits():
    again = [sig(0, pnl=-10.0, mint="X"), sig(0, start=J0 + 7200, mint="X"), sig(0, start=J0 + 2 * DAY_S, mint="X")]
    assert len(portfolio(again, LIMITS, False)) == 2                          # 24 h d'attente après une perte
    brake = [sig(0, pnl=-50.0), sig(0, start=J0 + 7200, mint="Y")]
    assert len(portfolio(brake, {**LIMITS, "daily_max_loss_sol": 0.02}, False)) == 1


def test_results_measures():
    r = results([{"pnl_sol": x, "pnl_pct": 2000 * x, "etat": ROUGE} for x in (0.01, -0.03, 0.02)])
    assert r["total_sol"] == 0 and r["drawdown_sol"] == -0.03 and r["mediane_pct"] == 20 and r["par_etat"][ROUGE]["ventes"] == 3


# --- statistiques par jour -------------------------------------------------------------
def test_days_weigh_the_same_whatever_their_size():
    assert day_gap([[10.0] * 100, [0.0]], [[0.0]]) == 5.0


def test_shuffle_detects_a_real_gap_and_not_noise():
    green, red = [[20.0 + i % 3] for i in range(12)], [[-20.0 - i % 3] for i in range(12)]
    assert shuffled_p(green, red, 2000) < 0.01 and shuffled_p([[1.0], [-1.0]] * 6, [[1.0], [-1.0]] * 6, 2000) > 0.3


def test_without_best_removes_five_values_overall():
    assert without_best([[100.0, 1.0], [99.0, 98.0, 97.0, 96.0, 2.0]]) == [[1.0], [2.0]]


# --- déroulé complet ---------------------------------------------------------------------
def test_live_run_records_refusals_without_touching_the_bot(base):
    path, db = base
    now = [J0 - DAY_S + 100.0]
    m = Meteo(path, RULES, LIMITS, clock=lambda: now[0], ref=REF)
    db.execute("INSERT INTO audits VALUES (?,?,?,?,?)", (now[0], "AVANT", "WATCHLIST_PAPER", "", None))
    db.commit()
    m.tick()                                                                  # rien d'antérieur au départ n'est jugé
    assert m.report()["debut"] == J0 and m.report()["jours"][0]["etat"] == INCONNU and not m.report()["signaux"]
    crowd(db, J0, 0)                                                          # veille catastrophique : jour rouge
    now[0] = J0 + 60
    token(db, "ACHAT", J0 + 30, lambda i: 1 + i / 50, minutes=24 * 60)
    db.execute("INSERT INTO audits VALUES (?,?,?,?,?)", (J0 + 40, "ACHAT", "WATCHLIST_PAPER", "", None))
    db.commit()
    untouched = [db.execute(f"SELECT COUNT(*) FROM {t}").fetchone() for t in ("positions", "audits", "observations", "snapshots")]
    m.tick()
    m.tick()
    r = m.report()
    assert r["jours"][0]["etat"] == ROUGE and r["signaux"] == 1 and r["juges"] == 0
    now[0] = J0 + 3 * 3600
    m.tick()
    r = m.report()
    assert r["juges"] == r["refuses"] == 1 and r["a"]["total_sol"] > 0 and r["b"]["ventes"] == 0
    now[0] = J0 + 2 * DAY_S + 700
    m.tick()
    r = m.report()
    assert r["hausses"] == r["hausses_refusees"] == 1 and r["marche"]["jetons_x2"][ROUGE] == [1, 1] and r["verdict"] is None
    assert untouched == [db.execute(f"SELECT COUNT(*) FROM {t}").fetchone() for t in ("positions", "audits", "observations", "snapshots")]
    json.dumps(r)
    m.close()


def test_state_and_thresholds_are_never_rewritten(base):
    path, db = base
    crowd(db, J0, 0)
    m = Meteo(path, RULES, LIMITS, clock=lambda: J0 + 60.0, ref=REF)
    m.tick()
    m.close()
    crowd(db, J0 + 1, 10)                                                     # données arrivées après coup
    other = Meteo(path, RULES, LIMITS, clock=lambda: J0 + 120.0, ref={**REF, "rouge_max": -1.0, "vert_min": 0.0})
    other.tick()
    assert other.report()["jours"][0]["etat"] == ROUGE and other._meta("seuils") == REF
    other.close()


def test_signal_right_after_midnight_waits_for_the_new_colour(base):
    path, db = base
    now = [J0 - 1.0]
    m = Meteo(path, RULES, LIMITS, clock=lambda: now[0], ref=REF)
    m._set("debut", J0 - DAY_S)
    token(db, "MINUIT", J0, lambda i: 1.0)
    db.execute("INSERT INTO audits VALUES (?,?,?,?,?)", (J0 + 0.5, "MINUIT", "WATCHLIST_PAPER", "", None))
    db.commit()
    m.tick()
    assert m.report()["signaux"] == 0
    now[0] = J0 + 30
    m.tick()
    assert m.report()["signaux"] == 1
    m.close()


def _trial(base, days=MIN_DAYS, good=20.0, bad=-20.0, unknown=0, signals=100):
    path, db = base
    m = Meteo(path, RULES, LIMITS, clock=lambda: J0, ref=REF)
    m._set("debut", J0)
    for d in range(days):
        day, green = J0 + d * DAY_S, d % 2 == 0
        state = INCONNU if d < unknown else VERT if green else ROUGE
        m.db.execute("INSERT INTO meteo_jours VALUES (?,?,?,?,?,?,?,?,?)", (day, state, 1, 1, 10, 10, 0.5, "", day))
        m.db.execute("INSERT INTO meteo_bilans VALUES (?,?,?,?)", (day, 10, json.dumps([(good if green else bad) + i for i in range(10)]), 1))
    for i in range(signals):
        d = i % days
        ts, green = J0 + d * DAY_S + 100 * i, d % 2 == 0
        m.db.execute("INSERT INTO meteo_signaux VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (ts, f"S{i}", "scan", J0 + d * DAY_S, VERT if green else ROUGE, "JUGE", good if green else bad, ts + 60, "X", 3.0 if green else 1.0))
    return m


def test_verdict_waits_for_every_quota(base):
    assert _trial(base, days=MIN_DAYS - 1).verdict() is None


def test_verdict_waits_for_signals_and_colors(base):
    m = _trial(base, signals=99)
    assert m.verdict() is None
    m.db.execute(f"UPDATE meteo_jours SET etat='{ORANGE}' WHERE etat='{ROUGE}' AND jour>{J0 + 2 * (MIN_COLOR_DAYS - 1) * DAY_S}")
    assert m.verdict() is None


def test_verdict_accepts_a_clear_gap_only(base):
    v = _trial(base).verdict()
    assert v["avantage"] and v["rentable"] and all(v["conditions"].values())


def test_verdict_rejects_no_gap(base):
    v = _trial(base, good=-10.0, bad=-10.0).verdict()
    assert not v["avantage"] and not v["rentable"] and not v["conditions"]["jours verts meilleurs que rouges"]


def test_verdict_less_losses_is_not_profitable(base):
    v = _trial(base, good=-5.0, bad=-40.0).verdict()
    assert v["avantage"] and not v["rentable"]


def test_verdict_rejects_incomplete_data(base):
    m = _trial(base, unknown=10)
    assert not m.verdict()["conditions"]["données assez complètes"]
