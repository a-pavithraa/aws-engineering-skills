# One priority list above the fold on Start here

Date: 2026-12-18. Branch: `feat/start-here-priorities`. Status: plan, reviewed before the build.

## Why

Two outside reviews of the account report (Codex, then Gemini on Codex) agreed that the first screen is spent on
summary chrome and that Start here shows two competing priority lists. Measured on the demo fixture
(`client_shaped` snapshot with its notes) with Playwright:

| Element | 1366 × 768 | 390 × 844 |
| --- | ---: | ---: |
| Tab bar | 493 px | 1,607 px |
| First agent conclusion | 648 px | 1,932 px |
| Do these first | 1,476 px | 3,399 px |

The agent's first conclusion is "Reconcile the arv-orders messages"; the first item under Do these first is "Find
out why these functions fail". Both are right; the reader has to reconcile them.

A Gemini mock of the target layout got the shape right and the content wrong: it counted its own cards as "3 active
operational risks" (the report has 4 failing resources), replaced the agent's second decision with a card the agent
never wrote, dropped `arv-flow-failing`, invented owners and figures, and removed the "no security scan" notice. The
rules below exist to prevent each of those.

## Rules

1. The page writes no conclusion of its own. Cards are the agent's decisions from `--notes`, in the agent's order.
2. Every tier-1 resource (failing, nobody alerted) is either cited by a decision or named in a line under the cards.
3. Without `--notes`, the list is Do these first, as today. One list, never two.
4. Every count and owner comes from the report. "unknown" stays unknown.
5. The partial-view notice keeps security, spend and denied calls.

## Changes

### 1. Header: a status line replaces the harm table

`render.page` header today: title, "where" line, `summary_table` (seven rows), `triage_bar`.

After: title, "where" line, one status line:

> **4 resources failing, nobody alerted** (Ask why) · 9 more would not be alerted · 1 failed, alarm routed

- One item per tier 1, 2 and 3 that has open resources, counted by resource (as `verdict` does), each a
  `button[data-tier]` so the existing click handler still filters All findings.
- The tier-1 item keeps the `ask_why` button with the same quote as today (headline + "On N resources. Most recent…").
- With no tier 1–3 resources, the line is `verdict`'s head ("No failures, and every running resource has an alarm",
  or the could-not-read variant).

`summary_table` and `triage_bar` move unchanged to the top of the All findings tab, where their buttons filter the
list below them. Nothing is lost: the tier table, the "No recorded owner" row, and the bar.

### 2. Start here: priorities first

Order inside `#start`:

1. `partial_view` (unchanged).
2. Priorities:
   - With a brief: `brief_panel`, every conclusion folded (today the first opens). The folded line already shows
     title, the "Seen" preview and the finding count. Under the cards, when tier-1 resources are not cited by any
     decision: "1 more resource failing, nobody alerted, not in these conclusions: arv-flow-failing" with each name
     linking to its finding row.
   - Without a brief: "Do these first" (the existing list, unchanged), in this position.
3. One "Lower priority" line: counts of open findings in tiers 4, 5 and 0 with the monthly idle cost when there is
   one, linking to Cost and All findings. Example: "Lower priority: 18 configuration, 4 idle (about $49 a month),
   7 can't check. Cost · All findings".
4. The existing two columns, with Do these first removed from the left: left gets Workloads at risk; right keeps
   What this review read, hygiene and owners.

With a brief, Do these first is no longer on Start here. It stays as the To do tab, which is the same list.

### 3. Docs and tests

- `SKILL.md`: the paragraph that describes the page opening and the Start here bullet.
- Tests (`tests/scripts/test_account_review.py`):
  - new: every tier-1 resource on the demo fixture is cited or named in the uncited line; `arv-flow-failing` is named.
  - new: with a brief Start here has no "Do these first"; without one it has it before Workloads at risk.
  - new: the header status line counts resources per tier as `verdict` does, and its tier-1 item carries Ask why.
  - changed: tests that read the harm table from the header read it from the All findings panel; the test that
    expected the first conclusion open expects all folded; tests that located the brief by "Do these first" locate
    it by the section's end.
- Measure again with the same Playwright script and record the before/after table in this file.

## Review (subagent, before the build) and what changed

1. `docs/screenshots/record-demo.cjs:102` points at `table.summary tbody tr` in the header. Point it at the status line.
2. Folded conclusions do not print. Open every conclusion on `beforeprint`; without JavaScript a native
   `<details>` still opens on click.
3. A notes file with a question and no decisions is truthy: the fallback must test `brief["decisions"]`, not the
   brief. Such a page shows Do these first and the owner question.
4. Uncited tier-1 resources are matched by ARN (`cites` are `"RULE arn"`). The tier-1 set is the open findings;
   a cite of a baselined finding counts. Under `--scope`, `build` already refuses out-of-scope cites.
5. The status line uses `verdict`'s words per tier, with its "(N deferred by a decision)" suffix: tier 3 says
   "an alert route exists, delivery not verified", not "alarm routed". One helper serves both.
6. `render.summary` (the agent's Markdown) keeps both "What the agent concluded" and "## Do these first". Deliberate:
   it is the agent's input, not the owner's page, and the agent is told to keep the report's tier.
7. Tests that change: the Ask why test that splits the header on `<tr class="t1">`; the header caption and idle-row
   test; the two tests that split on "Do these first"; the test that expects the first conclusion open.

The tier table keeps its rows but loses its Ask why button: the status line carries it, so the page still has one.

## Result

Built on `feat/start-here-priorities`. Same Playwright measurement, demo fixture with its notes (px from the top):

| Element | Before 1366 × 768 | After | Before 390 × 844 | After |
| --- | ---: | ---: | ---: | ---: |
| Tab bar | 493 | 186 | 1,607 | 293 |
| First conclusion | 648 | 340 | 1,932 | 617 |
| Third conclusion | 1,176 | 504 | 2,962 | 922 |

Without notes, Do these first starts at 377 (desktop) and 597 (phone); before, it was at 1,476 and 3,399.
All three conclusions and the uncited line (`arv-flow-failing`) fit on the first desktop screen.

## Not changing

- Tabs (nine stay; merging To do into Findings and trimming tabs is a later step).
- Well-Architected links (later, close fits only).
- `render.summary` (the agent's Markdown): it already lists every tier-1 resource and Do these first.
- Findings, tiers, ranking, the agent panel, `serve.py`.
- The README screenshots: retake after the layout settles.

## Risks

- The README walkthrough says "open the third conclusion … click Ask why at the end of its evidence row": still true.
- Folding the first conclusion hides its Check command one click deeper. The fold line keeps title and evidence.
- Someone who used the header table to filter findings now does it from the status line or the All findings tab.
