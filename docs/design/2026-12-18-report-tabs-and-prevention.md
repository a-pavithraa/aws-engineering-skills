# Six tabs, To do inside All findings, and a prevention pilot

Date: 2026-12-18. Branch: `feat/start-here-priorities`, after `ad57a16` (step 1). Status: plan, reviewed before the build.

## Why

Step 2 of the rollout in `2026-12-18-start-here-priorities.md`. The report has nine tabs, and three of them
overlap or are often empty: To do repeats All findings grouped by rule, Security says "not imported" on most runs,
and Can't see is already linked from the partial-view line. The reviews proposed six tabs with no dropdown, and a
"prevent it next time" link tried on a few high-signal rules before any wider Well-Architected work.

Target tab bar: **Start here · Monitoring · Workloads · Cost · All findings · Decisions**, plus **Security** when a
Prowler scan was imported.

## Changes

### 1. To do becomes a view of All findings

- All findings keeps the harm table on top, then a two-button switch: **Each finding (47)** and **By kind of
  problem (24)**. The first is today's list with its filters, bulk bar and pager. The second is today's To do tasks,
  unchanged (`action_section`), with To do's lead text.
- The task view's container keeps `id="todo"`, so old `#todo` links still land on it. Task ids (`a-RULE`) do not
  change, so Start here's Do these first links and the Cost tab's links still open the right task.
- JavaScript: `reveal()` shows the view that holds its target; the tier buttons and the All findings tab show the
  list view. Without JavaScript both views show, one after the other (the report's rule: all content visible).
- The To do tab button goes. Its count moves to the switch.

### 2. Can't see leaves the tab bar

- The panel stays (`id="blind"`) and opens from: the partial-view line ("what is hidden"), Start here's "What this
  review read" Access row (link shown always, "Details" when nothing was denied, so the AWS-created list and
  "not measurable" notes stay reachable), and the summary's link text.
- `aria-labelledby` points at the panel's own heading, since no tab names it.

### 3. Security tab only when a scan was imported

- With a Prowler import: the tab, as today. Without: no tab; the panel stays and opens from the partial-view line
  ("No security scan imported (how to add it)") and Start here's "What this review read" Security row.
- The partial-view line keeps saying no scan was imported, so silence is never read as a pass.

### 4. Prevention pilot on the alarm rules

- New `references/well-architected.json`: the framework date, one practice (`REL06-BP03` "Send notifications with
  real-time processing and alarming", Reliability, its URL), and the eight rules whose fit is strong per
  `docs/research/2026-12-18-well-architected-mapping.md`: `LAMBDA_`, `SQS_`, `ECS_`, `ELB_`, `EVENTS_`, `CONNECT_`,
  `SFN_`, `APIGW_NOT_OBSERVED`. Not `DLQ_NOT_OBSERVED` (partial fit).
- `review.py` loads it like `lambda-runtimes.json` and sets `finding["practice"]` (id, pillar, title, url) or `None`.
- The task for such a rule gets a third step, **Prevent it next time**:
  - "In Terraform, aws-iac-team-harness fails a change that adds one with no alarm naming it (`HARNESS_AWS_n`);
    `HARNESS_AWS_6` and Checkov `CKV_AWS_319` fail an alarm topic with no subscriber or an alarm without actions."
    Only when the rule has a harness rule (all but Connect). Wording from the harness's `references/coverage.md`.
  - "Well-Architected, Reliability: Send notifications with real-time processing and alarming (REL06-BP03)",
    the ID linking to the AWS page.
- Not on finding rows, not on the agent's conclusions, no tab, nothing in the summary. If the pilot reads well, a
  later change extends it to the other close fits.

## Tests

- No To do tab; All findings holds `id="todo"` with one `a-RULE` task per rule, and the switch counts match.
- Can't see has no tab; its panel exists; the partial view and the Access row link to it.
- Security tab present only with Prowler output; the panel and the partial-view link exist either way.
- Every rule in `well-architected.json` is in `RULES` and names a listed practice; a `SQS_NOT_OBSERVED` task shows
  the REL06-BP03 link and `HARNESS_AWS_10`; a `DLQ_NOT_OBSERVED` task shows neither; `CONNECT_NOT_OBSERVED` shows
  the practice and no harness line.
- Tests that split Start here on `id="todo"` split on `id="monitoring"`; the test that walks tab ids drops `todo`
  and `blind`.

## Docs

`SKILL.md` tab bullets (To do, Security, Can't see), the `render.py` module docstring, and the screenshot recorder if
it selects a removed tab.

## Review (subagent, before the build) and what changed

The review found the nested switch fragile: `reveal()`, the agent's "where" label and `runCheck` all assume a panel
has a tab, and a hidden sub-view would print nothing. Built instead:

1. To do is its own panel with no tab (`id="todo"`, `data-tab="findings"`), placed after All findings. Each page
   carries a plain link line to the other: "Each finding (47) · By kind of problem (24)". `reveal()`, the hash and
   print work unchanged; without JavaScript both show.
2. `activate()` selects the tab a tabless panel names in `data-tab`, so the tab bar keeps one focusable tab
   (keyboard lockout found by the review). Can't see → Start here; Security without a scan → Start here.
3. Tabless panels drop `role="tabpanel"` and label themselves with their heading; the agent's "where" and
   `runCheck` read `data-name` (fixes a null dereference on a tabless panel).
4. Harness wording: "fails a change that adds one with no alarm on it" (true of `HARNESS_AWS_2`, which links a
   function to an alarm, as of the naming checks `_5`, `_7`–`_11`). The `HARNESS_AWS_6`/`CKV_AWS_319` sentence is
   dropped: `HARNESS_AWS_6` is a soft fail in CI and `CKV_AWS_319` checks actions are enabled, not subscribers.
   The harness id comes from the existing `RULES` field; the JSON holds only the practice mapping.

## Result

Clicked through in Chrome (Playwright), no script errors: All findings → "By kind of problem" shows To do with All
findings selected; back link returns; Start here's "what is hidden" opens Can't see with Start here selected; a
`#a-…` task hash opens To do. Tab bar: Start here · Monitoring 12 / 21 · Workloads 15 · Cost ~$49/mo ·
All findings 47 · Decisions. CI test set: 348 tests pass.

## Not changing

Findings, tiers, the summary Markdown, `serve.py`, Monitoring, Workloads, Cost, Decisions, the agent panel.
