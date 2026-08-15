# Bisoprolol PADER Generator — Version 0

> **Note on this submission:** Generation was run in template-fallback mode
> (no Anthropic API credit available at submission time). Each section in
> `output/report_output.md` shows the raw evidence packet instead of
> AI-written prose. The AI-generation code path (`llm_client.py::AnthropicClient`)
> is fully implemented and tested end-to-end against the Anthropic API — it
> only needs a funded API key to produce final prose. All prompts and the
> grounding architecture (the parts actually being evaluated) are unaffected.

A prototype that turns a raw ICSR line-listing into a structured, evidence-grounded
PADER-style report. Deterministic Python computes every number; an LLM writes prose
over those numbers, never over the raw data.

## How to run it

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...   # optional — falls back to a template mode without it
python src/report_generator.py
```

Output lands in `output/`:
- `evidence_packets.json` — exactly what each section's LLM call saw
- `review_queue.json` — generated text per section + a human-editable `status` field
- `report_output.md` — the assembled report
- `case_index.json` — the full case-level listing

Without an API key, the fallback client prints the raw evidence packet instead of
generated prose per section, so the full pipeline (load → analyze → evidence →
"generation" → review → assemble) still runs and is inspectable end to end.

## Architecture

See `architecture.md` for the diagram. In short:

```
data_raw.xlsx
   │
   ▼
data_loader.py      — dedupe to case-level; explode comma-packed multi-reaction
   │                   cells into one row per (case, reaction). Pure pandas.
   ▼
analysis.py          — every number in the report: counts, breakdowns, top
   │                   reactions, trend, 15-day alert tabulation. Pure Python,
   │                   fully unit-testable, no LLM involved.
   ▼
evidence.py           — slices analysis results into small, section-scoped
   │                    JSON packets. This is the grounding boundary.
   ▼
llm_client.py          — one call per section: system_prompt.txt (fixed rules)
  + section_instructions.py (per-section ask) + that section's packet only.
   │
   ▼
report_generator.py — writes each section to review_queue.json (status:
   │                   pending) BEFORE assembly, then assembles approved
   │                   sections into report_output.md.
   ▼
report_output.md
```

## Where AI is used vs. deterministic code, and why

**Deterministic (Python/pandas), never the LLM:**
- Case deduplication (1,068 rows → 1,024 unique cases)
- All counts: total/serious/non-serious, age/sex/country breakdowns,
  top reactions, top serious reactions, outcome distribution, monthly trend,
  15-day alert tabulation

Why: these are exact arithmetic over structured columns. An LLM asked to
"count the reactions" will occasionally miscount, especially over 3,600+
reaction-level rows — and even when right, its answer isn't independently
verifiable the way a `groupby().value_counts()` call is. There's no reason to
spend a model call (or risk an error) on something `pandas` does exactly and
reproducibly.

**LLM (Claude), one call per section:**
- Turning a small JSON packet of pre-computed numbers into readable,
  regulatory-toned prose
- Deciding *how* to phrase an observation ("the most frequently reported
  reaction was X") without turning it into a claim the data doesn't support

Why: this is a language-shaping task, not a computation task. The model's job
here is closer to "interpret and phrase this packet" than "figure out the
numbers" — which is the split the challenge brief explicitly points at.

## Grounding: how do we know a sentence is backed by the data?

Three layers, each closing off a different failure mode:

1. **Packet scoping** — each section's LLM call receives only that section's
   evidence packet (`evidence.py`), never the raw CSV and never other
   sections' data. A hallucinated country or reaction name has nothing to
   attach to; the model wasn't given raw material to invent from.
2. **System prompt rules** (`prompts/system_prompt.txt`) — explicit
   instruction to use only packet contents, distinguish observation from
   interpretation, and never turn a pattern into a safety conclusion.
3. **Logged packets** — `evidence_packets.json` is written to disk before any
   generation happens, so a reviewer can diff any sentence in the final
   report against the exact JSON that produced it. This is manual in
   Version 0; Version 1 discusses making it clickable (see below).

What this does *not* do: verify at inference time that the model didn't
drift from the packet. That's a gap — see Limitations.

## Prompt design

Two files, deliberately kept separate:
- `prompts/system_prompt.txt` — the rules that apply to every section
  (grounding, tone, "don't editorialize"), sent as the `system` parameter.
  This doesn't change per call.
- `prompts/section_instructions.py` — one short sentence-or-two per section
  describing what's *different* about it (e.g. "Reaction Analysis" needs to
  note that no SOC field exists; "History of Actions" needs to explicitly
  say nothing was supplied rather than speculate).

The user turn is assembled as: instruction + `json.dumps(packet)`. Nothing
else. See `llm_client.py::AnthropicClient.generate_section`.

## Human review

`report_generator.py` writes every generated section to `review_queue.json`
with `status: "pending"` before it's included in the final report. A human
edits that file, setting each section's status to `"approved"` or
`"flagged"`. Only approved sections render normally in the final report;
flagged ones render with a visible `⚠️ FLAGGED FOR HUMAN REVIEW` banner
rather than being silently dropped or shipped as-is.

For this prototype's demo run, `main()` auto-approves everything so the
script produces a complete report in one command — in a real workflow that
auto-approve step is removed and a person edits the queue file (or a small
UI) between generation and assembly.

## How I'd evaluate this at scale (1,000 reports, not one)

Three tiers, cheapest/fastest first:

1. **Deterministic re-derivation checks** — for every number that appears in
   generated prose, regex/parse it out and confirm it matches the evidence
   packet exactly. This catches transcription drift (model says "82" when
   the packet says "81") cheaply and at scale, no second LLM call needed.
2. **LLM-as-judge, packet-scoped** — feed the judge model *only* the
   section's evidence packet and its generated text, ask a yes/no: "does
   every claim in this text trace to this packet, and does it avoid
   unsupported conclusions?" Scoped the same way generation was scoped, so
   the judge can't rubber-stamp based on plausible-sounding domain knowledge
   it wasn't given.
3. **Sampled human spot-check** — a pharmacovigilance-literate reviewer
   checks a random sample (say 2-3%) end-to-end against source data,
   focused on subtler issues automated checks miss: tone, whether an
   "observation vs. conclusion" line was actually respected in spirit, not
   just in the literal absence of banned phrases.

At 1,000 reports, tier 1 runs on all of them, tier 2 on all of them (it's
cheap relative to generation), tier 3 on a sample — this is closer to how
you'd actually staff a review process than "read all 1,000."

## Known limitations

- **No real-time claim verification.** The system prompt asks the model not
  to invent facts, but nothing at generation time enforces this — that's
  what the tier-1/tier-2 evaluation above is for, applied after the fact,
  not during.
- **Outcome/reaction pairing is positional.** The source data pairs
  multi-reaction cases to multi-outcome cases by list position within a
  comma-packed cell (see `data_loader.py` docstring). If a row's reaction
  and outcome lists are ever out of sync in the source system, this would
  silently mispair them. I added a length-mismatch guard, but true
  positional corruption (right lengths, wrong order) wouldn't be caught.
- **Country field choice.** I used `occurcountry` throughout, per the
  starter guide's neutral phrasing. `primarysource_reportercountry`
  occasionally differs and isn't reconciled or reported anywhere.
- **No SOC grouping**, as flagged in the starter guide — reactions are
  reported at Preferred Term level only, since no SOC field exists in this
  dataset.
- **History of Actions is always empty** for this dataset; the system
  correctly says so rather than inventing content, but this section's
  logic hasn't been tested against a dataset where actions *are* supplied.
- **No expectedness/labeling analysis** — no product label/CCDS was
  supplied, so "unlabelled" vs. "labelled" reaction classification (used in
  the sample report) isn't reproduced here. Out of scope per the starter
  guide.
- **Auto-approve in the demo run** bypasses the human checkpoint in
  practice, even though the mechanism (queue file + status field) is real.
  A production version removes the auto-approve call.
- **Single report type.** Section instructions and evidence-packet shapes
  are hardcoded for PADER. See `version1_design.md` for how this would
  generalize to PSUR/PBRER/DSUR/CSR.

## Files

```
src/
  data_loader.py         — load + case/reaction-level dedup
  analysis.py             — all deterministic metrics
  evidence.py             — per-section evidence packet builder
  llm_client.py            — pluggable LLM interface + Anthropic implementation
  report_generator.py     — orchestration, review queue, final assembly
prompts/
  system_prompt.txt        — shared rules
  section_instructions.py  — per-section instructions
output/                    — generated at runtime (not committed)
architecture.md             — diagram
version1_design.md           — reusability design doc (Version 1 scope)
```
