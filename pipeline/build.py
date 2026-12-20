"""Datenjob: lädt Kurse und FRED-Reihen, rechnet alles und schreibt site/data/latest.json.

Aufruf:
    python -m pipeline.build            # echte Daten
    python -m pipeline.build --demo     # synthetische Daten, ohne Netzwerk (zum Testen)
"""
from __future__ import annotations

import argparse
import json
import logging
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import compute as C
from . import config as K

OUT = Path(__file__).resolve().parent.parent / "site" / "data" / "latest.json"
log = logging.getLogger("build")


def de(x: float, nd: int = 1) -> str:
    s = f"{x:,.{nd}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def all_tickers() -> list[str]:
    t = set()
    for grp in [*K.REGIONS.values(), K.CROSS]:
        t.add(grp["benchmark"][0])
        t.update(x[2] for x in grp["items"])
    return sorted(t)


# ---------------------------------------------------------------- Demo-Daten
def demo_prices(tickers: list[str]) -> dict[str, pd.Series]:
    idx = pd.bdate_range("2004-01-01", pd.Timestamp.today().normalize())
    out = {}
    for k, t in enumerate(tickers):
        rng = np.random.default_rng(k + 7)
        cyc = 0.0008 * np.sin(np.arange(len(idx)) / (60 + 9 * k) + k)
        r = rng.normal(0.0003, 0.011, len(idx)) + cyc
        out[t] = pd.Series(100 * np.exp(np.cumsum(r)), index=idx, name=t)
    return out


def demo_fred() -> dict[str, pd.Series]:
    idx = pd.date_range("2015-01-01", pd.Timestamp.today().normalize(), freq="D")
    rng = np.random.default_rng(1)
    base = {"WALCL": 7e6, "WTREGEN": 7e5, "RRPONTSYD": 300, "DTWEXBGS": 120, "DFII10": 1.8,
            "T10Y2Y": 0.4, "BAMLH0A0HYM2": 3.2, "BAMLHE00EHYIOAS": 3.4, "BAMLEMCBPIOAS": 2.1,
            "ECBASSETSW": 6.5e6, "VIXCLS": 16}
    return {k: pd.Series(v * (1 + np.cumsum(rng.normal(0, 0.002, len(idx)))), index=idx, name=k)
            for k, v in base.items()}


# ---------------------------------------------------------------- Bausteine
def build_group(grp: dict, prices: dict[str, pd.Series], today: pd.Timestamp, errors: list[str]) -> dict | None:
    bt, bname = grp["benchmark"]
    if bt not in prices:
        errors.append(f"{grp['name']}: Benchmark {bt} fehlt, Gruppe übersprungen")
        return None
    bench = prices[bt]
    items, season_rows = [], []
    as_of = None
    for key, name, t in grp["items"]:
        if t not in prices:
            continue
        df = C.rrg(prices[t], bench, K.RS_SMOOTH, K.Z_WINDOW)
        if len(df) < 2:
            errors.append(f"{name} ({t}): zu wenig Historie")
            continue
        tail = df.tail(K.TAIL_WEEKS)
        r, m = float(tail["ratio"].iloc[-1]), float(tail["mom"].iloc[-1])
        perf_abs, perf_rel = C.rel_perf(prices[t], bench, K.PERF_WEEKS)
        as_of = max(as_of or tail.index[-1], tail.index[-1])
        items.append({
            "key": key, "name": name, "ticker": t,
            "ratio": round(r, 2), "mom": round(m, 2),
            "quadrant": C.quadrant(r, m),
            # neueste Woche zuerst
            "tail": [[round(a, 2), round(b, 2)] for a, b in zip(tail["ratio"][::-1], tail["mom"][::-1])],
            "perf_abs": None if math.isnan(perf_abs) else round(perf_abs, 2),
            "perf_rel": None if math.isnan(perf_rel) else round(perf_rel, 2),
        })
        s = C.seasonality(prices[t], bench, K.SEASON_YEARS, today)
        season_rows.append({"name": name, **s})
    if not items:
        return None
    title, summary = C.headline(items, grp["kind"])
    out = {
        "name": grp["name"], "kind": grp["kind"],
        "benchmark": {"ticker": bt, "name": bname},
        "as_of": as_of.strftime("%Y-%m-%d"),
        "title": title, "summary": summary,
        "items": items,
        "seasonality": season_rows,
    }
    if grp["kind"] == "sektoren":
        out["clock"] = C.clock_phase(items, K.CLOCK_PHASES)
    return out


def build_regime(region: str, fred: dict[str, pd.Series]) -> dict:
    series = dict(fred)
    if all(k in fred for k in ("WALCL", "WTREGEN", "RRPONTSYD")):
        series["NETLIQ"] = C.net_liquidity(fred["WALCL"], fred["WTREGEN"], fred["RRPONTSYD"])
    inds = []
    for name, sid, good, tol, unit in K.REGIME.get(region, []):
        if sid not in series:
            inds.append({"name": name, "signal": "n", "text": "keine Daten"})
            continue
        sg = C.signal(series[sid], good, tol, K.REGIME_LOOKBACK_WEEKS)
        if sg is None:
            inds.append({"name": name, "signal": "n", "text": "keine Daten"})
            continue
        big = abs(sg["value"]) >= 1000
        nd = 0 if big else 2
        word = "seitwärts" if sg["signal"] == "y" else ("steigend" if sg["change"] > 0 else "fallend")
        chg = ("+" if sg["change"] > 0 else "") + de(sg["change"], nd)
        inds.append({
            "name": name, "signal": sg["signal"], "series": sid,
            "value": round(sg["value"], 3), "change": round(sg["change"], 3), "date": sg["date"],
            "text": f"{word}, {de(sg['value'], nd)} {unit} ({chg} in 3 Mon.)".replace("  ", " "),
        })
    score, label = C.regime_score([i["signal"] for i in inds])
    return {"score": score, "label": label, "indicators": inds}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="synthetische Daten ohne Netzwerk")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    today = pd.Timestamp.today().normalize()
    tickers = all_tickers()
    errors: list[str] = []
    if args.demo:
        prices, fred = demo_prices(tickers), demo_fred()
    else:
        from . import fetch
        prices, e1 = fetch.load_prices(tickers, K.HISTORY_START)
        fred, e2 = fetch.load_fred(list(K.FRED_SERIES), "2010-01-01")
        errors += e1 + e2

    regions = {}
    for rid, grp in K.REGIONS.items():
        g = build_group(grp, prices, today, errors)
        if g:
            g["regime"] = build_regime(rid, fred)
            regions[rid] = g
    cross = build_group(K.CROSS, prices, today, errors)

    if not regions:
        raise SystemExit("Keine Region konnte berechnet werden, latest.json bleibt unverändert.")

    data = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "demo": bool(args.demo),
        "params": {"rs_smooth": K.RS_SMOOTH, "z_window": K.Z_WINDOW, "perf_weeks": K.PERF_WEEKS,
                   "season_years": K.SEASON_YEARS, "regime_lookback_weeks": K.REGIME_LOOKBACK_WEEKS},
        "clock_phases": [{"name": n, "keys": k} for n, k in K.CLOCK_PHASES],
        "regions": regions,
        "cross": cross,
        "errors": errors,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log.info("geschrieben: %s (%d Regionen, %d Hinweise)", out, len(regions), len(errors))
    for e in errors:
        log.warning(e)


if __name__ == "__main__":
    main()
