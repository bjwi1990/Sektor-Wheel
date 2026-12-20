# Sektor-Wheel

Sektorrotation, Liquiditäts-Regime und Saisonalität als Rotationsrad (RRG-Prinzip).
Statische Website auf GitHub Pages, Daten kommen aus einem täglichen GitHub-Actions-Job.

## Aufbau

```
pipeline/       Python-Datenjob
  config.py     Universum (ETFs je Region), FRED-Reihen, Parameter
  fetch.py      Kurse von Yahoo Finance, FRED per API-Key oder CSV-Export
  compute.py    RS-Ratio/RS-Momentum, Saisonalität, Regime, Konjunkturuhr
  build.py      rechnet alles und schreibt site/data/latest.json
site/           statisches Frontend (index.html, app.js, style.css), liest nur das JSON
tests/          Unit-Tests für die Rechenlogik
.github/workflows/update.yml   werktags 22:30 UTC: Tests, Datenjob, Commit, Pages-Deploy
```

## Datenquellen

| Was | Quelle | Hinweis |
|---|---|---|
| Sektor-/Länder-/Anlageklassen-ETFs | Yahoo Finance via `yfinance` | inoffiziell, kann ausfallen |
| Fed-Bilanz, TGA, Reverse Repo, Dollar, Realzins, Zinskurve, Spreads, VIX, EZB-Bilanz | FRED (St. Louis Fed) | offiziell; mit Secret `FRED_API_KEY` über die API, sonst CSV-Export |

Universum: USA = SPDR-Sektor-ETFs gegen SPY, Europa = iShares STOXX Europe 600 Sektor-ETFs (Xetra) gegen EXSA,
EM = Länder-ETFs gegen EEM, Anlageklassen gegen ACWI. Anpassen in `pipeline/config.py`.

## Lokal ausführen

```bash
pip install -r requirements.txt
python -m pytest -q
python -m pipeline.build          # echte Daten
python -m pipeline.build --demo   # synthetische Daten ohne Netzwerk
python -m http.server -d site 8000   # dann http://localhost:8000
```

## Einmalige Einrichtung auf GitHub

1. Settings → Pages → Source: **GitHub Actions**.
2. Kostenlosen FRED-API-Key holen (https://fred.stlouisfed.org/docs/api/api_key.html) und unter
   Settings → Secrets and variables → Actions als Secret `FRED_API_KEY` speichern.
   Ohne Key wird der CSV-Export versucht, den FRED aber für manche Cloud-Netze sperrt.
3. Actions → „Daten aktualisieren und Seite veröffentlichen“ → **Run workflow**.

## Methodik in Kürze

- **RS-Ratio** = 100 + z-Wert der (4 Wochen geglätteten) relativen Stärke ETF/Benchmark über 26 Wochen.
- **RS-Momentum** = 100 + z-Wert der wöchentlichen Veränderung des RS-Ratio über 26 Wochen.
  Offene Näherung, nicht die markengeschützte JdK-Originalformel.
- **Saisonalität** = Ø Monatsrendite minus Benchmark je Kalendermonat, bis 20 Jahre, laufender Monat ausgeschlossen.
- **Regime** = je Indikator Vergleich mit dem Wert vor 13 Wochen (grün/gelb/rot), Score = Anteil grün.

Keine Anlageberatung.
