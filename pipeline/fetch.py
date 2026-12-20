"""Daten holen: Kurse (Yahoo Finance) und FRED-Reihen.

Stooq wäre eine Alternative, blockiert automatische Downloads inzwischen aber
mit einer JavaScript-Prüfung und ist deshalb nicht eingebaut.

Alle Funktionen geben pandas-Series mit DatetimeIndex zurück.
"""
from __future__ import annotations

import io
import json
import os
import re
import logging
import time
import urllib.request

import pandas as pd

log = logging.getLogger(__name__)
UA = {"User-Agent": "sektor-wheel-datenjob/1.0"}


def _get(url: str, tries: int = 2, timeout: int = 25) -> bytes:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001 - Netzwerkfehler aller Art
            last = e
            time.sleep(2 * (i + 1))
    safe = re.sub(r"api_key=[^&]+", "api_key=***", url)
    raise RuntimeError(f"Download fehlgeschlagen: {safe}: {last.__class__.__name__}")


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


def load_prices(tickers: list[str], start: str) -> tuple[dict[str, pd.Series], list[str]]:
    """Lädt alle Ticker. Gibt (Kurse, Liste der Fehler) zurück."""
    errors: list[str] = []
    try:
        prices = prices_yahoo(tickers, start)
    except Exception as e:  # noqa: BLE001
        log.warning("Yahoo komplett fehlgeschlagen: %s", e)
        errors.append(f"Yahoo Finance nicht erreichbar ({e.__class__.__name__})")
        prices = {}
    errors += [f"Keine Kurse für {t}" for t in tickers if t not in prices]
    return prices, errors


def fred_series(series_id: str, start: str) -> pd.Series:
    """FRED-Reihe laden.

    Mit Umgebungsvariable FRED_API_KEY über die offizielle API
    (kostenloser Key: https://fred.stlouisfed.org/docs/api/api_key.html),
    sonst über den CSV-Export ohne Key. Der CSV-Export wird von manchen
    Cloud-Netzen geblockt, daher ist der Key die stabilere Variante.
    """
    key = os.environ.get("FRED_API_KEY", "").strip()
    if key:
        url = ("https://api.stlouisfed.org/fred/series/observations"
               f"?series_id={series_id}&observation_start={start}&api_key={key}&file_type=json")
        obs = json.loads(_get(url))["observations"]
        df = pd.DataFrame(obs)[["date", "value"]]
        df["date"] = pd.to_datetime(df["date"])
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        return df.dropna().set_index("date")["value"].rename(series_id)
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={start}"
    raw = _get(url)
    df = pd.read_csv(io.BytesIO(raw))
    df.columns = ["date", "value"]
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna().set_index("date")["value"].rename(series_id)


def load_fred(ids: list[str], start: str) -> tuple[dict[str, pd.Series], list[str]]:
    out, errors, fails = {}, [], 0
    for i in ids:
        if fails >= 2 and not out:
            errors.append(f"FRED-Reihe {i} übersprungen (FRED nicht erreichbar, FRED_API_KEY setzen)")
            continue
        try:
            out[i] = fred_series(i, start)
        except Exception as e:  # noqa: BLE001
            fails += 1
            log.warning("FRED %s: %s", i, e)
            errors.append(f"FRED-Reihe {i} fehlt")
    return out, errors
