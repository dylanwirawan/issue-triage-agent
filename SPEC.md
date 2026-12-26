# Issue Triage Agent: Project Spec

## One-line pitch

An LLM classifier that predicts the type and feature area of GitHub issues in `microsoft/vscode`, scored against the labels already on those issues.

v1 is the classifier and its evaluation, scoped to 2–3 days. The full triage workflow (duplicates, routing, human review, draft replies) is v2.

## Ground rules

- **Read-only. Never post to the real repo.** v1 only reads public issues and writes local files.
- **Real data only.** No synthetic issues, except in unit tests.
- **Every number in the README has to come from the eval script's output.** No estimates.
- **The test set stays held out.** Prompts are never tuned on the test set or the scoring-only questions.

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
- **Area:** one of 11 groups: `agents`, `chat`, `terminal`, `models`, `editor`, `workbench`, `browser-integration`, `source-control`, `accessibility`, `install-update`, or `other`. Each covers several related labels. The groups were chosen using label descriptions and unscored issues only, and locked on 2026-12-24.

### Sampling

- **Pool:** closed issues created Oct 2025–Sep 2026 with exactly one type label.
- **Main set:** 2,000 issues drawn at random with a fixed seed, keeping the pool's natural mix of types (`data/issues.jsonl`).
- **Dev / test split:** the 2,000 are split into 500 dev and 1,500 test, stratified by type with a fixed seed.
- **Extra questions:** the 187 questions in the pool that weren't drawn. 40 random ones go to a tuning file (`data/questions_tuning.jsonl`). The other 147 stay in `data/questions_extra.jsonl`, which is only for scoring: never use it to tune prompts, pick few-shot examples, or choose labels.
- **What each set is for:** prompts are tuned on the dev set, the 40 tuning questions, and unscored issues. The test set and the 147 extra questions are run once, after the prompt is final.

### Data check (2026-12-23)

A quick look at 500 closed issues: up to 100 each from the 10th–20th of Oct 2025 and Jan, Apr, Jul and Sep 2026. These numbers guide the design and are not results.

- 120 of 500 had exactly one type label, and none had more than one. Many of the rest were duplicates, spam, or closed for missing information.
- 84 of those 120 also had what looks like an area label, spread over 39 different labels.
- For issues created Oct 2025–Sep 2026, GitHub search counts 6,248 closed `bug`, 2,265 `feature-request`, and 244 `*question`.

### Evaluation

- **Type metrics (required):** precision, recall, and F1 for each type, plus macro-F1 and overall accuracy.
- **Type baselines (required):** the report shows the same metrics for two baselines next to the classifier's, and the classifier has to beat both:
  - **Always guess `bug`.** This gets high accuracy while missing every other type, which is why macro-F1 matters.
  - **Template rules.** Guess the type from the hints below, and guess `bug` when there's no hint. This shows what the classifier adds beyond reading the template.
- **Area metrics:** issues with no area label are skipped, and the report says how many. A prediction is correct if it matches any of the issue's area groups. The report also shows macro-F1, accuracy on issues with exactly one group, and an "always guess the most common group" baseline.
- **Area F1 with several groups:** a match counts as a hit for the predicted group, and the issue's other groups don't count as missed. A miss counts against the predicted group and every group the issue has.
- **Type hints:** some issue text gives the type away, such as a `feature_request_template` comment or a "Type: Bug" line. The text is sent as is, and the report also shows type accuracy on issues without hints.
- **Cost and latency** per issue.
- **Dev scoring:** accuracy, precision, F1, and all baselines use the natural 500 only. The 40 tuning questions are used for question recall only.
- **Extra questions:** the 147 scoring-only questions get a separate section and are never mixed into overall accuracy, macro-F1, or any other main-set number. Every issue in that set is a question, so it can only measure recall. Question precision and F1 come from the main test set.
- **Failed calls:** network and rate-limit errors are retried and never counted as wrong. If they persist, the run stops and can be resumed. A refused or invalid answer gets one retry, then counts as wrong, and the report says how many there were.
- **Output:** a markdown report, regenerated on every run.

### Model choice

- **Starting point:** Claude Haiku 5.5 at low effort.
- **Switch to Claude Sonnet 5.6 only if both are true on the natural 500 dev issues:** it beats Haiku by at least 3 points on type accuracy or area macro-F1, and a paired bootstrap 95% interval for that same gap excludes zero.
- **Outcome (2026-12-24):** Sonnet met the rule on area macro-F1, so the test run uses Claude Sonnet 5.6 at low effort. See `DECISIONS.md`.

### Test plan (written before any test run)

**Fixed in advance:** prompt v2 (`bfc525bf`), the locked area groups, the test set, the scoring code, and the model. Claude Sonnet 5.6 was chosen on dev by the switching rule above and is the headline, whatever the results show.

**Headline metrics (Sonnet only)**, each with a 95% interval for both scores and for the gap between them:

1. Type accuracy vs. template rules, on all 1,500 test issues.
2. Area accuracy vs. "always guess `agents`", on the test issues that have an area label. The report says how many were skipped.

**Secondary metrics:**

- Macro-F1 for type and area
- Precision, recall, F1, and counts for each type and area
- Type accuracy on issues with and without hints, each beside its own baselines
- Question recall, listed separately for the test questions and the 147 extra questions
- Cost and latency per issue
- Claude Haiku 5.5 with the same prompt on the same issues, compared with Sonnet using paired bootstrap intervals. This shows what the extra cost buys. It can't change which model is the headline.

**How intervals are computed:** bootstrap over issues (2,000 resamples) for accuracy, macro-F1, and gaps, and Wilson intervals for question recall.

**After the run:** we report whatever the test shows, including results that are worse than dev or no better than a baseline. The prompt, area groups, and model don't change afterward. If a bug in the scoring code turns up, we fix it, rescore the saved predictions, and say so in the README.

### The final run

- It needs an explicit `--final` flag, committed code, and prompt v2. Each model gets exactly one run.
- An interrupted run can resume only with the same commit, prompt, model, and data. Finished issues are not sent again.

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
