# Okyla — AI agent orchestration chart

Who did what: humans decide and validate; Claude Code (Opus then Sonnet) built the analysis, data scripts, API and front end; Claude Haiku only runs at execution time to classify the intent of a call. Details: [`docs/JOURNAL_IA.md`](./docs/JOURNAL_IA.md).

```mermaid
flowchart LR
    H["Human (team + mentor)<br/>product choice, 14:30 pivot,<br/>Okyla name 15:45, validation"] --> CC
    subgraph Build["Build (Claude Code)"]
        CC["Claude Opus 5.5: analysis of 13 memos + 15 interviews,<br/>RAPPORT_STRATEGIE, data normalization<br/>Claude Sonnet 5.5: phase 0 figures, API, front end, tests"]
    end
    D[("data/: 20 files<br/>Sellsy, EBP, Aircall...")] --> B["data_build/build_bundle.py<br/>SQLite bundle"]
    CC --> B
    B --> E["Deterministic engine<br/>engine/parts · priority · planning"]
    subgraph Run["Online runtime"]
        F["Vite + React front end<br/>(Vercel)"] <--> A["FastAPI API<br/>(Render)"]
        A --> E
        A -- "call intent" --> HK["Claude Haiku<br/>(fallback: rules)"]
    end
    E --> S["Proposed decision"]
    S --> V{"Human validation<br/>(planner)"}
    V -- "approves or rejects with a reason" --> A
    A -- "brief" --> T["Technician<br/>(speech synthesis)"]
```
