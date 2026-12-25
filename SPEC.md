# Issue Triage Agent: Project Spec

## One-line pitch

An LLM classifier that predicts the type and feature area of GitHub issues in `microsoft/vscode`, scored against the labels already on those issues.

v1 is the classifier and its evaluation, scoped to 2–3 days. The full triage workflow (duplicates, routing, human review, draft replies) is v2.

## Ground rules

- **Read-only. Never post to the real repo.** v1 only reads public issues and writes local files.
- **Real data only.** No synthetic issues, except in unit tests.
- **Every number in the README has to come from the eval script's output.** No estimates.
- **The test set stays held out.** Prompts are tuned on the dev set only.

## v1 scope

1. **Pull** about 2,000 closed `microsoft/vscode` issues with their labels.
2. **Classify** each issue's type and feature area with Claude, from its title and body only.
3. **Evaluate** predictions against the existing labels on a held-out test set.
4. **Report** the real numbers in the README.

### Architecture

```
GitHub API ──▶ pull script ──▶ local JSONL ──▶ dev / test split
                                                    │
                                                    ▼
                               prompts/ ──▶ classifier (Claude API)
                                                    │
                                                    ▼
                                     predictions + usage log (JSONL)
                                                    │
                                                    ▼
                                        eval script ──▶ report ──▶ README
```

These are Python scripts and local files. v1 has no server, database, or orchestrator.

### Labels being predicted

- **Type:** one of `bug`, `feature-request`, or `question` (the repo's label is `*question`). Docs is dropped as a type because no docs type label turned up in the data check.
- **Area:** one of a fixed list of feature-area labels, plus `other` for the long tail. The list is built from the pulled data, excluding the test set. Issues with no area label are left out of area scoring.

### Sampling

- **Pool:** closed issues created Oct 2025–Sep 2026 with exactly one type label.
- **Main set:** 2,000 issues drawn at random with a fixed seed, keeping the pool's natural mix of types (`data/issues.jsonl`).
- **Extra questions:** every question in the pool that wasn't drawn (`data/questions_extra.jsonl`). This file is only for scoring. Never use it to tune prompts, pick few-shot examples, or choose labels.

### Data check (2026-12-23)

A quick look at 500 closed issues: up to 100 each from the 10th–20th of Oct 2025 and Jan, Apr, Jul and Sep 2026. These numbers guide the design and are not results.

- 120 of 500 had exactly one type label, and none had more than one. Many of the rest were duplicates, spam, or closed for missing information.
- 84 of those 120 also had what looks like an area label, spread over 39 different labels.
- For issues created Oct 2025–Sep 2026, GitHub search counts 6,248 closed `bug`, 2,265 `feature-request`, and 244 `*question`.

### Evaluation

- **Type metrics (required):** precision, recall, and F1 for each type, plus macro-F1 and overall accuracy.
- **Type baseline (required):** the report shows the same metrics for "always guess `bug`" next to the classifier's. The classifier has to beat it. Macro-F1 matters because always guessing `bug` gets high accuracy while missing every other type.
- **Area metrics:** the same metrics per area label, next to an "always guess the most common area" baseline.
- **Cost and latency** per issue.
- **Extra questions:** questions that weren't sampled are scored in a separate section and never mixed into overall accuracy, macro-F1, or any other main-set number. Every issue in that set is a question, so it can only measure recall. Question precision and F1 come from the main test set.
- **Output:** a markdown report, regenerated on every run.

### Known limits (state these in the README)

- **The eval only covers issues that maintainers gave a type label.** That was 120 of the 500 issues in the data check (24%). The README must say this next to the results, because accuracy on the other issues is unknown.
- Some labels may have been applied by VS Code's own triage bot rather than by a person.
- Issue text is as it reads today, so it may have been edited after triage.
- `question` is rare, so its scores will be noisy.

### Steps

| Step | Deliverable |
|---|---|
| 1. Pull | Issue-pull script, local dataset, label summary |
| 2. Classify | Dev/test split, area list, prompts, classifier with usage logging |
| 3. Evaluate | Eval script, baseline, report on the held-out test set |
| 4. Write up | README with real numbers, setup steps, and known limits |

### Open decisions

- Split sizes, and whether to split randomly or by date (step 2)
- Which Claude model to use (step 2)

## v2 (deferred)

**Features**
- **Duplicate detection:** embed issues, search past issues with pgvector, and have the LLM confirm the top candidates. Measured by precision/recall.
- **Completeness check:** does a bug report have version, OS, and repro steps? If not, list what's missing.
- **Draft first reply:** ask for missing info, link a likely duplicate, or acknowledge the issue.
- **Confidence routing:** auto-apply high-confidence results to our own database or mirror repo, and send the rest to human review.

**Infrastructure**
- **n8n:** triggers, branching, retries, and an error workflow. The heavy logic stays in Python.
- **Slack:** review queue with Approve / Edit / Reject, plus error alerts.
- **FastAPI service:** exposes the classifier to n8n.
- **Postgres + pgvector:** one database for issues, embeddings, results, and logs.
- **Docker Compose:** runs everything locally with one command.
- **AWS:** EC2 or ECS for the services, RDS or a container for Postgres.
- **Reliability:** dead-letter table, fallback model, idempotent processing.

**Evaluation**
- Keyword-rules baseline
- API model vs. local Llama (Ollama) on cost and accuracy
- Share of issues handled automatically vs. sent to review

**Presentation**
- Cost/latency dashboard, design doc, and demo video
- OAuth2 GitHub App on a mirror repo we own

## Non-goals (v1 and v2)

- Posting to the real upstream repo
- Training or fine-tuning models
- A polished web UI

## Portfolio goals

| Target role | What v1 shows | What v2 adds |
|---|---|---|
| Forward Deployed Engineer | Messy real-world data turned into a measured result | An end-to-end automated workflow |
| Solutions Engineer | Clear scoping and tradeoff decisions | Architecture, design doc, demo |
| AI Automation Engineer | API integration, rate limits, cost logging | n8n, webhooks, Slack review, alerting |

Record each meaningful choice in `DECISIONS.md`: what we chose, the alternatives, and why.
