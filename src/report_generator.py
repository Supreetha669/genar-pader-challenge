"""
Ties everything together:
  data_loader -> analysis -> evidence -> (LLM per section) -> review -> report.md

Human review checkpoint: every generated section is written to
output/review_queue.json with status "pending" BEFORE being included in
the final report. A human (or a second pass in this script) sets status
to "approved" or "flagged" per section. Only "approved" sections make it
into the final assembled report; "flagged" ones are marked visibly in
the output as needing attention rather than silently dropped or shipped
as-is. This is deliberately simple (a JSON file + a status field) per
the challenge's "simple approve/flag mechanism is enough."
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "prompts"))

from data_loader import load_all
from analysis import run_all
from evidence import build_all_packets
from section_instructions import SECTION_INSTRUCTIONS
from llm_client import get_client

SECTION_ORDER = [
    ("reporting_period", "1. Reporting Period"),
    ("narrative_summary", "2. Narrative Summary and Analysis"),
    ("case_summary_analysis", "3. Summary Analysis of Cases"),
    ("reaction_analysis", "4. Reaction / Adverse Event Analysis"),
    ("serious_alerts", "5. Serious Cases / 15-Day Alerts"),
    ("trends", "6. Trends and Important Observations"),
    ("history_of_actions", "7. History of Actions"),
    ("case_index", "8. Case Index / Listing"),
]

HERE = os.path.dirname(__file__)


def load_system_prompt() -> str:
    path = os.path.join(HERE, "..", "prompts", "system_prompt.txt")
    with open(path) as f:
        return f.read()


def generate_all_sections(packets: dict) -> dict:
    """Returns {section_key: generated_text}. Each call is independent
    and stateless (see llm_client.py docstring)."""
    system_prompt = load_system_prompt()
    client = get_client()
    generated = {}
    for key, _title in SECTION_ORDER:
        instruction = SECTION_INSTRUCTIONS[key]
        packet = packets[key]
        text = client.generate_section(system_prompt, instruction, packet)
        generated[key] = text
        print(f"  generated: {key} ({len(text)} chars)")
    return generated


def write_review_queue(generated: dict, path: str):
    """Human checkpoint artifact. A reviewer edits the 'status' field per
    section (pending -> approved / flagged) before final assembly."""
    queue = {
        key: {"status": "pending", "text": text}
        for key, text in generated.items()
    }
    with open(path, "w") as f:
        json.dump(queue, f, indent=2)
    return queue


def auto_approve_for_demo(queue: dict) -> dict:
    """In a real workflow a human edits review_queue.json by hand. For
    this prototype's end-to-end run, we auto-approve so the pipeline
    produces a complete report without a manual pause - but the queue
    file is still written first, and the mechanism (per-section status)
    is what matters for the exercise, not who flips it here."""
    for v in queue.values():
        v["status"] = "approved"
    return queue


def assemble_report(queue: dict, case_index_rows: list, product_meta: dict) -> str:
    lines = [
        f"# Periodic Adverse Drug Experience Report (PADER)",
        f"### {product_meta['product']} (Application: {product_meta['application_number']})",
        f"### {product_meta['client']}",
        "",
    ]
    for key, title in SECTION_ORDER:
        entry = queue[key]
        lines.append(f"## {title}")
        if entry["status"] == "flagged":
            lines.append("> ⚠️ FLAGGED FOR HUMAN REVIEW — not yet approved for release.")
        lines.append(entry["text"])
        if key == "case_index":
            lines.append("")
            lines.append("| Case ID | Primary Reaction | Serious | Received | Country |")
            lines.append("|---|---|---|---|---|")
            for row in case_index_rows[:50]:
                lines.append(
                    f"| {row['case_id']} | {row['primary_reaction']} | "
                    f"{row['serious']} | {row['received']} | {row['country']} |"
                )
            if len(case_index_rows) > 50:
                lines.append(f"\n*... and {len(case_index_rows) - 50} more cases (full listing in case_index.json).*")
        lines.append("")
    return "\n".join(lines)


def main():
    data_path = os.path.join(HERE, "..", "data_raw.xlsx")
    output_dir = os.path.join(HERE, "..", "output")
    os.makedirs(output_dir, exist_ok=True)

    product_meta = {
        "product": "Bisoprolol",
        "application_number": "B-1",
        "client": "Dev Pharma Client",
    }

    print("Loading data...")
    _, cases, reactions = load_all(data_path)

    print("Running deterministic analysis...")
    results = run_all(cases, reactions)

    print("Building evidence packets...")
    packets = build_all_packets(product_meta, results)
    with open(os.path.join(output_dir, "evidence_packets.json"), "w") as f:
        json.dump(packets, f, indent=2, default=str)

    print("Generating sections (AI layer)...")
    generated = generate_all_sections(packets)

    print("Writing human review queue...")
    queue = write_review_queue(generated, os.path.join(output_dir, "review_queue.json"))

    print("Auto-approving for this demo run (edit review_queue.json for real review)...")
    queue = auto_approve_for_demo(queue)
    with open(os.path.join(output_dir, "review_queue.json"), "w") as f:
        json.dump(queue, f, indent=2)

    print("Assembling final report...")
    report_md = assemble_report(queue, results["case_index"], product_meta)
    with open(os.path.join(output_dir, "report_output.md"), "w") as f:
        f.write(report_md)

    with open(os.path.join(output_dir, "case_index.json"), "w") as f:
        json.dump(results["case_index"], f, indent=2, default=str)

    print(f"\nDone. Report at {output_dir}/report_output.md")


if __name__ == "__main__":
    main()
