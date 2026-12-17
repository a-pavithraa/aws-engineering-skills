# AWS account report review

12 December 2026 · Working tree based on `46446b2`

## Release recommendation

Keep the report available for investigation. Resolve the misleading verdicts, unsafe cleanup recommendations and decision export before using it to sign off an account or maintain a team's exception history.

The strongest feature is the path from a failing workload to the evidence, probable owner, read-only check and next decision. Keep the offline snapshot, explicit coverage gaps and ability to open a finding without an AWS session. The main risk is that the headline can be more certain than the evidence underneath it.

## Evidence

I generated HTML, JSON and Markdown from the two [redacted snapshots](../tests/fixtures/account-review/snapshots). I exercised all nine tabs in Chromium, measured the landing page at desktop and phone widths and tested the baseline export logic with synthetic decisions. Both snapshots cover the same fixture account in us-west-2 on 5 December 2026.

| Report | Open findings | Recent failures without a verified alert route, by resource | Unreadable API operations | Idle findings |
| --- | ---: | ---: | ---: | ---: |
| Admin | 44 | 5 | 0 | 7 |
| Restricted | 43 | 4 | 8 | 9 |

The lower total in the restricted view is particularly instructive. An API disappears from view while two queues gain idle labels. The developer needs to know which conclusions changed because the evidence changed.

## Report issues and regression cases

F and I estimate frequency and impact on a 1–10 scale within the affected workflow. Scores are judgment calls, not production telemetry.

| Finding | F | I | F × I |
| --- | ---: | ---: | ---: |
| R1. Summary can deny recorded failures | 6 | 9 | 54 |
| R2. Reduced access creates idle and deletion recommendations | 6 | 9 | 54 |
| R3. A hidden finding is declared fixed or gone | 6 | 8 | 48 |
| R4. Copy baseline drops existing decisions | 9 | 8 | 72 |
| R5. Topic activity is described as proof of an alert reaching someone | 8 | 8 | 64 |

### R1. Separate observations from outstanding work

[verdict()](../skills/aws-account-review/scripts/render.py#L838) uses only open findings. It also checks tier 2 before tier 3. With the eight tier 1 findings deferred in the restricted fixture, the Markdown opens with “No failures, but 9 running resources with no alarm.” The next paragraph counts one failed resource with an alarm route. Deferring tiers 1–3 produces “No failures, and every running resource has an alarm” despite two unresolved checks and eight unreadable operations.

**Acceptance test.** Run both cases and a case with no baseline. Observed failures must stay constant when the baseline changes. Count open, deferred and unverified conditions separately. A positive coverage claim must require evidence for the entire stated population.

### R2. Withhold cleanup advice when stack membership is unknown

[idle()](../skills/aws-account-review/scripts/review.py#L913) appends a caveat but still assigns IDLE. Compare `arv-stack-queue` and `arv-desk-stack-queue`. The admin report identifies missing DLQs. The restricted report cannot describe stacks and suggests deletion after owner confirmation. The top table says these resources have no stack.

**Acceptance test.** Remove CloudFormation visibility while leaving queue metrics unchanged. Show the inactivity observation and unknown ownership, retain independently supported configuration findings and withhold deletion advice. Restoring access should restore the known stack association.

### R3. Keep decisions when visibility is lost

Record the admin report's `APIGW_5XX` finding for `arv-http-api` with a future expiry. Pass that baseline to the restricted snapshot. The [review builder](../skills/aws-account-review/scripts/review.py#L1859) passes only FAIL results into baseline matching. The [Decisions tab](../skills/aws-account-review/scripts/render.py#L1532) tells the owner to remove the unmatched entry because the resource is fixed or gone. The snapshot explicitly denies API enumeration.

**Acceptance test.** Preserve this entry as unverified. Repeat with an unrelated region in the same baseline. Only recommend removal when the relevant inventory and checks were available in the same scope.

### R4. Preserve existing decisions when exporting

Load a future-dated `LAMBDA_ERRORS` decision for `arv-failing`. The Decisions tab displays one loaded decision. [The export function](../skills/aws-account-review/scripts/render.py#L355) returns zero entries until a draft is added. Add a decision for `LAMBDA_NOT_OBSERVED` and it returns just that new row. Following the page's save instructions would overwrite the prior decision.

**Acceptance test.** Load A, add B, export, then reload. A and B must survive with dates, reasons and owners intact. An untouched export must preserve A. For a scoped report, offer a clearly labeled changes-only export with a merge operation so the browser does not need unrelated teams' private decisions.

### R5. Distinguish a configured route from delivery

The [summary table](../skills/aws-account-review/scripts/render.py#L19) says an alarm reached a confirmed subscriber. For `arv-worker` the restricted snapshot shows 18 errors in 18 invocations. Subscribers were unreadable. [The route logic](../skills/aws-account-review/scripts/review.py#L819) found 11 deliveries across the whole topic from any alarm. None of that attributes a notification to this incident.

**Acceptance test.** Give two alarms the same topic and provide aggregate deliveries only. Show “Alert route found. Delivery for this failure is unverified.” Reserve delivery claims for evidence attributable to that alarm. Use “No alert route found in this review” where external monitoring is outside coverage.

## Suggested first screen

For the restricted snapshot, a more useful opening would be

> **4 resources failed recently with no alert route found.** One more failed resource has an alert route. Delivery for that failure is unverified.
>
> **Partial coverage.** Eight API operations were unreadable. API Gateway inventory and some stack memberships are unknown. Spend and security were not assessed.
>
> **Investigate arv-failing.** All 44 invocations recorded in the review window failed. Last seen 5 December. Inspect the failed requests and retry outcomes. Confirm the owner with sandbox-admin, the recorded creator.

Then offer **Open evidence**, **Copy read-only check** and **Assign follow-up**. A follow-up should stay visible until resolved. Deferring a finding should be a separate, explicit choice.

The first recommended action began at about 639 px on a 1366 × 900 viewport and 1,748 px on a 390 × 844 viewport. Move the short verdict, coverage warning and first action above the full tier table. Collapse the table on phones. Group multiple symptoms for one resource under one investigation, keeping the individual checks available. Preserve the complete findings list for specialists.

## Harness follow-up

The latest changes passed 288 targeted Python tests, including account review, baseline matching, installation, routing runner, deployment verification, CI and selected render tests. The previous dev/prod collision is fixed for differently named files. The ECS probe now uses Terraform outputs. The renderer rejects unsupported answers with guidance on setting external references after render.

Two narrower cases merit tests.

- **H1 · F 3 × I 8 = 24.** [check.py](../skills/aws-iac-team-harness/scripts/check.py#L256) identifies environments by filename stem. `env/dev.tfvars` and `envs/dev.tfvars` in one root both become `infra [dev]`. Use the root-relative path or fail clearly on collisions.
- **H2 · F 3 × I 5 = 15.** [The routing runner](../tests/fixtures/triggering/run.py#L49) accepts any result event when the process exits zero. Test a result with `is_error: true` and no skill calls. A negative routing case should report an execution error.

This was an offline review. It did not exercise live AWS, paid model sessions, a real deployment or the entire network-dependent suite.
