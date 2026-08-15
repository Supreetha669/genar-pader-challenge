"""
One short, section-specific instruction per report section. These get
concatenated with the shared system prompt (prompts/system_prompt.txt)
and the section's evidence packet (from evidence.py) to form the full
prompt sent to the model.

Kept deliberately short: the system prompt carries the rules that apply
everywhere (grounding, tone, no invented facts); these carry only what's
different about this particular section. This is the "system instruction
vs. assembled-per-call" split called for in the challenge brief.
"""

SECTION_INSTRUCTIONS = {
    "reporting_period": (
        "Write the report header context: identify the product, application "
        "number, client, and the exact reporting period (start to end date) "
        "from the packet. Two to three sentences."
    ),
    "narrative_summary": (
        "Write the Narrative Summary and Analysis section. Cover: total "
        "cases and the serious/non-serious split, the top reactions, the "
        "outcome distribution, and the 15-day alert case count. This is "
        "the main analytical overview — synthesize, don't just list."
    ),
    "case_summary_analysis": (
        "Write the Summary Analysis of Cases section. Cover case volume, "
        "and patient characteristics: age group distribution, sex "
        "distribution, and the countries with the most reports. Note which "
        "seriousness criteria were most common (criteria are not mutually "
        "exclusive — a case can meet more than one)."
    ),
    "reaction_analysis": (
        "Write the Reaction/Adverse Event Analysis section. Present the "
        "most frequently reported reactions and the most frequently "
        "reported serious reactions as a short table or list. Note "
        "explicitly, using the packet's note, that no System Organ Class "
        "grouping is available in the source data."
    ),
    "serious_alerts": (
        "Write the Serious Cases / 15-Day Alerts section. State the total "
        "number of cases meeting expedited/15-day alert criteria, the "
        "fatal vs non-fatal split, and note the top serious reactions "
        "among them."
    ),
    "trends": (
        "Write the Trends and Important Observations section. Describe the "
        "month-by-month case volume from the packet. Point out increases, "
        "decreases, or notable months as observations only — per the "
        "rules, do not call any pattern a confirmed safety signal."
    ),
    "history_of_actions": (
        "Write the History of Actions section. The packet indicates "
        "whether any safety-related action data was supplied. If not "
        "supplied, state that explicitly and do not speculate about what "
        "actions might have occurred."
    ),
    "case_index": (
        "Write a short introduction (2-3 sentences) to the Case Index / "
        "Listing section, stating the total number of cases and that a "
        "sample is shown below with case ID, primary reaction, "
        "seriousness, received date, and country. Do not attempt to "
        "list every case in prose — the table itself (rendered separately "
        "by the caller) carries the full listing."
    ),
}
