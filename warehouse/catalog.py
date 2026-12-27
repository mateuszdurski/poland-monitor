"""Odczyt i walidacja słowników CSV z katalogu config/."""
import json
from pathlib import Path

import pandas as pd

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"
JSON_COLUMNS = ["filters", "filters_y", "regional_filters"]
TIME_LEVELS = {"M": "M;Q;Y", "Q": "Q;Y", "Y": "Y"}
GEO_LEVELS = {"UE", "kraj", "PL", "woj"}


def read_config(name: str) -> pd.DataFrame:
    """Wszystko jako tekst (TERYT i BDL mają wiodące zera); puste pole = brak."""
    df = pd.read_csv(CONFIG_DIR / f"{name}.csv", dtype=str, encoding="utf-8-sig",
                     keep_default_na=False, na_values=[""])
    return df.astype(object).where(df.notna(), None)


def validate_indicators(df: pd.DataFrame) -> list[str]:
    """Zwraca listę błędów katalogu; pusta lista oznacza poprawny katalog."""
    errors = []
    for dup in df.loc[df["indicator_id"].duplicated(), "indicator_id"]:
        errors.append(f"{dup}: powtórzone indicator_id")
    for r in df.to_dict("records"):
        iid = r["indicator_id"]
        for col in JSON_COLUMNS:
            if r[col] is None:
                continue
            try:
                json.loads(r[col])
            except json.JSONDecodeError:
                errors.append(f"{iid}: niepoprawny JSON w {col}")
        if r["filters"] is None:
            errors.append(f"{iid}: brak filters")
        if r["time_levels"] != TIME_LEVELS.get(r["native_freq"]):
            errors.append(f"{iid}: time_levels niezgodne z native_freq")
        levels = set((r["geo_levels"] or "").split(";"))
        if not levels <= GEO_LEVELS:
            errors.append(f"{iid}: nieznane geo_levels {r['geo_levels']}")
        has_region = all(r[c] for c in ("regional_source", "regional_dataset", "regional_filters"))
        if ("woj" in levels) != has_region:
            errors.append(f"{iid}: geo_levels 'woj' niezgodne z kolumnami regional_*")
    return errors
