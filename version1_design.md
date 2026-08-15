# Version 1 — Design Doc (not implemented)

## The question Version 0 doesn't yet answer
"If we ask for PSUR, PBRER, DSUR, CSR next — different sections, different
required data, different analyses — how much of this survives unmodified?"

Today: `report_generator.py::SECTION_ORDER` and `section_instructions.py`
hardcode PADER's eight sections. Adding a report type means editing code,
not configuration. That's the gap.

## What would change

**1. Report type becomes config, not code.**
A `report_types/pader.yaml` (and future `psur.yaml`, etc.) would declare:
```yaml
name: PADER
sections:
  - key: narrative_summary
    title: "Narrative Summary and Analysis"
    analyses_required: [case_summary, top_reactions, outcome_breakdown, alert_15day]
    instruction: "Cover total cases, serious split, top reactions..."
```
`report_generator.py` becomes a loop over this config instead of the
hardcoded `SECTION_ORDER` list. Same code, different report types.

**2. Analyses become a registry, not a fixed pipeline.**
`analysis.py`'s functions (`case_summary`, `top_reactions`, etc.) are
already independent and side-effect-free — that part survives as-is. What's
missing is a lookup: `{"case_summary": case_summary_fn, ...}` so a section
config can request analyses by name instead of `evidence.py` hardcoding
which functions feed which packet. PSUR and PBRER would reuse most of the
same registry entries; a CSR might add a few new ones (e.g. per-study
breakdowns) without touching existing ones.

**3. Evidence packets become declarative slices.**
`evidence.py`'s `packet_*` functions currently hand-pick dict keys per
section. With a registry, a section config's `analyses_required` list *is*
the packet spec — no per-report-type Python function needed at all.

**4. Prompts stay split the same way, just multiplied.**
`system_prompt.txt` (grounding/tone rules) is genuinely report-type-agnostic
already. `section_instructions.py` would move from a flat dict into the
per-report-type YAML shown above — still one short instruction per section,
just no longer Python-hardcoded.

**5. What doesn't change at all:**
`data_loader.py` (case/reaction-level dedup is a dataset property, not a
report-type property), `llm_client.py` (provider-agnostic already), and the
review-queue mechanism (status field per section is report-type-agnostic).

## Net estimate
Of the ~5 files in `src/`, 2 (`data_loader.py`, `llm_client.py`) survive
untouched. `analysis.py`'s existing functions survive as registry entries.
`evidence.py` and the section-instruction logic in `report_generator.py`
are what actually need restructuring — from hardcoded per-section Python
into config-driven lookups. That's a real refactor, but a contained one:
the packet-boundary and human-review architecture (the parts that matter
most for correctness) don't need to change shape at all.

## Also worth doing, not just for new report types
- **Evidence tracing** — tag each sentence in generated output with the
  packet key(s) it drew from (model self-reports this in a structured
  output alongside the prose), so a reviewer can click a claim and see its
  source number directly, rather than eyeballing the packet file.
- **Versioning** — stamp each `report_output.md` with the dataset hash,
  analysis code version, prompt file hash, and model ID that produced it,
  so a report is reproducible and diffable against a re-run.
