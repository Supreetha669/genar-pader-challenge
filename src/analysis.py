"""
Pure-Python, no-LLM analysis. Every function returns plain dicts/lists of
numbers with no interpretation attached — that's the model's job later,
and only over these exact numbers.

Design rule: functions here must be independently unit-testable and their
outputs must be JSON-serializable, since they become the "evidence packets"
handed to the LLM verbatim.
"""
import pandas as pd
from data_loader import SERIOUS_FLAG_COLS


def case_summary(cases: pd.DataFrame) -> dict:
    total = len(cases)
    serious = int((cases["serious"] == "serious").sum())
    non_serious = total - serious
    return {
        "total_cases": total,
        "serious_cases": serious,
        "serious_pct": round(100 * serious / total, 1) if total else 0,
        "non_serious_cases": non_serious,
        "non_serious_pct": round(100 * non_serious / total, 1) if total else 0,
        "reporting_period_start": str(cases["receivedate_dt"].min().date()),
        "reporting_period_end": str(cases["receivedate_dt"].max().date()),
    }


def seriousness_criteria_breakdown(cases: pd.DataFrame) -> dict:
    """Not mutually exclusive — a case can meet more than one criterion."""
    out = {}
    for col in SERIOUS_FLAG_COLS:
        out[col] = int((cases[col] == "yes").sum())
    return out


def _bucket_age(age):
    if pd.isna(age):
        return "Unknown"
    age = float(age)
    if age < 18:
        return "0-17"
    if age < 45:
        return "18-44"
    if age < 65:
        return "45-64"
    if age < 75:
        return "65-74"
    return "75+"


def age_breakdown(cases: pd.DataFrame) -> dict:
    c = cases.copy()
    c["age_bucket"] = c["patient_patientonsetage"].apply(_bucket_age)
    counts = c["age_bucket"].value_counts().to_dict()
    order = ["0-17", "18-44", "45-64", "65-74", "75+", "Unknown"]
    return {k: int(counts.get(k, 0)) for k in order}


def sex_breakdown(cases: pd.DataFrame) -> dict:
    c = cases["patient_patientsex"].fillna("Unknown").str.title()
    return c.value_counts().to_dict()


def country_breakdown(cases: pd.DataFrame, top_n=10) -> dict:
    """Uses occurcountry per the guide's recommendation; documents the choice."""
    c = cases["occurcountry"].fillna("Unknown").str.title()
    return c.value_counts().head(top_n).to_dict()


def top_reactions(reactions: pd.DataFrame, top_n=15) -> list:
    """Reaction-level counts (a case with 2 reactions counts once per reaction)."""
    counts = reactions["patient_reaction_reactionmeddrapt"].value_counts().head(top_n)
    return [{"reaction": k, "count": int(v)} for k, v in counts.items()]


def top_serious_reactions(reactions: pd.DataFrame, top_n=15) -> list:
    serious = reactions[reactions["serious"] == "serious"]
    counts = serious["patient_reaction_reactionmeddrapt"].value_counts().head(top_n)
    return [{"reaction": k, "count": int(v)} for k, v in counts.items()]


def outcome_breakdown(reactions: pd.DataFrame) -> dict:
    c = reactions["patient_reaction_reactionoutcome"].fillna("Unknown")
    return c.value_counts().to_dict()


def monthly_trend(cases: pd.DataFrame) -> list:
    c = cases.dropna(subset=["receivedate_dt"]).copy()
    c["month"] = c["receivedate_dt"].dt.to_period("M").astype(str)
    counts = c.groupby("month").size().sort_index()
    return [{"month": m, "cases": int(n)} for m, n in counts.items()]


def alert_15day_summary(cases: pd.DataFrame) -> dict:
    """Serious + fulfillexpeditecriteria == cases requiring 15-day alert reporting."""
    alerts = cases[
        (cases["serious"] == "serious")
        & (cases["fulfillexpeditecriteria"] == "yes")
    ]
    fatal = int((alerts["seriousnessdeath"] == "yes").sum())
    non_fatal = len(alerts) - fatal
    return {
        "total_alert_cases": len(alerts),
        "fatal": fatal,
        "non_fatal": non_fatal,
    }


def case_index(cases: pd.DataFrame, limit=None) -> list:
    """Row-level listing for traceability, per starter guide section 8."""
    c = cases.copy()
    c["primary_reaction"] = c["reactions"].apply(lambda r: r[0] if r else None)
    cols = c[[
        "safetyreportid", "primary_reaction", "serious",
        "receivedate_dt", "occurcountry",
    ]].rename(columns={
        "safetyreportid": "case_id",
        "receivedate_dt": "received",
        "occurcountry": "country",
    })
    cols["received"] = cols["received"].dt.strftime("%Y-%m-%d")
    if limit:
        cols = cols.head(limit)
    return cols.to_dict(orient="records")


def run_all(cases: pd.DataFrame, reactions: pd.DataFrame) -> dict:
    """Single entry point: everything the report generator needs, precomputed."""
    return {
        "case_summary": case_summary(cases),
        "seriousness_criteria": seriousness_criteria_breakdown(cases),
        "age_breakdown": age_breakdown(cases),
        "sex_breakdown": sex_breakdown(cases),
        "country_breakdown": country_breakdown(cases),
        "top_reactions": top_reactions(reactions),
        "top_serious_reactions": top_serious_reactions(reactions),
        "outcome_breakdown": outcome_breakdown(reactions),
        "monthly_trend": monthly_trend(cases),
        "alert_15day": alert_15day_summary(cases),
        "case_index": case_index(cases),  # full listing; report generator can slice
    }


if __name__ == "__main__":
    import json
    import os
    from data_loader import load_all
    data_path = os.path.join(os.path.dirname(__file__), "..", "data_raw.xlsx")
    _, cases, reactions = load_all(data_path)
    results = run_all(cases, reactions)
    print(json.dumps(
        {k: v for k, v in results.items() if k != "case_index"},
        indent=2, default=str
    ))
    print(f"\ncase_index has {len(results['case_index'])} rows (omitted above for brevity)")
