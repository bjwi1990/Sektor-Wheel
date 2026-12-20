"""Daten holen: Kurse (Yahoo Finance, Fallback Stooq) und FRED-Reihen.

Alle Funktionen geben pandas-Series mit DatetimeIndex zurück.
"""
from __future__ import annotations

import io
import logging
import time
import urllib.request

import pandas as pd

log = logging.getLogger(__name__)
UA = {"User-Agent": "sektor-wheel-datenjob/1.0"}


def _get(url: str, tries: int = 3) -> bytes:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001 - Netzwerkfehler aller Art
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"Download fehlgeschlagen: {url}: {last}")


def stooq_symbol(ticker: str) -> str:
    t = ticker.lower()
    if t.endswith(".de"):
        return t
    return f"{t}.us"


def prices_yahoo(tickers: list[str], start: str) -> dict[str, pd.Series]:
    import yfinance as yf

    df = yf.download(
        tickers, start=start, auto_adjust=True, progress=False,
        group_by="ticker", threads=True,
    )
    out: dict[str, pd.Series] = {}
    for t in tickers:
        try:
            s = df[t]["Close"] if len(tickers) > 1 else df["Close"]
            if isinstance(s, pd.DataFrame):
                s = s.iloc[:, 0]
            s = s.dropna()
            if len(s) > 60:
                out[t] = s.rename(t)
        except KeyError:
            pass
    return out


def price_stooq(ticker: str) -> pd.Series | None:
    url = f"https://stooq.com/q/d/l/?s={stooq_symbol(ticker)}&i=d"
    try:
        raw = _get(url)
        df = pd.read_csv(io.BytesIO(raw), parse_dates=["Date"], index_col="Date")
        s = df["Close"].dropna()
        return s.rename(ticker) if len(s) > 60 else None
    except Exception as e:  # noqa: BLE001
        log.warning("Stooq %s: %s", ticker, e)
        return None


def load_prices(tickers: list[str], start: str) -> tuple[dict[str, pd.Series], list[str]]:
    """Lädt alle Ticker. Gibt (Kurse, Liste der Fehler) zurück."""
    errors: list[str] = []
    try:
        prices = prices_yahoo(tickers, start)
    except Exception as e:  # noqa: BLE001
        log.warning("Yahoo komplett fehlgeschlagen: %s", e)
        errors.append(f"Yahoo Finance nicht erreichbar ({e.__class__.__name__})")
        prices = {}
    for t in tickers:
        if t not in prices:
            s = price_stooq(t)
            if s is not None:
                prices[t] = s
            else:
                errors.append(f"Keine Kurse für {t}")
    return prices, errors


def fred_series(series_id: str, start: str) -> pd.Series:
    """FRED ohne API-Key über den offiziellen CSV-Export."""
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={start}"
    raw = _get(url)
    df = pd.read_csv(io.BytesIO(raw))
    df.columns = ["date", "value"]
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna().set_index("date")["value"].rename(series_id)


def load_fred(ids: list[str], start: str) -> tuple[dict[str, pd.Series], list[str]]:
    out, errors = {}, []
    for i in ids:
        try:
            out[i] = fred_series(i, start)
        except Exception as e:  # noqa: BLE001
            log.warning("FRED %s: %s", i, e)
            errors.append(f"FRED-Reihe {i} fehlt")
    return out, errors
