# Decisions

## 2026-12-23: Cut v1 to a classifier and its evaluation

**Decision:** v1 pulls about 2,000 closed `microsoft/vscode` issues, classifies type and area with Claude, scores the predictions against existing labels on a held-out set, and reports the numbers in the README. n8n, Slack, pgvector, Docker, and AWS move to v2.

**Alternatives:** Build the original multi-week plan, with infrastructure and orchestration alongside the classifier.

**Why:** It fits in 2–3 days and answers the main question first: is the classifier accurate enough to build a workflow around? The tradeoff is that v1 doesn't demonstrate orchestration or deployment.

## 2026-12-24: Sample the natural mix of types, and keep extra questions separate

**Decision:** Draw 2,000 issues at random from closed issues with exactly one type label. Write the questions that weren't drawn to a separate file and report their scores separately.

**Alternatives:** Put every question in the main set, or balance the three types evenly.

**Why:** The natural mix makes overall accuracy reflect the real mix of typed issues. Questions are rare (about 3% of the pool), so the main set alone gives a noisy question score, and the extra set gives a steadier recall number. It can't measure precision, because it contains only questions.
