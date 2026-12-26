# Decisions

## 2026-12-23: Cut v1 to a classifier and its evaluation

**Decision:** v1 pulls about 2,000 closed `microsoft/vscode` issues, classifies type and area with Claude, scores the predictions against existing labels on a held-out set, and reports the numbers in the README. n8n, Slack, pgvector, Docker, and AWS move to v2.

**Alternatives:** Build the original multi-week plan, with infrastructure and orchestration alongside the classifier.

**Why:** It fits in 2–3 days and answers the main question first: is the classifier accurate enough to build a workflow around? The tradeoff is that v1 doesn't demonstrate orchestration or deployment.

## 2026-12-24: Sample the natural mix of types, and keep extra questions separate

**Decision:** Draw 2,000 issues at random from closed issues with exactly one type label. Write the questions that weren't drawn to a separate file and report their scores separately.

**Alternatives:** Put every question in the main set, or balance the three types evenly.

**Why:** The natural mix makes overall accuracy reflect the real mix of typed issues. Questions are rare (about 3% of the pool), so the main set alone gives a noisy question score, and the extra set gives a steadier recall number. It can't measure precision, because it contains only questions.

## 2026-12-24: Split 500 dev / 1,500 test, and set aside 40 questions for tuning

**Decision:** Split the 2,000 issues into 500 dev and 1,500 test, stratified by type with a fixed seed. Move 40 random issues from the extra questions into a separate tuning file, and keep the other 147 for scoring only.

**Alternatives:** A plain random split, a split by date, or tuning on the dev set's questions alone.

**Why:** The 2,000 contain only 54 questions, so a plain random split could leave dev or test with very few. Stratifying keeps the same mix in both, but still gives dev only about 14 questions, too few to tune on. The 40 extra ones fix that without touching the test set. The cost is a smaller scoring-only set (147 instead of 187). A date split would better test how the classifier handles future issues, so that remains untested.

## 2026-12-24: Group area labels into 11 areas

**Decision:** Predict one of 11 area groups instead of individual labels. An issue with several groups counts as correct if the prediction matches any of them.

**Alternatives:** Predict the 25 most common labels, or use fewer groups with a bigger `other`.

**Why:** The unscored issues use 344 different area labels, many of them overlapping, such as `chat` and `chat-agent`. An earlier draft of the groups left 45% of issues in `other`. Adding `editor` and `workbench` and widening the rest cut that to 18%. The cost is less detail: the classifier says "chat", not which part of chat.

## 2026-12-24: Compare against template rules, not just "always guess bug"

**Decision:** Add a second type baseline that guesses from hints in the text, such as template comments, and guesses `bug` when there are none.

**Alternatives:** Only compare against "always guess `bug`", or strip the hints from the text.

**Why:** More than a third of unscored issues contain a hint. Without this baseline, a good score could just mean the model read the template. Stripping the hints would make the input less realistic, since they are there when an issue is filed.

## 2026-12-24: Start with Claude Haiku 5.5, and set the bar for switching in advance

**Decision:** Use Claude Haiku 5.5 at low effort. Switch to Claude Sonnet 5.6 only if it wins by at least 3 points on type accuracy or area macro-F1 on dev, and a paired bootstrap 95% interval for that gap excludes zero.

**Alternatives:** Start with a bigger model, or pick whichever scores higher.

**Why:** Haiku costs about 1/20 as much per token as Sonnet. On 500 issues, a small gap can be luck. The bootstrap checks for that by resampling the same issues for both models, and the 3-point minimum asks whether the gap is worth paying for. Setting the rule first stops us from choosing it to fit the result.

## 2026-12-24: The final run happens once, but can resume

**Decision:** The test run needs a `--final` flag and committed code. If interrupted, it resumes only with the same commit, prompt, model, and data, and skips finished issues.

**Alternatives:** Restart from scratch after a failure, or allow reruns freely.

**Why:** Rerunning after seeing results would turn the test set into a second dev set. Network failures say nothing about accuracy, so they are retried instead of being scored as wrong.

## 2026-12-24: Lock the area groups after reviewing every label in `other`

**Decision:** Move 36 labels out of `other`, then lock the groups. A label moved only if its description or its unscored issues clearly fit a group. `other` drops from 18.1% to 14.8% of unscored issues with an area label.

- **terminal (1):** `agent-sandbox`
- **chat (4):** `capi`, `agent-plugins`, `customizations-marketplace`, `github-mcp-server`
- **agents (2):** `remote-session-tools`, `mulit-chat-sessions` (GitHub's spelling)
- **editor (8):** `markdown-ext`, `markdown`, `font-token-customization`, `ghost-text`, `bracket-pair-colorization`, `unicode-highlight`, `inlay-hints`, `monaco-editor`
- **workbench (21):** `icons-product`, `outline`, `simple-file-dialog`, `native-file-dialog`, `dialogs`, `zoom`, `breadcrumbs`, `settings-search`, `keybindings-editor`, `open-editors`, `list-widget`, `tree-widget`, `error-list`, `command-center`, `webview-views`, `timeline`, `tree-sticky-scroll`, `dropdown`, `grid-widget`, `icons-widget`, `splitview-widget`

**Kept in `other`:**
- `dictation` and `voice-mode` have no description, and their issues are spread across chat, the Agents window, and the terminal. No single group fits.
- `keybindings` covers shortcuts for many different features. Only `keybindings-editor`, the Keyboard Shortcuts screen, is clearly workbench.

**Alternatives:** Move only the labels that caused dev errors, or keep adjusting the groups while tuning the prompt.

**Why:** v1's dev errors showed that `other` held labels that fit better elsewhere. Fixing only the labels behind those errors would bend the answer key toward the model's guesses, so every label in `other` was reviewed by the same rule. The groups are locked because changing them changes the answer key, which would make prompt versions impossible to compare. A test fails if the mapping changes.

## 2026-12-24: Keep prompt v2 and stop tuning

**Decision:** Prompt v2 is final. No v3.

**Alternatives:** Go back to v1, or write a v3 to fix what v2 made worse.

**Why:** v2 raised dev area accuracy from 80.8% to 83.8% (paired 95% interval for the gap: 0.3 to 5.5 points) without hurting type accuracy. It fixed the mix-ups it targeted: chat issues predicted as agents fell from 8 to 2, and terminal issues predicted as chat fell from 8 to 2.

**What got worse:** `models` F1 fell from 0.848 to 0.759. Recall went from 14 of 15 to 11 of 15, and all 3 newly wrong answers were bring-your-own-key issues sent to agents or terminal. `accessibility` F1 fell from 0.667 to 0.571, on 8 issues. Area macro-F1 showed no clear gain (+0.011, interval -0.024 to 0.040). A v3 would be chasing a handful of dev issues, which risks fitting the prompt to dev instead of improving it.

## 2026-12-24: Switch to Claude Sonnet 5.6 for the test run

**Decision:** Use Claude Sonnet 5.6 at low effort with prompt v2.

**Alternatives:** Stay on Claude Haiku 5.5.

**Why:** Sonnet met the switching rule set before it was run. The rule needed a gain of at least 3 points on type accuracy or area macro-F1, with a paired 95% interval that excludes zero. Both models ran on the same dev issues with the same prompt.

| | Haiku 5.5 | Sonnet 5.6 | Gap (paired 95% interval) | Meets the rule |
|---|---|---|---|---|
| Type accuracy | 91.4% | 92.2% | +0.8 points (-1.0 to 2.6) | No |
| Area macro-F1 | 0.818 | 0.879 | +0.061 (0.021 to 0.109) | Yes |
| Area accuracy | 83.8% | 89.0% | +5.2 points (2.2 to 8.2) | Not part of the rule |
| Cost per 1,000 issues | $0.25 | $5.40 | about 22 times as much | |
| Median / p95 latency | 0.60s / 4.17s | 0.97s / 4.25s | | |

**The cost tradeoff:** Sonnet costs about $5.15 more per 1,000 issues. For issues with an area label, that buys about 52 more correct areas per 1,000, or roughly 10 cents per extra correct answer. That's worth it for routing by area. There's no clear gain on type accuracy, so if only the type mattered, Haiku would be the better value.

## 2026-12-25: Run Haiku on the test set too, as a secondary comparison

**Decision:** Run both models on the test set with prompt v2, once each. Sonnet's results are the headline whatever they show. Haiku's are reported beside them.

**Alternatives:** Test only Sonnet, or test both and headline the better one.

**Why:** The Haiku run costs about $0.41 and shows whether the dev tradeoff holds on unseen issues. Naming the headline model first matters: picking the winner after seeing test scores would make the result look better than it is.

## 2026-12-25: Publish per-issue results without the issue text

**Decision:** Commit a generated test report and one CSV per model to `eval/`. The CSVs hold issue numbers, maintainer labels, and predictions, but no titles or bodies.

**Alternatives:** Publish only the summary scores, or publish the full dataset.

**Why:** `data/` is gitignored, so without the CSVs nobody else could check the scores against individual issues. The text belongs to the people who wrote it, and anyone can look an issue up by its number. The cost is that the CSVs alone can't reproduce the template-rules baseline, which reads the text.

## 2026-12-25: Check the scores without automated issues, after the test run

**Decision:** Add a check to the test report that leaves out test issues labeled `error-telemetry`, `ai-generated`, `ai-analyzed`, or `ai-triaged`. It is marked as added after the test run, and the headline numbers don't change.

**Alternatives:** Leave it out, or remove these issues from the headline scores.

**Why:** Issues that a tool wrote or triaged could be easier to classify and inflate the scores. Without them, Sonnet gets 89.9% on type instead of 90.5%, and 85.7% on area instead of 85.2%, so they don't explain the result. Changing the headline after seeing the scores would break the test plan.

## Prompt log

Dev scores come from `scripts/report_run.py`. Type uses the natural 500 dev issues, and area uses the 364 of them with an area label. Question recall is listed separately for the 14 dev questions and the 40 tuning questions. The prompt ID is the start of the prompt file's SHA-256 hash, which is also in the run folder's name.

| Version | Date | Prompt ID | Commit | Model | Type accuracy | Type macro-F1 | Area accuracy | Area macro-F1 | Question recall | Change |
|---|---|---|---|---|---|---|---|---|---|---|
| v1 | 2026-12-24 | `1bf23777` | `b5d1a13` | Claude Haiku 5.5, low effort | 91.2% | 0.675 | 77.2% | 0.770 | 2/14, 12/40 | First version, scored with the original area groups |
| v1 rescored | 2026-12-24 | `1bf23777` | `8eac7b2` | same predictions | 91.2% | 0.675 | 80.8% | 0.807 | 2/14, 12/40 | Same predictions, scored with the locked area groups |
| v2 | 2026-12-24 | `bfc525bf` | `6e663fb` | Claude Haiku 5.5, low effort | 91.4% | 0.679 | 83.8% | 0.818 | 2/14, 12/40 | Area guidance only: chat vs. agents, chat's terminal commands, a clear definition of `other`, and the moved labels |
| v2 | 2026-12-24 | `bfc525bf` | `95c7f87` | Claude Sonnet 5.6, low effort | 92.2% | 0.758 | 89.0% | 0.879 | 4/14, 16/40 | Same prompt, different model |

v2 vs. v1 rescored, on the same issues: area accuracy +3.0 points (paired 95% interval 0.3 to 5.5), area macro-F1 +0.011 (-0.024 to 0.040), type accuracy +0.2 points (-0.4 to 1.0). v2's area guidance was written after seeing v1's dev errors, so the dev gain may be a little optimistic.

Baselines on the same issues: template rules get 82.0% type accuracy (macro-F1 0.496), always guessing `bug` gets 71.6% (0.278), and always guessing `agents` gets 27.2% area accuracy (0.039).
