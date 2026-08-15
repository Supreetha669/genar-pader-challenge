# Architecture

```mermaid
flowchart TD
    A[data_raw.xlsx<br/>1,068 rows] --> B[data_loader.py]
    B -->|dedupe + explode<br/>multi-reaction cells| C[cases_df<br/>1,024 cases]
    B -->|explode<br/>multi-reaction cells| D[reactions_df<br/>3,648 reaction rows]

    C --> E[analysis.py<br/><b>DETERMINISTIC</b><br/>counts, breakdowns,<br/>trend, alerts]
    D --> E

    E --> F[evidence.py<br/>per-section JSON packets]

    F --> G1[Section: Reporting Period]
    F --> G2[Section: Narrative Summary]
    F --> G3[Section: Case Summary]
    F --> G4[Section: Reaction Analysis]
    F --> G5[Section: Serious/Alerts]
    F --> G6[Section: Trends]
    F --> G7[Section: History of Actions]
    F --> G8[Section: Case Index]

    G1 & G2 & G3 & G4 & G5 & G6 & G7 & G8 --> H[llm_client.py<br/><b>AI</b><br/>system_prompt.txt +<br/>section_instructions.py +<br/>packet only]

    H --> I[review_queue.json<br/>status: pending]
    I -->|human sets<br/>approved / flagged| J[report_generator.py<br/>assemble]
    J --> K[report_output.md]

    style E fill:#d4edda,stroke:#28a745
    style H fill:#fff3cd,stroke:#ffc107
    style I fill:#f8d7da,stroke:#dc3545
```

**Color key:** green = deterministic Python (exact, no LLM). Yellow = AI
generation (one call per section, packet-scoped). Red = human checkpoint
(nothing reaches the final report without passing through this).

**Why this shape:** the packet boundary between `analysis.py` and
`llm_client.py` is the single most important line in the diagram — it's
where "the model can only say what the data supports" is actually enforced
structurally, not just requested via prompt wording.
