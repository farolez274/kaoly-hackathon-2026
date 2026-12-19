# Okyla — the right technician, with the right part, first time

| | |
|---|---|
| **Live app (no account needed)** | **[https://okyla.vercel.app](https://okyla.vercel.app)** (API: https://bon-parle-api.onrender.com) |
| **Demo links (screens)** | [Home](https://okyla.vercel.app) · [Planning (planner)](https://okyla.vercel.app/#/planificatrice) · [Technician](https://okyla.vercel.app/#/technicien) · [Allô Okyla](https://okyla.vercel.app/#/allo) |

The site is in French by default (the client is French) with an EN/FR toggle in the header. The toggle translates the interface, the briefs, Allô Okyla's replies and the priority sentences; client names and equipment types stay in French because they come from the source data.

Kaoly Hackathon 2026. Brévane is the **client** (commercial refrigeration and kitchen equipment, agencies in Gennevilliers and Vénissieux). Okyla is the product. Brévane is the client ; Okyla is the product.

## 1. Problem

Almost one job in five (19% of repairs and revisits in Paris) ends with "part to order": the technician leaves, then has to come back (4,240 revisits/year in Île-de-France, about 7,200 h of travel and on-site time, median delay part → revisit: 4.1 days). Meanwhile the switchboard receives about 46,500 calls a year: one in five is a simple "where is my job?" (8,764/year, about 377 h), and on Monday 8-10 am one call in three is lost.

## 2. Solution: two systems

**System A: Planning + parts + human-validated release + technician audio brief**
- Job planning, including the 43 jobs "waiting for a part": for each one, where the part is (technician's van, agency store, a colleague's van, the other agency's store, nowhere), with a proposed release.
- The planner **approves** or **rejects with a reason** (recorded on the API side). Nothing goes out without her.
- Technician screen: they pick their name, see their jobs for the day and listen to their brief (fr-FR speech synthesis, text also displayed).

**System B: Allô Okyla, simulated customer call**
- The customer is identified by phone number (Sellsy / EBP).
- The intent (status / new breakdown / other) is classified by Claude Haiku, with a **rules-based fallback** when there is no API key; the mode used is displayed.
- Status: we return the real scheduled slot (never an invented time). New breakdown: priority based on the contract, probable part, proposed technician, and a request is created, visible in the Planning. Other or unknown number: handed over to a human.

**Design rule**: the AI never chooses a customer, a priority or a part. Those are deterministic rules (`backend/engine/`). When in doubt, a human decides.

## 3. AI orchestration and architecture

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

Who does what (details: `docs/JOURNAL_IA.md`): the human decides and validates; Claude Code (Opus then Sonnet) writes the analysis, the data scripts, the API and the front end, and its figures are recomputed by re-runnable scripts; Claude Haiku only acts at runtime, to classify the intent of a call.

## 4. Figures, method and limits

Source: `data/` (DuckDB over the 20 files; queries and results in `data_build/phase0_pivot.py` and `phase0_pivot.out.txt`). Period Dec 2024 – Nov 2026, i.e. 2 years (divide by 2 for annual figures).

| Figure | Value | Method |
|---|---|---|
| Calls/year | 46,557 | Aircall rows / 2 |
| Average duration (answered) | 178 s | mean of `duree_s` when answered |
| "Status" calls | 8,764/year, about 377 h/year | reason = suivi_intervention (18.8% of calls; 30.2% have an empty reason) |
| Lost calls | Monday 8-10 am: 32.1%; rest: 14.0%; 6,898/year (all queues) | answered = no |
| Lost after-sales calls with no follow-up | about 980/year with no callback within 48 h and no job within 30 days; x €233 excl. VAT (average repair, IDF) = order of magnitude of lost customer value | proxy |
| Revisits | 4,240/year, 7,244 h/year (3,396 h travel + 3,848 h on site) | IDF, type = revisite, 20.5% of jobs |
| Delay part → revisit | median 4.1 d (mean 5.4; P90 11.1) | 4,011 pairs, via intervention_origine |
| 43 jobs waiting for a part | 15 agency store, 8 colleague's van, 7 other agency's store, 13 nowhere | cross-check of store and vehicle stocks; the screen shows 29 "can go" and 14 "to order" because it reserves stock: two jobs do not count the same last part |
| Part family prediction | top-1 30.3%, top-3 63.7% (naive baseline: 15.8% / 34.7%) | train 5,581 rows, test 1,861 |
| P1 delay vs commitment | Premium: median 14.7 h for 4 h promised, 63.3% outside commitment; Confort 21.9%; Essentiel 11.8% | IDF repairs, request → job delay |

**Honest limits**
- No truck GPS: route optimization is a V2.
- "Lost customer" is a proxy: an order of magnitude, not a measurement.
- Part prediction is trained on Paris only.
- Requests for scheduled repairs are missing from the data: the actual delay there cannot be computed; the contractual commitment only applies to repairs, not to revisits.
- The Render disk is ephemeral: the demo state (approvals, rejections, created requests) is lost on restart; a "Reset the demo" button wipes it.
- The Render free plan sleeps: the first call can take a few dozen seconds.

### Reproduce the call figures

`python pitch/calculs_standard.py` (stdlib only, re-reads `data/telephonie/appels_aircall.csv`). Actual output:

```
Appels : 93113 sur 2 ans = 46,556 par an
Duree moyenne des appels decroches : 178 s
Appels 'statut' (suivi_intervention) : 8,764 par an, 377 h par an
Appels perdus lundi 8-10 h : 32.1 % (1329/4141)
Appels perdus reste de la semaine : 14.0 % (12466/88972)
Appels perdus par an (toutes files) : 6,898
```

## 5. 2-minute demo (no account)

1. Open https://okyla.vercel.app: home page, 3 buttons (Planning, Technician, Allô Okyla). Click EN in the header to switch the interface to English.
2. **Allô Okyla**: call **01 99 00 03 48** (customer with a scheduled visit; "when is your technician coming?"): identification, "status" intent, real slot read aloud.
3. Call **06 39 98 94 71** (Premium customer; "the dishwasher won't start anymore"): new breakdown, Premium priority, probable part, proposed technician, request created.
4. Call **01 99 00 48 04** (number absent from the customer file): "handed over to a human".
5. **Planning**: the created request appears; approve a part release; reject one with a reason.
6. **Technician**: pick a name, read their jobs for the day, click ▶ "Listen to the brief".
7. Discreet "Reset the demo" button to start over from scratch.

## 6. Run locally

```bash
pip install -r backend/requirements.txt
python data_build/build_bundle.py          # builds the SQLite bundle from data/
cd backend && uvicorn app.main:app         # API
cd frontend && npm i && VITE_API_URL=<API url> npm run dev
```

---
Hackathon rules: [`docs/`](./docs/).
