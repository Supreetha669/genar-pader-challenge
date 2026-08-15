"""
Turns the full analysis dict into small, section-scoped "evidence packets."

This is the actual grounding mechanism: the LLM never sees the raw
dataframe, never sees the full analysis dict, and never sees other
sections' data. It only sees exactly the JSON packet built here for the
section it's writing. If a number isn't in the packet, the model has no
way to mention it (short of hallucinating, which the prompt explicitly
forbids and which a reviewer can catch since every packet is logged).
"""
import json


def packet_reporting_period(product_meta: dict, results: dict) -> dict:
    return {
        "product": product_meta,
        "reporting_period_start": results["case_summary"]["reporting_period_start"],
        "reporting_period_end": results["case_summary"]["reporting_period_end"],
    }


def packet_narrative_summary(results: dict) -> dict:
    return {
        "case_summary": results["case_summary"],
        "top_reactions": results["top_reactions"][:5],
        "outcome_breakdown": results["outcome_breakdown"],
        "alert_15day": results["alert_15day"],
    }


def packet_case_summary_analysis(results: dict) -> dict:
    return {
        "case_summary": results["case_summary"],
        "age_breakdown": results["age_breakdown"],
        "sex_breakdown": results["sex_breakdown"],
        "country_breakdown": results["country_breakdown"],
        "seriousness_criteria": results["seriousness_criteria"],
    }


def packet_reaction_analysis(results: dict) -> dict:
    return {
        "top_reactions": results["top_reactions"],
        "top_serious_reactions": results["top_serious_reactions"],
        "note": "No System Organ Class field exists in the source data; "
                "analysis is at the Preferred Term level only.",
    }


def packet_serious_alerts(results: dict) -> dict:
    return {
        "alert_15day": results["alert_15day"],
        "top_serious_reactions": results["top_serious_reactions"][:10],
    }


def packet_trends(results: dict) -> dict:
    return {
        "monthly_trend": results["monthly_trend"],
    }


def packet_history_of_actions() -> dict:
    return {
        "actions_supplied": False,
        "note": "No history-of-actions data was supplied for this exercise.",
    }


def packet_case_index(results: dict, limit=50) -> dict:
    return {
        "total_cases": len(results["case_index"]),
        "sample_shown": min(limit, len(results["case_index"])),
        "cases": results["case_index"][:limit],
    }


def build_all_packets(product_meta: dict, results: dict) -> dict:
    return {
        "reporting_period": packet_reporting_period(product_meta, results),
        "narrative_summary": packet_narrative_summary(results),
        "case_summary_analysis": packet_case_summary_analysis(results),
        "reaction_analysis": packet_reaction_analysis(results),
        "serious_alerts": packet_serious_alerts(results),
        "trends": packet_trends(results),
        "history_of_actions": packet_history_of_actions(),
        "case_index": packet_case_index(results),
    }


if __name__ == "__main__":
    from data_loader import load_all
    from analysis import run_all

    _, cases, reactions = load_all("../data_raw.xlsx")
    results = run_all(cases, reactions)
    product_meta = {
        "product": "Bisoprolol",
        "application_number": "B-1",
        "client": "Dev Pharma Client",
    }
    packets = build_all_packets(product_meta, results)
    for name, p in packets.items():
        print(f"--- {name} ---")
        print(json.dumps(p, indent=2, default=str)[:400])
        print()
