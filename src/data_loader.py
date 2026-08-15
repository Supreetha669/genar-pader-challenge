"""
Loads the raw ICSR line-listing and produces two clean views:

- cases_df: one row per safetyreportid (case-level). Used for counts of
  cases (total, serious, by age/sex/country, by outcome-at-case-level, etc).
  For a case with multiple reaction rows, case-level "serious" flags are
  taken from the first row (they're duplicated per-row in the source data,
  not one flag per reaction), and reactions are aggregated into a list.

- reactions_df: one row per (safetyreportid, reaction). Used for anything
  reaction-level (top reactions, top serious reactions, reactions by SOC-
  equivalent PT, etc). This is basically the raw CSV filtered to the
  columns we trust.

Why this split matters: the starter guide flags 1,068 rows != 1,024 cases.
Mixing the two levels silently is the single easiest way to produce a
report with numbers that don't reconcile. Every downstream function must
declare which of the two it is counting.
"""
import pandas as pd

SERIOUS_FLAG_COLS = [
    "seriousnessdeath",
    "seriousnesslifethreatening",
    "seriousnesshospitalization",
    "seriousnessdisabling",
    "seriousnesscongenitalanomali",
    "seriousnessother",
]


def load_raw(path: str) -> pd.DataFrame:
    df = pd.read_excel(path) if path.endswith(".xlsx") else pd.read_csv(path)
    # normalize date columns to datetime for trend analysis
    df["receivedate_dt"] = pd.to_datetime(df["receivedate"], format="%Y%m%d", errors="coerce")
    return df


def build_case_level(df: pd.DataFrame) -> pd.DataFrame:
    """One row per safetyreportid. Reactions collapsed into a list column."""
    agg = {
        "primarysourcecountry": "first",
        "occurcountry": "first",
        "primarysource_reportercountry": "first",
        "receivedate_dt": "first",
        "serious": "first",
        "fulfillexpeditecriteria": "first",
        "patient_patientonsetage": "first",
        "patient_patientonsetageunit": "first",
        "patient_patientagegroup": "first",
        "patient_patientsex": "first",
        "primarysource_qualification": "first",
        # raw cells may themselves be comma-packed with multiple reactions
        # (see build_reaction_level docstring) — split before collecting
        "patient_reaction_reactionmeddrapt": lambda s: sorted(set(
            x.strip() for val in s.dropna() for x in str(val).split(",")
        )),
        "patient_reaction_reactionoutcome": lambda s: list(s.dropna().unique()),
    }
    for c in SERIOUS_FLAG_COLS:
        agg[c] = "first"

    cases = df.groupby("safetyreportid", as_index=False).agg(agg)
    cases = cases.rename(columns={
        "patient_reaction_reactionmeddrapt": "reactions",
        "patient_reaction_reactionoutcome": "outcomes",
    })
    return cases


def build_reaction_level(df: pd.DataFrame) -> pd.DataFrame:
    """One row per case+reaction.

    IMPORTANT: the source data packs multiple reactions into a single cell
    as a comma-separated string (e.g. "Chest pain,Anxiety,Panic attack"),
    with `patient_reaction_reactionoutcome` comma-packed in parallel
    (same position = same reaction's outcome). 681 of 1,068 rows are
    packed this way. Naively value_counts()-ing the raw column undercounts
    reactions and never separates per-reaction outcomes. This function
    explodes both columns in lockstep so each row here is exactly one
    reaction with its own outcome.
    """
    keep = [
        "safetyreportid", "serious", "fulfillexpeditecriteria",
        "patient_reaction_reactionmeddrapt", "patient_reaction_reactionoutcome",
        "patient_patientonsetage", "patient_patientsex",
        "occurcountry", "receivedate_dt",
    ] + SERIOUS_FLAG_COLS
    r = df[keep].copy()
    r = r.dropna(subset=["patient_reaction_reactionmeddrapt"])

    r["patient_reaction_reactionmeddrapt"] = r["patient_reaction_reactionmeddrapt"].astype(str).str.split(",")
    r["patient_reaction_reactionoutcome"] = r["patient_reaction_reactionoutcome"].astype(str).str.split(",")

    def pad_outcomes(row):
        reactions = row["patient_reaction_reactionmeddrapt"]
        outcomes = row["patient_reaction_reactionoutcome"]
        if len(outcomes) != len(reactions):
            # mismatched lengths (rare data quality issue): pad/truncate
            # with "unknown" rather than silently misaligning pairs
            outcomes = (outcomes + ["unknown"] * len(reactions))[: len(reactions)]
        return outcomes

    r["patient_reaction_reactionoutcome"] = r.apply(pad_outcomes, axis=1)

    r = r.explode(
        ["patient_reaction_reactionmeddrapt", "patient_reaction_reactionoutcome"]
    )
    r["patient_reaction_reactionmeddrapt"] = r["patient_reaction_reactionmeddrapt"].str.strip()
    r["patient_reaction_reactionoutcome"] = r["patient_reaction_reactionoutcome"].str.strip()
    r = r.reset_index(drop=True)
    return r


def load_all(path: str):
    raw = load_raw(path)
    cases = build_case_level(raw)
    reactions = build_reaction_level(raw)
    return raw, cases, reactions


if __name__ == "__main__":
    raw, cases, reactions = load_all("data_raw.xlsx")
    print("raw rows:", len(raw))
    print("cases:", len(cases))
    print("reaction rows:", len(reactions))
    assert cases["safetyreportid"].is_unique
