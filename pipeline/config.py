"""Universum, Datenquellen und Parameter des Sektor-Wheels.

Tickers sind Yahoo-Finance-Symbole. Für Stooq wird das Symbol automatisch
umgesetzt (siehe fetch.stooq_symbol), z. B. XLK -> xlk.us, EXV3.DE -> exv3.de.
"""

# --- Parameter der Rotationsrechnung (RRG-Näherung) -------------------------
RS_SMOOTH = 4        # Wochen EMA-Glättung der relativen Stärke
Z_WINDOW = 26        # Wochen Fenster für die Normierung auf 100
TAIL_WEEKS = 12      # so viele Wochen Verlauf landen im JSON (Frontend zeigt 6)
PERF_WEEKS = 4       # Zeitraum der relativen Performance-Balken
SEASON_YEARS = 20    # max. Jahre für die Saisonalität
HISTORY_START = "2000-01-01"

# --- Regionen ---------------------------------------------------------------
# kind: "sektoren" -> Konjunkturuhr wird berechnet; "laender"/"anlageklassen" nicht.
REGIONS = {
    "usa": {
        "name": "USA",
        "kind": "sektoren",
        "benchmark": ("SPY", "S&P 500"),
        "items": [
            ("tech", "Tech", "XLK"),
            ("comm", "Kommunikation", "XLC"),
            ("discr", "Zykl. Konsum", "XLY"),
            ("fin", "Finanzen", "XLF"),
            ("ind", "Industrie", "XLI"),
            ("energy", "Energie", "XLE"),
            ("mat", "Grundstoffe", "XLB"),
            ("health", "Gesundheit", "XLV"),
            ("util", "Versorger", "XLU"),
            ("staples", "Basiskonsum", "XLP"),
            ("re", "Immobilien", "XLRE"),
        ],
    },
    "europa": {
        "name": "Europa",
        "kind": "sektoren",
        "benchmark": ("EXSA.DE", "STOXX Europe 600"),
        "items": [
            ("tech", "Tech", "EXV3.DE"),
            ("comm", "Telekom", "EXV2.DE"),
            ("discr", "Autos", "EXV5.DE"),
            ("fin", "Banken", "EXV1.DE"),
            ("ins", "Versicherungen", "EXH5.DE"),
            ("ind", "Industrie", "EXH4.DE"),
            ("energy", "Öl & Gas", "EXH1.DE"),
            ("mat", "Grundstoffe", "EXV6.DE"),
            ("health", "Gesundheit", "EXV4.DE"),
            ("util", "Versorger", "EXH9.DE"),
            ("staples", "Nahrungsmittel", "EXH3.DE"),
            ("re", "Immobilien", "EXI5.DE"),
        ],
    },
    "em": {
        "name": "Emerging Markets",
        "kind": "laender",
        "benchmark": ("EEM", "MSCI Emerging Markets"),
        "items": [
            ("cn", "China", "MCHI"),
            ("tw", "Taiwan", "EWT"),
            ("kr", "Südkorea", "EWY"),
            ("in", "Indien", "INDA"),
            ("br", "Brasilien", "EWZ"),
            ("mx", "Mexiko", "EWW"),
            ("za", "Südafrika", "EZA"),
            ("id", "Indonesien", "EIDO"),
            ("sa", "Saudi-Arabien", "KSA"),
        ],
    },
}

CROSS = {
    "name": "Regionen und Anlageklassen",
    "kind": "anlageklassen",
    "benchmark": ("ACWI", "MSCI All Country World"),
    "items": [
        ("usa", "USA", "SPY"),
        ("eu", "Europa", "VGK"),
        ("em", "EM", "EEM"),
        ("jp", "Japan", "EWJ"),
        ("bonds", "Staatsanleihen", "IEF"),
        ("gold", "Gold", "GLD"),
        ("cmdty", "Rohstoffe", "DBC"),
        ("cash", "USD-Cash", "BIL"),
    ],
}

# Konjunkturuhr: welche Sektor-Keys typischerweise in welcher Phase führen.
CLOCK_PHASES = [
    ("Früher Aufschwung", ["fin", "discr", "re"]),
    ("Mittlerer Aufschwung", ["tech", "ind", "comm"]),
    ("Später Aufschwung", ["energy", "mat"]),
    ("Abschwung", ["util", "health", "staples"]),
]

# --- Liquiditäts- und Makroreihen von FRED ----------------------------------
# good: "up" oder "down" = welche Richtung über 13 Wochen Risk-on bedeutet.
# tol: Änderung, unter der das Signal gelb (seitwärts) bleibt.
FRED_SERIES = {
    "WALCL": "Fed-Bilanzsumme (Mio. USD)",
    "WTREGEN": "Treasury General Account (Mio. USD)",
    "RRPONTSYD": "Reverse Repo (Mrd. USD)",
    "DTWEXBGS": "US-Dollar breit (Index)",
    "DFII10": "Realzins 10J (%)",
    "T10Y2Y": "Zinskurve 10J-2J (%-Pkt.)",
    "BAMLH0A0HYM2": "US-Hochzinsspread (%)",
    "BAMLHE00EHYIOAS": "Euro-Hochzinsspread (%)",
    "BAMLEMCBPIOAS": "EM-Unternehmensanleihen-Spread (%)",
    "ECBASSETSW": "EZB-Bilanzsumme (Mio. EUR)",
    "VIXCLS": "VIX",
}

# Indikatoren je Region: (Anzeigename, Reihe, gute Richtung, Toleranz, Einheit)
# Reihe "NETLIQ" wird aus WALCL - TGA - RRP berechnet (Mrd. USD).
REGIME = {
    "usa": [
        ("Fed-Nettoliquidität", "NETLIQ", "up", 50, "Mrd. USD"),
        ("US-Dollar (breit)", "DTWEXBGS", "down", 1.0, "Index"),
        ("Realzins 10J", "DFII10", "down", 0.15, "%"),
        ("Hochzinsspread", "BAMLH0A0HYM2", "down", 0.25, "%"),
        ("Zinskurve 10J/2J", "T10Y2Y", "up", 0.15, "%-Pkt."),
        ("Volatilität (VIX)", "VIXCLS", "down", 2.0, ""),
    ],
    "europa": [
        ("EZB-Bilanz", "ECBASSETSW", "up", 20000, "Mio. EUR"),
        ("Fed-Nettoliquidität", "NETLIQ", "up", 50, "Mrd. USD"),
        ("Euro-Hochzinsspread", "BAMLHE00EHYIOAS", "down", 0.25, "%"),
        ("US-Dollar (breit)", "DTWEXBGS", "down", 1.0, "Index"),
        ("Volatilität (VIX)", "VIXCLS", "down", 2.0, ""),
    ],
    "em": [
        ("US-Dollar (breit)", "DTWEXBGS", "down", 1.0, "Index"),
        ("Fed-Nettoliquidität", "NETLIQ", "up", 50, "Mrd. USD"),
        ("EM-Anleihespread", "BAMLEMCBPIOAS", "down", 0.25, "%"),
        ("Realzins 10J", "DFII10", "down", 0.15, "%"),
        ("Volatilität (VIX)", "VIXCLS", "down", 2.0, ""),
    ],
}
REGIME_LOOKBACK_WEEKS = 13
