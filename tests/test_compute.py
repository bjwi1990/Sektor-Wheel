import numpy as np
import pandas as pd

from pipeline import compute as C


def _series(drift, n=600, seed=0):
    idx = pd.bdate_range("2015-01-01", periods=n)
    rng = np.random.default_rng(seed)
    r = rng.normal(drift, 0.005, n)
    return pd.Series(100 * np.exp(np.cumsum(r)), index=idx)


def test_quadrant():
    assert C.quadrant(101, 101) == "fuehrend"
    assert C.quadrant(101, 99) == "schwaecher"
    assert C.quadrant(99, 99) == "nachzuegler"
    assert C.quadrant(99, 101) == "erholung"


def test_rrg_outperformer_has_ratio_above_100():
    bench = _series(0.0, seed=1)
    # Sektor holt in den letzten Wochen deutlich auf
    sec = bench * _series(0.0, seed=9) / 100
    sec.iloc[-40:] = sec.iloc[-40:] * np.linspace(1, 1.15, 40)
    df = C.rrg(sec, bench, smooth=4, n=26)
    assert df["ratio"].iloc[-1] > 100
    assert not df.isna().any().any()


def test_rel_perf():
    bench = _series(0.0, seed=2)
    sec = bench * 1.0
    sec.iloc[-1] = sec.iloc[-1] * 1.10
    ab, rel = C.rel_perf(sec, bench, 4)
    assert round(rel, 1) == 10.0


def test_seasonality_excludes_current_month():
    idx = pd.bdate_range("2010-01-01", "2020-06-15")
    bench = pd.Series(100.0, index=idx)
    sec = pd.Series(100.0, index=idx)
    # jeden März +5 % Mehrrendite
    for y in range(2010, 2021):
        sec[sec.index >= f"{y}-03-15"] *= 1.05
    s = C.seasonality(sec, bench, 20, pd.Timestamp("2020-06-15"))
    assert s["avg"][2] > 4.9 and s["hit"][2] == 100
    assert s["avg"][5] == 0 or s["n"][5] == 10  # Juni 2020 läuft noch -> 10 Jahre
    assert s["n"][5] == 10


def test_signal_and_score():
    idx = pd.date_range("2024-01-01", periods=200, freq="D")
    up = pd.Series(np.linspace(0, 10, 200), index=idx)
    assert C.signal(up, "up", 0.5, 13)["signal"] == "g"
    assert C.signal(up, "down", 0.5, 13)["signal"] == "r"
    flat = pd.Series(1.0, index=idx)
    assert C.signal(flat, "up", 0.5, 13)["signal"] == "y"
    assert C.regime_score(["g", "g", "y", "r"]) == (62, "Leicht Risk-on")
    assert C.regime_score([])[0] is None


def test_net_liquidity_units():
    idx = pd.date_range("2024-01-03", periods=10, freq="W-WED")
    walcl = pd.Series(7_000_000.0, index=idx)      # Mio.
    tga = pd.Series(700_000.0, index=idx)          # Mio.
    rrp = pd.Series(300.0, index=pd.date_range("2024-01-01", periods=80, freq="D"))  # Mrd.
    nl = C.net_liquidity(walcl, tga, rrp)
    assert nl.index[-1] == idx[-1]
    assert float(nl.iloc[-1]) == 7000 - 700 - 300


def test_clock_phase_points_to_strongest_group():
    phases = [("a", ["fin"]), ("b", ["tech"]), ("c", ["energy"]), ("d", ["util"])]
    items = [
        {"key": "fin", "ratio": 100, "mom": 100},
        {"key": "tech", "ratio": 100, "mom": 100},
        {"key": "energy", "ratio": 104, "mom": 102},
        {"key": "util", "ratio": 97, "mom": 98},
    ]
    ph = C.clock_phase(items, phases)["phase"]
    assert 2 <= ph < 3


def test_headline():
    items = [
        {"name": "Banken", "quadrant": "fuehrend", "ratio": 102},
        {"name": "Tech", "quadrant": "schwaecher", "ratio": 101},
        {"name": "Energie", "quadrant": "erholung", "ratio": 99},
    ]
    t, s = C.headline(items, "sektoren")
    assert "Banken" in t and "Tech" in t
    assert "Energie" in s


def test_headline_singular():
    t, _ = C.headline([{"name": "Südkorea", "quadrant": "erholung", "ratio": 99}], "laender")
    assert t == "Südkorea dreht nach oben"
