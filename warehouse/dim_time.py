"""Generator dim_time: okresy D, M, Q, Y."""
import pandas as pd

START_YEAR = 2000  # zatwierdzone okno historii
END_YEAR = 2035    # stała, żeby wynik nie zależał od daty uruchomienia

MONTHS_PL = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec",
             "sierpień", "wrzesień", "październik", "listopad", "grudzień"]
ROMAN = ["I", "II", "III", "IV"]
COLUMNS = ["time_id", "grain", "date_start", "date_end", "year", "quarter", "month",
           "month_id", "quarter_id", "year_id", "label_pl"]


def _row(grain: str, period: pd.Period) -> dict:
    start = period.start_time.date()
    y, m = start.year, start.month
    q = (m - 1) // 3 + 1
    month_id = f"{y}-{m:02d}" if grain in ("D", "M") else None
    quarter_id = f"{y}-Q{q}" if grain != "Y" else None
    time_id, label = {
        "D": (start.isoformat(), start.strftime("%d.%m.%Y")),
        "M": (month_id, f"{MONTHS_PL[m - 1]} {y}"),
        "Q": (quarter_id, f"{ROMAN[q - 1]} kw. {y}"),
        "Y": (str(y), str(y)),
    }[grain]
    return {
        "time_id": time_id, "grain": grain,
        "date_start": start, "date_end": period.end_time.date(),
        "year": y,
        "quarter": q if grain != "Y" else None,
        "month": m if grain in ("D", "M") else None,
        "month_id": month_id, "quarter_id": quarter_id, "year_id": str(y),
        "label_pl": label,
    }


def build_dim_time(start_year: int = START_YEAR, end_year: int = END_YEAR) -> pd.DataFrame:
    rows = []
    for grain in ("D", "M", "Q", "Y"):
        periods = pd.period_range(f"{start_year}-01-01", f"{end_year}-12-31", freq=grain)
        rows += [_row(grain, p) for p in periods]
    df = pd.DataFrame(rows, columns=COLUMNS)
    return df.astype({"quarter": "Int64", "month": "Int64"})
