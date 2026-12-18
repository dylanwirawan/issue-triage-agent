# CLAUDE.md — working rules for this repo

Read `SPEC.md` first. It defines the goals, architecture, phases, and ground rules.

## About me

- I'm building this as a portfolio project for Forward Deployed Engineer, Solutions Engineer, and AI Automation Engineer roles.
- I have to be able to explain every design decision in interviews. **Teaching matters as much as shipping.**
- I'm comfortable with Python, FastAPI, n8n, and LLM APIs. I'm newer to Docker, pgvector, AWS, and production error handling.
- Environment: **Windows with Git Bash.** Watch for path issues (use forward slashes, quote paths with spaces) and localhost quirks between Docker containers and the host (use `host.docker.internal` or the Compose service names, not `localhost`, from inside containers).

## How to work with me

1. **Plan before coding.** For any non-trivial task, propose a short plan (files to touch, approach, tradeoffs) and wait for my OK.
2. **Explain as you go.** After writing code, summarize what it does and why in a few sentences, and point out anything I should understand before an interview.
3. **Small steps.** One phase or sub-task at a time. Keep each change reviewable.
4. **Record decisions.** When we make a meaningful design choice, add an entry to `DECISIONS.md`: the decision, the alternatives, and why.
5. **Never post to the real upstream GitHub repo.** Shadow mode only (see SPEC.md).
6. **No made-up numbers.** Any metric in the README must come from the eval harness output.

## Conventions

- Python 3.11+, FastAPI, `httpx` for HTTP, `pydantic` for models, `pytest` for tests.
- Secrets live in `.env` (gitignored). Commit a `.env.example` with placeholder values.
- Prompts live in `prompts/` as separate files, not inline strings.
- Every LLM call logs model, input/output tokens, cost, and latency.
- Commit the n8n workflows as exported JSON in `n8n/workflows/`.

## Repo layout (target)

```
issue-triage-agent/
├── SPEC.md
├── CLAUDE.md
├── DECISIONS.md
├── docker-compose.yml
├── .env.example
├── service/          # FastAPI app: classify, dedupe, completeness, reply drafting
├── prompts/
├── scripts/          # backfill, eval runs
├── eval/             # harness + generated reports
├── n8n/workflows/
└── tests/
```
