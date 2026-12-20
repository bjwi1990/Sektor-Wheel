"""Kennzahlen: RS-Ratio/RS-Momentum (RRG-Näherung), Saisonalität,
Liquiditäts-Regime und Konjunkturuhr. Reine Funktionen ohne Netzwerk.

Hinweis: Die Original-RRG-Formel von Julius de Kempenaer ist nicht
veröffentlicht. Hier wird eine gängige, offene Näherung verwendet:
  RS        = Kurs Sektor / Kurs Benchmark
  RS-Ratio  = 100 + z-Wert der geglätteten RS über Z_WINDOW Wochen
  Momentum  = 100 + z-Wert der Wochenänderung des RS-Ratio über Z_WINDOW Wochen
Werte über 100 = besser als Markt bzw. Stärke nimmt zu.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

QUADRANTS = {
    "fuehrend": "Führend",
    "schwaecher": "Schwächer werdend",
    "nachzuegler": "Nachzügler",
    "erholung": "Erholung",
}


def weekly(s: pd.Series) -> pd.Series:
    """Wochenschlusskurse (Freitag)."""
    s = s.copy()
    s.index = pd.to_datetime(s.index).tz_localize(None)
    return s.resample("W-FRI").last().dropna()


def _z(s: pd.Series, n: int) -> pd.Series:
    m = s.rolling(n, min_periods=n).mean()
    sd = s.rolling(n, min_periods=n).std()
    return (s - m) / sd.replace(0, np.nan)


def rrg(price: pd.Series, bench: pd.Series, smooth: int, n: int) -> pd.DataFrame:
    """Wöchentliche RS-Ratio- und RS-Momentum-Zeitreihe."""
    p, b = weekly(price), weekly(bench)
    df = pd.concat([p, b], axis=1, join="inner").dropna()
    rs = 100 * df.iloc[:, 0] / df.iloc[:, 1]
    rs_s = rs.ewm(span=smooth, adjust=False).mean()
    ratio = 100 + _z(rs_s, n)
    mom_raw = ratio.diff().ewm(span=smooth, adjust=False).mean()
    mom = 100 + _z(mom_raw, n)
    return pd.DataFrame({"ratio": ratio, "mom": mom}).dropna()


def quadrant(ratio: float, mom: float) -> str:
    if ratio >= 100:
        return "fuehrend" if mom >= 100 else "schwaecher"
    return "erholung" if mom >= 100 else "nachzuegler"


def rel_perf(price: pd.Series, bench: pd.Series, weeks: int) -> tuple[float, float]:
    """(absolute, relative) Performance in % über `weeks` Wochen."""
    p, b = weekly(price), weekly(bench)
    df = pd.concat([p, b], axis=1, join="inner").dropna()
    if len(df) <= weeks:
        return float("nan"), float("nan")
    a = df.iloc[-1] / df.iloc[-1 - weeks]
    return (a.iloc[0] - 1) * 100, (a.iloc[0] / a.iloc[1] - 1) * 100


def seasonality(price: pd.Series, bench: pd.Series, years: int, today: pd.Timestamp) -> dict:
    """Durchschnittliche Monats-Mehrrendite ggü. Benchmark, Trefferquote, Anzahl Jahre.

    Der laufende (unvollständige) Monat wird ausgeschlossen.
    """
    p = price.copy()
    b = bench.copy()
    for s in (p, b):
        s.index = pd.to_datetime(s.index).tz_localize(None)
    pm, bm = p.resample("ME").last(), b.resample("ME").last()
    df = pd.concat([pm, bm], axis=1, join="inner").dropna()
    r = df.pct_change().dropna()
    rel = ((1 + r.iloc[:, 0]) / (1 + r.iloc[:, 1]) - 1) * 100
    cur_month_end = (today + pd.offsets.MonthEnd(0)).normalize()
    rel = rel[rel.index < cur_month_end]
    rel = rel[rel.index > cur_month_end - pd.DateOffset(years=years)]
    avg, hit, n = [], [], []
    for m in range(1, 13):
        x = rel[rel.index.month == m]
        n.append(int(len(x)))
        avg.append(round(float(x.mean()), 2) if len(x) else None)
        hit.append(round(float((x > 0).mean() * 100)) if len(x) else None)
    return {"avg": avg, "hit": hit, "n": n}


def net_liquidity(walcl: pd.Series, tga: pd.Series, rrp: pd.Series) -> pd.Series:
    """Fed-Nettoliquidität in Mrd. USD = Bilanz - TGA - Reverse Repo (wöchentlich, Mittwoch)."""
    w = walcl.dropna().sort_index()
    t = tga.sort_index().reindex(w.index, method="ffill") / 1000
    r = rrp.sort_index().reindex(w.index, method="ffill").fillna(0)
    return (w / 1000 - t - r).dropna()


def signal(series: pd.Series, good: str, tol: float, lookback_weeks: int) -> dict | None:
    s = series.dropna()
    if len(s) < 5:
        return None
    last_date = s.index[-1]
    past = s[s.index <= last_date - pd.Timedelta(weeks=lookback_weeks)]
    if past.empty:
        return None
    now, before = float(s.iloc[-1]), float(past.iloc[-1])
    chg = now - before
    if abs(chg) < tol:
        sig = "y"
    elif (chg > 0) == (good == "up"):
        sig = "g"
    else:
        sig = "r"
    return {"value": now, "change": chg, "signal": sig, "date": last_date.strftime("%Y-%m-%d")}


REGIME_LABELS = [(65, "Risk-on"), (55, "Leicht Risk-on"), (45, "Neutral"), (35, "Leicht Risk-off"), (0, "Risk-off")]


def regime_score(signals: list[str]) -> tuple[int | None, str]:
    pts = {"g": 1.0, "y": 0.5, "r": 0.0}
    vals = [pts[s] for s in signals if s in pts]
    if not vals:
        return None, "Keine Daten"
    score = round(sum(vals) / len(vals) * 100)
    label = next(l for t, l in REGIME_LABELS if score >= t)
    return score, label


def clock_phase(items: list[dict], phases: list[tuple[str, list[str]]]) -> dict | None:
    """Geschätzte Zyklusphase aus der Stärke der jeweils typischen Sektoren.

    Jede Phase bekommt einen Score (mittlere Abweichung von 100 bei RS-Ratio
    plus halbem Momentum). Daraus wird per Softmax ein gewichteter Winkel
    gebildet. Ergebnis: Phase als Zahl 0..4 (0 = Beginn früher Aufschwung).
    """
    by = {i["key"]: i for i in items}
    scores = []
    for _, keys in phases:
        vals = [(by[k]["ratio"] - 100) + 0.5 * (by[k]["mom"] - 100) for k in keys if k in by]
        scores.append(sum(vals) / len(vals) if vals else None)
    if all(s is None for s in scores):
        return None
    sc = [s if s is not None else min(x for x in scores if x is not None) for s in scores]
    w = np.exp(np.array(sc) * 1.5)
    w = w / w.sum()
    ang = [(i + 0.5) * math.pi / 2 for i in range(len(phases))]
    x = float(sum(wi * math.cos(a) for wi, a in zip(w, ang)))
    y = float(sum(wi * math.sin(a) for wi, a in zip(w, ang)))
    pos = (math.atan2(y, x) % (2 * math.pi)) / (math.pi / 2)
    return {"phase": round(pos, 3), "scores": [round(s, 2) if s is not None else None for s in scores]}


def headline(items: list[dict], kind: str) -> tuple[str, str]:
    """Automatische Überschrift und Kurztext aus den Quadranten."""
    q = {k: sorted([i for i in items if i["quadrant"] == k], key=lambda i: -i["ratio"]) for k in QUADRANTS}
    names = lambda lst, n=2: " und ".join(i["name"] for i in lst[:n])  # noqa: E731
    lead, weak, imp = q["fuehrend"], q["schwaecher"], q["erholung"]
    pl = lambda lst, sg, plr: sg if len(lst[:2]) == 1 else plr  # noqa: E731
    if lead and weak:
        title = f"Geld fließt in {names(lead)}, {names(weak, 1)} verliert Schwung"
    elif lead:
        title = f"{names(lead)} {pl(lead, 'führt', 'führen')} die Rotation an"
    elif imp:
        title = f"{names(imp)} {pl(imp, 'dreht', 'drehen')} nach oben"
    else:
        title = "Keine klare Führung, der Markt rotiert"
    parts = []
    if lead:
        parts.append(f"Führend: {', '.join(i['name'] for i in lead)}.")
    if imp:
        parts.append(f"Kommen aus dem Tal: {', '.join(i['name'] for i in imp)}.")
    if weak:
        parts.append(f"Verlieren Schwung: {', '.join(i['name'] for i in weak)}.")
    if q["nachzuegler"]:
        parts.append(f"Nachzügler: {', '.join(i['name'] for i in q['nachzuegler'])}.")
    return title, " ".join(parts)
