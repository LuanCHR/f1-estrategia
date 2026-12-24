"""Textos de tempo no estilo da tabela de resultados e código de país para a bandeira."""

from __future__ import annotations

import pandas as pd

SPRINT_POINTS = [8, 7, 6, 5, 4, 3, 2, 1]
RACE_POINTS = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]

# nome do país (como a OpenF1 escreve) -> código ISO de duas letras, o mesmo das bandeiras da pasta
COUNTRY_ISO2 = {
    "australia": "au", "austria": "at", "azerbaijan": "az", "bahrain": "bh", "belgium": "be", "brazil": "br",
    "canada": "ca", "china": "cn", "france": "fr", "germany": "de", "hungary": "hu", "italy": "it",
    "japan": "jp", "mexico": "mx", "monaco": "mc", "netherlands": "nl", "portugal": "pt", "qatar": "qa",
    "russia": "ru", "saudi arabia": "sa", "singapore": "sg", "spain": "es", "turkey": "tr", "türkiye": "tr",
    "united arab emirates": "ae", "uae": "ae", "united kingdom": "gb", "great britain": "gb", "uk": "gb",
    "united states": "us", "usa": "us", "united states of america": "us", "south korea": "kr", "korea": "kr",
    "malaysia": "my", "india": "in", "south africa": "za", "argentina": "ar",
}
ISO3_TO_ISO2 = {
    "AUS": "au", "AUT": "at", "AZE": "az", "BRN": "bh", "BHR": "bh", "BEL": "be", "BRA": "br", "CAN": "ca",
    "CHN": "cn", "FRA": "fr", "GER": "de", "DEU": "de", "HUN": "hu", "ITA": "it", "JPN": "jp", "MEX": "mx",
    "MON": "mc", "MCO": "mc", "NED": "nl", "NLD": "nl", "POR": "pt", "PRT": "pt", "QAT": "qa", "RUS": "ru",
    "KSA": "sa", "SAU": "sa", "SGP": "sg", "SIN": "sg", "ESP": "es", "TUR": "tr", "UAE": "ae", "ARE": "ae",
    "GBR": "gb", "USA": "us", "KOR": "kr", "MAS": "my", "MYS": "my", "IND": "in", "RSA": "za", "ZAF": "za",
    "ARG": "ar",
}


def flag_code(country: str | None, iso3: str | None = None) -> str | None:
    """Código de duas letras da bandeira, a partir do nome do país ou do código de três letras."""
    if country and str(country).strip().lower() in COUNTRY_ISO2:
        return COUNTRY_ISO2[str(country).strip().lower()]
    if iso3 and str(iso3).strip().upper() in ISO3_TO_ISO2:
        return ISO3_TO_ISO2[str(iso3).strip().upper()]
    return None


def race_time(seconds: float) -> str:
    """Tempo total do vencedor: H:MM:SS.mmm."""
    total_ms = round(float(seconds) * 1000)
    hours, rest = divmod(total_ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    return f"{hours}:{minutes:02d}:{rest / 1000:06.3f}"


def gap_text(gap) -> str:
    """Diferença para o líder: '+6.271s'. Textos como '+1 LAP' ficam como vieram."""
    if gap is None or (not isinstance(gap, str) and pd.isna(gap)):
        return ""
    if isinstance(gap, str):
        text = gap.strip()
        try:
            return f"+{float(text.lstrip('+')):.3f}s"
        except ValueError:
            return text
    return f"+{float(gap):.3f}s"


# nacionalidade dos pilotos, pela sigla de três letras (lista feita por mim; pilotos fora dela ficam sem bandeira)
DRIVER_FLAG = {
    "VER": "nl", "HAM": "gb", "NOR": "gb", "RUS": "gb", "BEA": "gb", "LIN": "gb", "PIA": "au", "DOO": "au",
    "LEC": "mc", "ANT": "it", "ALO": "es", "SAI": "es", "ALB": "th", "GAS": "fr", "OCO": "fr", "HAD": "fr",
    "STR": "ca", "LAW": "nz", "HUL": "de", "BOR": "br", "COL": "ar", "PER": "mx", "BOT": "fi", "TSU": "jp",
    "ZHO": "cn", "MAG": "dk", "SAR": "us", "RIC": "au", "VET": "de", "RAI": "fi", "MSC": "de", "DEV": "nl",
}
