# Issue Triage Agent — Project Spec

## One-line pitch

An AI workflow that triages new GitHub issues for a large open-source project. It classifies each issue, flags duplicates, checks whether the issue has enough information to act on, routes it, and drafts a first reply. Anything it isn't confident about goes to a human review queue. Its accuracy is measured against the labels the project's maintainers actually applied.

## Why this project (portfolio goals)

| Target role | What this project proves |
|---|---|
| Forward Deployed Engineer | Took a messy real-world workflow, automated it end to end, and proved it works with real data |
| Solutions Engineer / Architect | Clear architecture, tradeoff decisions, a demo, and a design doc |
| AI Automation Engineer | n8n orchestration, webhooks, REST connectors, Python middleware, error handling, alerting, rate limits |
| AI Strategy Consultant | Before/after measurement: accuracy, cost per issue, maintainer time saved |
| AI Engineer | Multi-step LLM pipeline, embeddings and retrieval for duplicate detection, an evaluation harness |

**The headline numbers this project should produce:**
- Label accuracy vs. maintainers (e.g., "matched maintainer type labels 84% of the time")
- Duplicate detection precision/recall
- Cost per issue and latency per issue
- Share of issues handled automatically vs. sent to human review
- Comparison: API model vs. local model (Ollama/Llama), for cost vs. accuracy

## Ground rules

- **Shadow mode only. Never post to the real repo.** The agent reads public issues and writes its results to our own database, a Slack channel, and optionally a private mirror repo we own. Spamming a real project's issue tracker would hurt the portfolio, not help it.
- **Real data only.** No synthetic issues, except for unit tests.
- **Every number in the README has to come from the eval harness.** No estimates.

## Target repository

**Default choice:** `microsoft/vscode`. It's high volume and labeled thoroughly: issue types, feature areas, and duplicates closed with a duplicate label. VS Code also runs its own triage bot, which gives us a baseline to compare against.

**Backup:** another large repo with consistent labels. Phase 0 checks whether the labels are good enough before we commit to a repo.

## What the agent does (per new issue)

1. **Ingest.** A new issue arrives, either by polling or by webhook from the mirror repo.
2. **Classify type:** bug, feature request, question, or docs.
3. **Route by area:** predict the feature-area label, such as editor, terminal, or extensions.
4. **Check for duplicates:** embed the issue, search similar past issues (pgvector), and have the LLM confirm or reject the top candidates.
5. **Check completeness:** does a bug report have version, OS, and repro steps? If not, list what's missing.
6. **Draft a first reply:** ask for the missing info, link a likely duplicate, or acknowledge the issue.
7. **Score confidence.** High confidence: auto-apply the result to our DB or mirror. Low confidence: send it to the human review queue in Slack with Approve / Edit / Reject.
8. **Log everything:** inputs, outputs, model, tokens, cost, latency, and any errors.

## Architecture

```
GitHub API (public issues) ──poll/webhook──▶ n8n (orchestration, Docker)
                                               │
                                               ├─▶ Python service (FastAPI): LLM steps, embeddings, dup search
                                               │        │
                                               │        └─▶ Postgres + pgvector (issues, embeddings, results, logs)
                                               │
                                               ├─▶ Slack: human review queue + error alerts
                                               └─▶ n8n Error Workflow: retries, fallbacks, alerting
```

- **n8n** owns the workflow: triggers, branching, retries, the human review step, and alerts.
- **Python (FastAPI)** owns the heavy logic: prompts, model calls, embeddings, scoring. It's testable code, not logic buried in n8n nodes.
- **Postgres + pgvector** is one database for both relational data and vector search.
- **Docker Compose** runs everything locally with one command.
- **Later:** deploy to AWS (EC2 or ECS for n8n plus the service, RDS or a container for Postgres).

### Error handling & reliability (an explicit portfolio point)

- Respect GitHub API rate limits: read the rate-limit response headers, back off, and resume.
- Retry LLM and API calls with exponential backoff. Fall back to a cheaper or secondary model on repeated failure.
- Use a dead-letter table for issues that fail after retries, plus a Slack alert.
- Make processing idempotent: reprocessing the same issue must not create duplicates.
- Use structured logs, one row per pipeline step.

## Evaluation harness

- **Backfill:** pull a few thousand *closed* issues that have maintainer labels.
- **Split:** history set (the searchable pool for duplicate checks) and test set (held out, never used while tuning prompts).
- **Metrics:** per-label precision/recall/F1 for type and area, duplicate precision/recall, cost per issue, p50/p95 latency, and the share of issues routed to human review.
- **Baselines:** (a) always predict the most common label, and (b) a keyword-rules version. The LLM pipeline has to beat both.
- **Model comparison:** an API model vs. local Llama via Ollama on the same test set.
- The output is a markdown/HTML report that's regenerated with every run.

## Phases

| Phase | Weeks | Deliverable |
|---|---|---|
| 0. Setup & data check | Wk 1 (first half) | Repo scaffold, Docker Compose (Postgres + n8n), GitHub API client, backfill script, label-quality check on the target repo |
| 1. Eval harness + classifier | Wk 1–2 | Type and area classification, baselines, first accuracy report |
| 2. Duplicates + completeness | Wk 2 | Embeddings, pgvector search, LLM confirmation, completeness checker, report updated |
| 3. n8n workflow | Wk 3 | End-to-end flow: trigger → service → confidence branch → Slack human review → log; error workflow + alerts; rate-limit handling |
| 4. Polish & ship | Wk 4 | Cost/latency dashboard, README with real numbers, architecture diagram, design doc, 3-min demo video, n8n workflow JSON committed |
| 5. Stretch | Jan | AWS deployment, OAuth2 GitHub App on the mirror repo, local vs. API model write-up |

## Non-goals

- Posting to the real upstream repo
- Training or fine-tuning models
- A polished web UI. Slack plus a simple report page is enough.

## Interview talking points to capture as we go

Keep a running `DECISIONS.md`. For each decision, record what we chose, what the alternatives were, and why. Examples:
- Why logic lives in Python rather than inside n8n nodes
- How the confidence threshold was picked (the tradeoff between accuracy and human-review volume)
- How rate limits and failures are handled
- What it costs per 1,000 issues, and how to cut that cost

## Open decisions (confirm before Phase 1)

- Target repo (default `microsoft/vscode`)
- LLM provider for the main pipeline (default: Anthropic Claude API; Ollama/Llama for comparison)
- Embedding model (default: a small hosted embedding model; a local one as an option)
