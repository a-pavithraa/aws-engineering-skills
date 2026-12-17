# AI decision support for AWS account reviews

**Design proposal · 12 December 2026**

For maintainers of [aws-account-review](../../skills/aws-account-review/SKILL.md). The [original design](../decisions/account-review.md) explains the read-only boundary.

An owner opening the report should be able to answer five questions without starting a chat.

1. Which workload needs attention first?
2. What choice do I need to make, and what could happen if I wait?
3. Which evidence supports the recommendation?
4. What would change the recommendation?
5. How will we know whether the action worked?

**Start with the existing brief.** The skill already supports three cited recommendations and a question for the owner, but no fixture exercised them. P0 fills that path and adds conditional next steps and verification to it. Everything else waits for an owner to need it; see [Not now](#not-now).

## What the skill can do today

[The reviewer](../../skills/aws-account-review/scripts/review.py) computes findings, tiers, coverage and cost estimates offline. [The renderer](../../skills/aws-account-review/scripts/render.py) builds the report. Explain, Suggest a fix and Ask let a reader explore an individual finding when an agent is connected.

For an agent-assisted review, use the existing workflow.

1. Ask which workload customers would notice failing at 2 a.m. and who would respond. Record unknowns if the owner has no answer.
2. Run `review.py` with `--summary` and `--evidence`. Read the summary and compact evidence. The default evidence covers three grouped workloads. Check the summary for urgent findings outside those groups.
3. Write `notes.json` following the evidence file's `write` instructions. Include up to three `decisions`, one optional `question` and workload `notes`. Use the same recommendations in chat and the report.
4. Render again with `--notes`, keeping the snapshot, scope, baseline and security inputs unchanged. Verify that **Start here** shows the brief and its links open the cited findings.

The decision fields are `title`, `observed`, `matters`, `unknown`, `check`, `cites` and `author`, plus optional `branches` (up to three `{if, then}`: what each result of the check leads to) and `verify` (how the owner will know the action worked). The validator checks field names, finding IDs, lengths and command format. The agent must still verify the prose against the evidence. A proposed command is never proof that a check ran.

## What a decision should look like

### Reconcile orders before replaying messages

The [admin](../../tests/fixtures/account-review/snapshots/admin.json) and [restricted](../../tests/fixtures/account-review/snapshots/client_shaped.json) fixtures both show this case on 5 December 2026.

| What the owner needs | What the report should say |
| --- | --- |
| Observation | `arv-orders-dlq` held three messages. The worker recorded 18 errors in 18 invocations over 3–5 December. Neither queue had an alarm. |
| Recommendation | Ask the orders owner to reconcile the affected messages with completion records before considering replay. |
| Trade-off | Waiting may delay orders. Replaying completed work may duplicate it. |
| Confidence | The backlog and error counts are observed. The evidence cannot connect each invocation to a specific order or establish a shared cause. |
| First check | Refresh the queue depth using the read-only check from `DLQ_HAS_MESSAGES`. It establishes whether messages remain. |
| If messages remain | Confirm which operations completed and whether repeating an operation is safe. Keep replay pending until the owner decides. |
| If the queue is empty | Reconcile the original messages anyway. They may have expired or been removed. |
| Verification | Account for all three messages, confirm successful processing under fresh traffic and verify alert delivery separately. |

Link the card to `DLQ_HAS_MESSAGES`, `DLQ_NOT_OBSERVED`, `SQS_NOT_OBSERVED` and the worker's `LAMBDA_ERRORS`, each on its own resource. A single investigation can cover several findings while preserving separate decisions for each one. Only an explicit owner choice can create or change a baseline entry.

The [admin brief](../../tests/fixtures/account-review/notes/admin.json) writes this card as a `notes.json` decision, with the two queue outcomes as `branches` and the last row as `verify`.

## Where the agent could add value

Only Start here is built. The other rows are guidance for the agent's reply, not report features.

| Report section | Agent behavior |
| --- | --- |
| Start here | Present up to three decisions. Keep the reviewer's tiers and use confirmed business context to order choices within a tier. Show remaining urgent items. |
| To do | Group work by dependency and owner. Explain which tasks can proceed independently and which need a prior decision. |
| Monitoring | Distinguish an absent alarm, a configured route, delivery to a destination and acknowledgement by a responder. |
| Workloads | Present competing explanations, a check that distinguishes them and the next action for each result. |
| Cost | Compare estimated opportunities, dependencies, service risks and billing evidence. |
| Security | Explain imported findings in workload context. Show missing scan coverage explicitly. |
| All findings | Suggest investigate, fix, retain or defer. Keep suggestions separate from saved owner decisions. |
| Can't see | Identify each blocked decision and the smallest missing observation that would resolve it. |
| Decisions | Show the owner's choice, due date, reason, outstanding risk and verification criteria. |
| Since last review (proposed) | Separate new, recurring, resolved and unverified findings. Flag expired decisions and changes in coverage. |

### Use business context without changing observed severity

Use what the owner confirms (critical workflows, environment, responders, maintenance windows, recovery constraints and cost goals) in the reply and its decisions, and say who said it and when. Treat a resource creator as a contact lead until ownership is confirmed.

For example, if the owner names order processing as critical, put its Tier 1 decision first. Keep the other Tier 1 findings and the underlying counts.

### Investigate before proposing a fix

In the admin fixture, `arv-failing` recorded 43 errors in 43 invocations. Its stream mapping allows unlimited retries and has no failure destination. A repeatedly failing record could delay later work. A shared dependency failure could also explain the errors.

Check whether the same record recurs in the available logs. If it does, inspect backlog age and plan recovery that preserves the record. If different records show a common error, investigate that dependency first. If identifiers are unavailable, keep both explanations open. Verify that processing advances under fresh traffic.

## Cost decisions

The two fixtures show the same **$48.69 per month** in estimated opportunities. The estimates use us-east-1 prices for resources in us-west-2. Compare the two load balancers first. Identical dollar amounts lead to different decisions.

| Candidate | Monthly estimate | Decision before including it in a plan |
| --- | ---: | --- |
| `arv-lb-empty` | $16.43 | Requests still arrive. Identify callers and confirm whether service should be restored. |
| `arv-lb-idle` | $16.43 | Zero bytes were recorded, but creation was on 4 December. Confirm launch plans. A 90-day query provides very little history for a one-day-old resource. |
| `arv-provisioned` | $12.15 | Review peak demand and latency requirements. The estimate covers unused capacity out of a $13.50 allocation. |
| `arv-idle-eip` | $3.60 | Confirm partner allowlists and recovery dependencies. |
| `arv-idle-volume` | $0.08 | Confirm data retention requirements. The small estimate warrants little investigation time. |

The admin billing query returned no spend rows for September through November. Several resources were created in December. The restricted review did not collect spend. Neither report establishes a bill reduction.

When the agent quotes a subtotal, it copies the amounts from the report and counts each opportunity once, including when an imported recommendation overlaps a local estimate. The idle load balancer and the unused provisioned capacity together are $28.58 a month. Use the stages below in the wording; they need no new fields.

| Savings stage | Required evidence |
| --- | --- |
| Potential | A rule or imported recommendation with a pricing basis and assumptions |
| Validated | Comparable usage, applicable prices and confirmed operating constraints |
| Approved | An owner accepts a specific change and its operational risks |
| Realized | Post-change charges compared with a comparable period, accounting for traffic and price changes, with service health checked |

Show unknown amounts as unknown. Keep the stages separate so the same opportunity is never summed across stages.

## Verify outcomes across reviews

This is guidance for the agent when it compares two summaries, as SKILL.md already asks. Nothing stores history yet. Match by account, region, scope, rule and resource identity. Check collection windows, rule versions and permissions before interpreting a difference. Keep observation, owner decision and verification status independent.

| Earlier observation | Later evidence | Conclusion |
| --- | --- | --- |
| Function failing without an alarm | Alarm now routes, errors continue | Monitoring improved. Processing remains impaired. |
| Messages waiting | Queue empty, no completion records | Recovery unverified. |
| API returning server errors | API inventory denied | Retain the prior decision as unverified. |
| Owner approved removal | Complete inventory confirms absence | Removal verified. Check billing separately. |
| Risk accepted until a date | Failure persists after expiry | Reopen the decision and retain its history. |

**Access regression test.** The admin report sees five Tier 1 resources. The restricted report sees four and records eight unreadable operations, including API Gateway inventory. These are different views of the fixture account. The difference provides no evidence of recovery. In a restricted export, explain the coverage gap without disclosing privileged resource names or prior admin-only evidence.

## Implementation plan

Keep the offline report usable without an agent. Python owns counts, dates, tiers, prices and arithmetic. The agent interprets evidence and proposes options. The owner makes decisions. Store private inputs and outputs outside source control.

### P0, built

| Deliverable | Where | Acceptance test |
| --- | --- | --- |
| Optional `branches` and `verify` on each `notes.json` decision. Old notes stay valid and unknown fields are still refused, so no version field is needed. | `load_brief` in `review.py`, `brief_panel` in `render.py`, the evidence file's `write` rules, SKILL.md | `test_bad_decisions_are_refused` |
| A brief for each fixture: the orders backlog, the failing stream consumer and the refused EventBridge rule, each with conditional next steps and a verification. Counts match each snapshot (43 and 38 errors for admin, 44 and 39 for restricted). | [`tests/fixtures/account-review/notes/`](../../tests/fixtures/account-review/notes/) | `test_fixture_briefs_link_every_decision_to_its_findings`: three decisions render, every citation opens its finding, tiers are unchanged |

No branch authorizes a change or saves a decision. The report still renders without notes.

### Handoffs

Carry workload, region, time window, approved scope, evidence references and the unanswered question into each handoff. Use `aws-investigation` for diagnosis, `aws-billing-and-cost-management` for billing, and `aws-well-architected-review` for architecture. For an authorized infrastructure repository, prepare a Terraform proposal and tests with the relevant Terraform skill and [team harness](../../skills/aws-iac-team-harness/SKILL.md). Keep AWS changes in the owner's deployment workflow. Obtain approval before billable queries or workload invocations.

### Not now

Each item waits until an owner needs it. Each new file is another schema to validate and migrate.

| Idea | Why it waits |
| --- | --- |
| `context.json` for business context | The answer to the 2 a.m. question goes into the agent's reply and decisions. Build it when an owner's context must survive between reviews. |
| `decisions.json` | It would be a third place for decisions next to `notes.json` and `baseline.json`. The optional fields cover proposals. |
| `history.json` and automatic comparison | Matching resources across rule versions and access levels is the hard part. The agent compares two summaries today. Build it after a real second review. |
| Cost calculator | The agent can quote a subtotal from the report's amounts. The savings stages belong in the wording. |
| Decision controls (Investigate, Assign owner, Defer, Verify outcome) | The report already drafts baseline decisions. |
| Evidence for standalone urgent resources | The admin API (Tier 1, not in a workload) is outside the three evidence groups. The agent reads it from the summary. Extend the selection when that proves to miss things. |
| Audience views and remediation proposals | No reader has asked for them. |
| Rollout metrics | The skill has no telemetry. A false recovery or a disclosure across access levels is still a release blocker. |
