"""Conformed calendar dimension shared by every project."""

from __future__ import annotations

import pandas as pd


def build_calendar(start: str, end: str, fiscal_year_start_month: int = 1) -> pd.DataFrame:
    if not 1 <= fiscal_year_start_month <= 12:
        raise ValueError("fiscal_year_start_month must be 1..12")
    dates = pd.date_range(start, end, freq="D")
    df = pd.DataFrame({"date": dates})
    df["date_key"] = df["date"].dt.strftime("%Y%m%d").astype(int)
    df["year"] = df["date"].dt.year
    df["quarter"] = df["date"].dt.quarter
    df["month"] = df["date"].dt.month
    df["month_name"] = df["date"].dt.strftime("%b")
    df["year_month"] = df["date"].dt.strftime("%Y-%m")
    df["iso_week"] = df["date"].dt.isocalendar().week.astype(int)
    df["day_of_week"] = df["date"].dt.day_of_week  # Monday = 0
    df["is_weekend"] = df["day_of_week"] >= 5
    df["fiscal_month"] = (df["month"] - fiscal_year_start_month) % 12 + 1
    rolls_over = (df["month"] >= fiscal_year_start_month) & (fiscal_year_start_month > 1)
    df["fiscal_year"] = df["year"] + rolls_over.astype(int)
    return df
