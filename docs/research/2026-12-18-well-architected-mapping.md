# Can the review's rules map to Well-Architected pillars and best practices?

Date: 2026-12-18. Scope: research only; no code changed. Subject: the 43 rules in `skills/aws-account-review/references/coverage.md` (one row each). I did not diff that list against `RULES` in `scripts/review.py`. Sources are AWS primary pages only; every URL is in "Sources" at the end. Items marked **UNCONFIRMED** could not be checked on a primary page. Items marked **(judgement)** are my own mapping.

## Question

1. What is the current Well-Architected Framework version, and what ID format do questions and best practices use?
2. For each rule, which pillar and best practice (BP) fits best, and which Serverless Lens section helps?
3. Per pillar, how many best practices could a read-only API snapshot show, and how many cannot?
4. Which read-only `wellarchitected` API calls read an existing workload's answers and risks, and what do they cost?
5. Do AWS Config conformance packs or Trusted Advisor already map checks to BP IDs we could reuse?

## Summary

1. **Current version.** The framework was updated on **2026-11-16** (release notes: "Framework update (11-16-2026)"). It was consolidated into one document with new capability groupings. The ID format did not change: pillar code, two-digit question number, then `-BPnn`, for example `REL06-BP01`. Wording of some BP titles did change, so pin the date when you cite a title.
2. **Question counts changed.** Current questions per pillar: OPS01–OPS07 (7), SEC01–SEC11 (11), REL01–REL13 (13), PERF01–PERF05 (5), COST01–COST10 (10), SUS01–SUS04 (4, see UNCONFIRMED). Older versions had different question counts (UNCONFIRMED: I did not read the old pages for counts). Do not reuse older IDs without checking.
3. **Mapping.** Of the 43 rules, 26 fit a Reliability BP best, 6 Cost, 5 Performance, 2 Operational Excellence, 2 Security, 2 Sustainability. Eleven have a strong fit, mostly "an alarm reaches someone" (REL06-BP03). Thirty are partial. Two have only a weak fit (`LAMBDA_RUNTIME`, `CLOUDTRAIL_DUPLICATE`).
4. **Serverless Lens.** The Lens has no BP IDs. Its useful sections are "Failure management" (dead-letter queues, stream error controls) and "Monitoring" (Lambda concurrency metrics). Its date is 2022-07-14.
5. **Overlaps.** AWS Config's Reliability and Security conformance packs use their own control IDs (`REL-6`, `SEC-4`), not BP IDs. Trusted Advisor's link to the Well-Architected Tool maps checks to the framework, but I found no check-to-BP ID table. Neither can be reused as a BP ID map without more work.

### Recommendation

**Yes, tag each rule with a pillar and BP ID, but as an "evidence for" link, not a score.**

- Store one primary BP per rule, plus a fit grade (strong, partial, weak, none). Partial and weak fits are common here. Show them as partial.
- A by-pillar view should show rule counts per pillar and a fixed "not observable from a snapshot" list per pillar (section 3). Do not compute a pillar score.
- The by-pillar view will look lopsided: 26 of 43 rules sit under Reliability, mostly monitoring. Say that in the view. Do not imply the review covers the other pillars.

**The report should NOT claim:**

- That a BP is met, passed, or failed. A quiet rule means "no finding in this snapshot," not "the BP is satisfied."
- That the review is a Well-Architected review, or that a pillar is "covered" or "scored." The framework says reviews are conversations, not audits (framework welcome page).
- That the IDs come from the Well-Architected Tool. They are our mapping (judgement), and the Tool does not return BP IDs in the fields I read (section 4).
- Any count of "how many BPs a snapshot can observe" as a fact. The counts in section 3 are from a sample and are labelled that way.
- That the Config or Trusted Advisor mappings are equivalent to ours. They use different IDs and cover different checks.

Use the Well-Architected Tool API, if at all, only as a second source: the owner's self-reported risk next to what the snapshot shows.

---

## 1. Current framework version and ID format

- **Version and date.** The framework page says "Last updated: November 16, 2026." The release notes list a "Framework update (11-16-2026)" that consolidated the six pillar whitepapers into one document, added "Cloud Foundations" and "Cloud Workloads," and "updated nearly all best practices to a new standardized format." Today is 2026-12-18, so this is the current version as the primary page shows it.
- **Previous versions.** The release notes link older releases: 2024-11-06 (v13), 2024-06-27 (v12), 2023-10-03 (v11), and earlier.
- **ID format.** Question pages show a question ID and BP IDs in the form `REL06-BP01`. Examples on current pages: `REL06-BP01 Monitor all components for the workload (Generation)`, `SEC04-BP01 Configure service and application logging`, `OPS01-BP04 Develop distributed tracing`. A 2024 page (`2024-06-27/framework/rel-06.html`) uses the same `REL06-BP01` form, so the format is stable across versions.
- **Structure.** Each pillar has "capabilities," groups of related BPs. Pillar pages link to question pages (`rel06.html`, `ops01.html`, and so on). Capability titles are not IDs.
- **Question list, confirmed from the pillar pages:**

| Pillar | Questions confirmed | Source |
| --- | --- | --- |
| Operational excellence | OPS01–OPS07 (7) | operational-excellence.html links |
| Security | SEC01–SEC11 (11) | security.html links |
| Reliability | REL01–REL13 (13) | reliability.html links |
| Performance efficiency | PERF01–PERF05 (5) | performance-efficiency.html links |
| Cost optimization | COST01–COST10 (10) | cost-optimization.html links |
| Sustainability | SUS01–SUS04 (4) | sustainability.html names "four capabilities"; SUS01–SUS04 pages load |

- **Sustainability.** SUS01–SUS04 pages load and list BPs. SUS05 and SUS06 did not load (the fetch returned only the site title both times). The pillar page names four capabilities. That suggests four questions now, but **UNCONFIRMED**: the absence of SUS05/SUS06 is inferred, not read.
- **Pillar set.** The six pillars are confirmed on `workloads.html`: operational excellence, security, reliability, performance efficiency, cost optimization, sustainability.

---

## 2. Per-rule mapping

Fit grades (judgement, from the BP text I read or, where marked, from the BP title only):

- **Strong:** the BP describes the same condition the rule checks.
- **Partial:** the BP covers the same concern, but the rule checks a narrower or different thing.
- **Weak:** the BP is only in the same area.
- **None:** no BP fits.

BP titles are from the current pages. "Title only" means I read the title on the question page, not the BP body.

| # | Rule | Primary BP (title) | Fit | Other BP | Serverless Lens section | Note |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `LAMBDA_NOT_OBSERVED` | REL06-BP03 Send notifications with real-time processing and alarming | Strong | REL06-BP01 | Monitoring (CloudWatch Lambda metrics; no alarm guidance) | BP says alarms should reach the right people or automation |
| 2 | `LAMBDA_ERRORS` | REL11-BP01 Monitor all components of the workload to detect failures | Partial | REL06-BP02 | Monitoring | BP is about detecting failures, not an error-rate threshold |
| 3 | `LAMBDA_THROTTLES` | REL11-BP01 | Partial | REL05-BP02 Throttle requests | Monitoring (concurrency metrics) | |
| 4 | `LAMBDA_TIMEOUT_PRESSURE` | PERF02-BP03 Configure and right-size compute resources | Partial | | | Timeout is a configured size |
| 5 | `LAMBDA_RUNTIME` | PERF05-BP04 Keep your workload and services up-to-date | Weak | | Change management: "There are no operational practices unique to serverless applications" | No BP names runtime lifecycle. Title only |
| 6 | `LAMBDA_ASYNC_FAILURE` | REL05-BP04 Fail fast and limit queues | Partial | REL05-BP03 | Failure management: dead-letter queue, or on-failure destination | Lens is the better source |
| 7 | `LAMBDA_TRACING` | OPS01-BP04 Develop distributed tracing | Strong | OPS01-BP01 | | BP covers Lambda through the ADOT layer |
| 8 | `LOG_RETENTION` | COST03-BP03 Enforce data retention policies | Partial | SEC04-BP01 | | Retention is the cost side. SEC04-BP01 covers "set retention deliberately" |
| 9 | `SQS_DLQ` | REL05-BP04 | Partial | | Failure management: DLQ | |
| 10 | `DLQ_NOT_OBSERVED` | REL06-BP03 | Partial | REL11-BP01 | Failure management: DLQ "to retain, investigate, and retry" | |
| 11 | `SQS_NOT_OBSERVED` | REL06-BP03 | Strong | REL06-BP02 Define and calculate metrics | | |
| 12 | `DLQ_HAS_MESSAGES` | REL11-BP01 | Partial | REL05-BP04 | Failure management | |
| 13 | `SQS_MESSAGE_AGE` | REL05-BP04 | Partial | REL06-BP02 | | BP text names "manage queue backlogs" |
| 14 | `ECS_NOT_OBSERVED` | REL06-BP03 | Strong | | | |
| 15 | `ECS_UNSTABLE` | REL11-BP03 Automate healing on all layers | Partial | REL11-BP01 | | |
| 16 | `ECS_NO_LOGS` | SEC04-BP01 Configure service and application logging | Strong | OPS01-BP01 Develop application telemetry | | BP says logs from every component. Its masking point is why the collector keeps only names and log drivers |
| 17 | `ECS_INSIGHTS` | OPS01-BP01 Develop application telemetry | Partial | REL06-BP01 | | BP body not read |
| 18 | `S3_LIFECYCLE` | SUS04-BP01 Eliminate unnecessary data | Partial | COST03-BP03 | | SUS04 intro names lifecycle policies |
| 19 | `ALARM_TOPIC_UNVERIFIED` | REL06-BP03 | Partial | OPS06-BP03 Define escalation paths | | Routing to people |
| 20 | `LAMBDA_PC_UNUSED` | PERF02-BP03 | Partial | COST06 "Select the correct resource type, size, and number" (capability title only) | | |
| 21 | `ELB_NO_HEALTHY_TARGET` | REL11-BP01 | Partial | REL11-BP02 Fail over to healthy resources | | |
| 22 | `ELB_NO_TARGETS` | COST03-BP02 Implement efficient resource lifecycle management | Partial | | | Unused resource |
| 23 | `ELB_NOT_OBSERVED` | REL06-BP03 | Strong | | | |
| 24 | `EVENTS_FAILED` | REL11-BP01 | Partial | | | |
| 25 | `EVENTS_NOT_OBSERVED` | REL06-BP03 | Strong | | | |
| 26 | `EVENTS_TARGET_NO_DLQ` | REL05-BP04 | Partial | REL05-BP03 | Failure management: DLQ | |
| 27 | `CONNECT_FAILURES` | REL11-BP01 | Partial | | | |
| 28 | `CONNECT_NOT_OBSERVED` | REL06-BP03 | Strong | | | |
| 29 | `CONNECT_FLOW_LOGS` | SEC04-BP01 | Partial | OPS01-BP01 | | Flow logging |
| 30 | `SFN_FAILED` | REL11-BP01 | Partial | | | |
| 31 | `SFN_NOT_OBSERVED` | REL06-BP03 | Strong | | | |
| 32 | `APIGW_5XX` | REL11-BP01 | Partial | | | |
| 33 | `APIGW_NOT_OBSERVED` | REL06-BP03 | Strong | | | |
| 34 | `STREAM_ITERATOR_AGE` | REL05-BP04 | Partial | REL06-BP02 | Failure management: maximum record age | Backlog |
| 35 | `STREAM_NO_FAILURE_HANDLING` | REL05-BP03 Control and limit retry calls | Partial | REL05-BP04 | Failure management: maximum retry attempts, maximum record age, DLQ on failure, bisect batch | Lens lists the exact controls |
| 36 | `S3_LIFECYCLE_GAPS` | SUS04-BP01 | Partial | COST03-BP03 | | |
| 37 | `CLOUDTRAIL_DUPLICATE` | None strong. Closest COST03-BP02 | Weak | SEC04-BP01 (logging) | | No BP covers paying twice for the same logs |
| 38 | `APIGW_CACHE_UNUSED` | COST03-BP02 | Partial | PERF02-BP03 | | |
| 39 | `DDB_CAPACITY_UNUSED` | PERF02-BP03 | Partial | COST06 (title only) | | Provisioned capacity sizing |
| 40 | `KINESIS_SHARDS_UNUSED` | PERF02-BP03 | Partial | COST06 (title only) | | |
| 41 | `ALARM_ORPHANED` | REL06-BP06 Regularly review monitoring scope and metrics | Partial | COST03-BP02 | | Stale alarms |
| 42 | `TAG_MISSING` | COST02-BP01 Implement granular resource tagging for workload cost allocation | Strong | | | |
| 43 | `IDLE` | COST03-BP02 | Partial | COST03-BP01 Track resources over their lifetime (title only) | | |

**Counts (from the table above):**

- Fit: 11 strong, 30 partial, 2 weak (rows 5 and 37). No row has no fit at all. Recount if you change a grade.
- Primary pillar: Reliability 26, Cost 6, Performance 5, Operational excellence 2, Security 2, Sustainability 2. Total 43.

**Rules with no good BP:** `LAMBDA_RUNTIME` (only PERF05-BP04 by title), `CLOUDTRAIL_DUPLICATE` (no cost BP about duplicate logs). `LAMBDA_TIMEOUT_PRESSURE` is partial at best.

**Where the Serverless Lens is more specific.** The Lens has no BP IDs, so it cannot be cited as `SERVERLESS-…`. Its sections give concrete controls for:

- dead-letter queues and on-failure destinations (`LAMBDA_ASYNC_FAILURE`, `SQS_DLQ`, `DLQ_NOT_OBSERVED`, `EVENTS_TARGET_NO_DLQ`);
- stream error controls (`STREAM_NO_FAILURE_HANDLING`, `STREAM_ITERATOR_AGE`);
- Lambda concurrency metrics (`LAMBDA_THROTTLES`).

The Lens is dated 2022-07-14. I did not find a newer edition. **UNCONFIRMED** whether a newer Lens exists.

---

## 3. Per pillar: what a read-only snapshot can and cannot observe

**Method.** Each BP was read as "could a read-only API show the fact that this BP needs?" The fact can be a setting, a resource, a metric, or a log. Yes means the whole BP is visible. Partial means part of it is visible (for example, the alarm exists, but not whether anyone reads it). No means it needs people, design, or a business definition.

**What was counted.** I read 28 question pages in full, not all 43 questions. The totals below are for those pages only. **Pillar totals are UNCONFIRMED** because I did not read every question. A full count needs one fetch per question page (about 50 more).

| Pillar | Questions read | BPs counted | Yes | Partial | No |
| --- | --- | --- | --- | --- | --- |
| Reliability | REL05, REL06, REL11 (3 of 13) | 21 | 9 | 4 | 8 |
| Operational excellence | OPS01, OPS02, OPS06 (3 of 7) | 13 | 3 | 4 | 6 |
| Security | SEC04 (1 of 11) | 2 | 2 | 0 | 0 |
| Performance efficiency | PERF02, PERF05 (2 of 5) | 10 | 3 | 4 | 3 |
| Cost optimization | COST02, COST03, COST04, COST10 (4 of 10) | 11 | 4 | 4 | 3 |
| Sustainability | SUS01–SUS04 (4 of 4 read; SUS05–06 not loaded) | 14 | 2 | 8 | 4 |

**Examples, by kind.**

- *Observable (yes):* an alarm exists and has an action (REL06-BP03); tracing is enabled (OPS01-BP04); log groups exist and their retention is set (SEC04-BP01); a resource has cost tags (COST02-BP01); a queue has a redrive policy (REL05-BP04); scaling policies exist (PERF02-BP04); dashboards exist (OPS02-BP02).
- *Partial:* the alarm exists but nobody is subscribed (REL06-BP03); the asset is tagged but the tag is wrong (COST02-BP01); a lifecycle rule exists but not for every bucket (SUS04-BP01).
- *Not observable (no):* KPIs are defined from business outcomes (OPS02-BP01); escalation paths are agreed and rehearsed (OPS06-BP03); an availability target is set (REL11-BP07); failover is rehearsed (REL12, not read); emergency levers are exercised (REL05-BP07); analysis of logs or metrics is done (OPS02-BP03 to -BP05); data-transfer modeling (COST04-BP02); energy-efficient architecture choices (SUS03-BP01, SUS03-BP03).

**Honest limits of this count.** "Yes" can hide a gap. A snapshot shows a retention setting, not whether anyone reviewed it. Most "partial" rows are where a rule already checks part of the BP. The rule set is biased toward Reliability because the review was built around alerts and idle spend.

---

## 4. Well-Architected Tool API: read-only calls for workload answers and risks

**Access levels.** Confirmed from the IAM actions reference (`list_wellarchitected.html`). The Actions table lists each action's access level right after its name. IAM resource types are **UNCONFIRMED** from that table.

| API call (HTTP) | IAM action | Access level | What it returns (confirmed fields) |
| --- | --- | --- | --- |
| `ListWorkloads` (`POST /workloadsSummaries`) | `wellarchitected:ListWorkloads` | List | `WorkloadSummaries`: `WorkloadId`, `WorkloadArn`, `WorkloadName`, `Owner`, `Lenses`, `RiskCounts`, `PrioritizedRiskCounts`, `ImprovementStatus`, `UpdatedAt`, `Profiles`. Paged, max 50 |
| `GetWorkload` | `wellarchitected:GetWorkload` | Read | Workload detail (not read) |
| `ListLensReviews` | `wellarchitected:ListLensReviews` | List | Lens reviews per workload (response not read) |
| `GetLensReview` | `wellarchitected:GetLensReview` | Read | Lens review detail (response not read) |
| `ListAnswers` | `wellarchitected:ListAnswers` | List | Answers for a workload and lens. Its response was not read. Options: milestone, pillar ID, paging |
| `GetAnswer` (`GET /workloads/{WorkloadId}/lensReviews/{LensAlias}/answers/{QuestionId}?MilestoneNumber=`) | `wellarchitected:GetAnswer` | Read | `Answer`: `QuestionId`, `QuestionTitle`, `QuestionDescription`, `PillarId`, `Risk`, `IsApplicable`, `Reason`, `Notes`, `Choices` (`ChoiceId`, `Title`, `Description`, `HelpfulResource`, `ImprovementPlan`), `ChoiceAnswers` (`ChoiceId`, `Status`, `Reason`, `Notes`), `SelectedChoices`, `ImprovementPlanUrl` |
| `ListLensReviewImprovements` | `wellarchitected:ListLensReviewImprovements` | List | `ImprovementSummaries`: `QuestionId`, `QuestionTitle`, `PillarId`, `Risk`, `ImprovementPlanUrl`, `ImprovementPlans` (`ChoiceId`, `DisplayText`, `ImprovementPlanUrl`). Filter by pillar and priority |
| `ListMilestones` / `GetMilestone` | `wellarchitected:ListMilestones` / `GetMilestone` | List / Read | Not read |

**Values I could confirm:**

- `Risk` valid values: `UNANSWERED | HIGH | MEDIUM | NONE | NOT_APPLICABLE`.
- `Reason` valid values (when not applicable): `OUT_OF_SCOPE | BUSINESS_PRIORITIES | ARCHITECTURE_CONSTRAINTS | OTHER | NONE`.
- Workload ID: 32 hex characters, `[0-9a-f]{32}`.
- Lens alias: the Serverless Lens is `serverless`, and its ARN is `arn:aws:wellarchitected:us-east-1::lens/serverless` (from the GetAnswer page). The framework's alias is **UNCONFIRMED**.

**Does the response contain the BP ID?** Not in the fields I read. `Choices[].ChoiceId` is the only link to a specific practice. I did not fetch a live response, so the format of choice IDs and whether they match a BP ID are **UNCONFIRMED**. Map choices to BPs by title if needed.

**Cost.** The pricing page says: "There is no additional charge for the AWS Well-Architected Tool." It does not mention API calls separately. Treat API calls as no extra charge, but that is **UNCONFIRMED** for API calls specifically. The workload's other AWS services still bill normally.

**Access needed by a collector.** Read-only IAM policy: `wellarchitected:ListWorkloads`, `GetWorkload`, `ListLensReviews`, `GetLensReview`, `ListAnswers`, `GetAnswer`, `ListLensReviewImprovements`. Keep the policy to these; the rest are write actions.

---

## 5. AWS Config conformance packs and Trusted Advisor

### AWS Config: Operational Best Practices for Well-Architected

- **Packs found.** Reliability and Security pillar packs, with the page names "Operational Best Practices for AWS Well-Architected Framework Reliability Pillar" and "... Security Pillar". I did not find an Operational Excellence, Cost, or Performance pack on the pages I read. **UNCONFIRMED** whether others exist.
- **Their IDs.** Not BP IDs. Reliability uses `REL-6`, `REL-7`, `REL-9`, and so on. Security uses `SEC-1` to `SEC-5`. Each control maps to managed rules.
- **Reliability examples (control ID, rule).** `REL-6`: `cloudwatch-alarm-action-check`, `lambda-dlq-check`, `api-gw-execution-logging-enabled`, `elb-logging-enabled`. `REL-7`: `dynamodb-autoscaling-enabled`. `REL-9`: encryption rules for backups, EBS, EFS, RDS snapshots.
- **Security examples.** `SEC-4` (detection): `cw-loggroup-retention-period-check`, `cloudwatch-alarm-action-check`, `vpc-flow-logs-enabled`, `cloud-trail-cloud-watch-logs-enabled`, `api-gw-execution-logging-enabled`. The page was truncated, so `SEC-5` is partial.
- **Pack text.** The pages say the packs are sample templates and not guarantees of compliance.
- **Reuse.** The mapping is at question level (`REL-6`), not BP level. It is useful as a cross-check for four or five of our rules (`lambda-dlq-check` as `LAMBDA_ASYNC_FAILURE`; `cw-loggroup-retention-period-check` as `LOG_RETENTION`; `cloudwatch-alarm-action-check` as the alarm-action part of the `*_NOT_OBSERVED` rules). Note that `cloudwatch-alarm-action-check` only checks whether an alarm has an action, which our routing rules go beyond.
- **Needs.** An AWS Config recorder in the account and region. **UNCONFIRMED:** Config charges for packs.

### Trusted Advisor and the Well-Architected Tool

- **Cost.** "There is no cost to integrate Trusted Advisor with AWS WA Tool, but for Trusted Advisor pricing details, see AWS Support Plans."
- **Support plan.** The workload integration is offered to "AWS Business and Enterprise Support customers" (activate-ta-for-workload page). The full Trusted Advisor check set needs a paid support plan; the exact plan list is **UNCONFIRMED** on a primary page (the Trusted Advisor page I fetched returned only a title).
- **What it maps to.** "Trusted Advisor checks are only linked to the AWS Well-Architected Framework, and not other lenses." The status checks in a workload review "map to Well-Architected best practices." The mapping is shown inside the Tool's review. **UNCONFIRMED:** whether the Tool API returns the check-to-BP link, and what the BP IDs look like.
- **Scope.** The resource definition (Workload Metadata, AppRegistry, or All) decides which resources are read. Other accounts need their own IAM role.
- **Reuse.** No check-to-BP ID table found. Do not use Trusted Advisor's mapping as a source for our BP IDs without a primary-source table.

---

## Open items (UNCONFIRMED)

1. **Sustainability SUS05 and SUS06.** Pages did not load. The four-capability wording suggests four questions now. Confirm before citing SUS05/SUS06.
2. **Full BP counts per pillar.** Section 3 counts only the 28 question pages read. A full count needs one fetch per question.
3. **BP body text.** Several rows use BP titles only (`OPS01-BP01`, `COST06`, `COST03-BP01`, `PERF05-BP04`, `ECS_INSIGHTS` row). Read those BP pages before citing them as "observed."
4. **Lens.** No newer Serverless Lens edition found. The Lens has no BP IDs.
5. **Well-Architected Tool API.** Response shape for `ListAnswers`, choice ID format, and whether a choice maps to a BP ID. Resource types per action. Lens alias for the framework.
6. **API pricing.** Whether API calls carry any charge. The pricing page only says the tool has no additional charge.
7. **Config.** Full rule list of the Security pack beyond `SEC-5`; whether the Reliability pack has an SQS DLQ rule; Config charges for packs; whether other pillar packs exist.
8. **Trusted Advisor.** Exact support plan list; whether check results expose BP IDs via API; the check catalogue.
9. **Framework date.** I read "Last updated: November 16, 2026" and the release-note entry from the framework's own pages. The AWS blog announcement did not load, so I did not cross-check it.

## Sources

Well-Architected Framework (current, updated 2026-11-16):

- https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html
- https://docs.aws.amazon.com/wellarchitected/latest/framework/release-notes.html
- https://docs.aws.amazon.com/wellarchitected/latest/framework/workloads.html
- Pillar pages: https://docs.aws.amazon.com/wellarchitected/latest/framework/operational-excellence.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/security.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/reliability.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/performance-efficiency.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/cost-optimization.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/sustainability.html
- Question pages: https://docs.aws.amazon.com/wellarchitected/latest/framework/rel06.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/rel11.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/ops01.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/ops02.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/ops06.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/sec04.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/perf02.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/perf05.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/cost02.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/cost03.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/cost04.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/cost10.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/sus01.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/sus02.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/sus03.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/sus04.html
- BP page: https://docs.aws.amazon.com/wellarchitected/latest/framework/rel06-bp03.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/ops01-bp04.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/sec04-bp01.html
- Pages that did not load: https://docs.aws.amazon.com/wellarchitected/latest/framework/sus05.html, https://docs.aws.amazon.com/wellarchitected/latest/framework/sus06.html

Historical (ID-format cross-check only; the page says it is for historical reference):

- https://docs.aws.amazon.com/wellarchitected/2024-06-27/framework/rel-06.html

Serverless Applications Lens (publication date 2022-07-14):

- https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/welcome.html
- https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/failure-management.html
- https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/monitoring.html
- https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/change-management.html

Well-Architected Tool API and IAM:

- https://docs.aws.amazon.com/wellarchitected/latest/APIReference/API_Operations.html
- https://docs.aws.amazon.com/wellarchitected/latest/APIReference/API_GetAnswer.html
- https://docs.aws.amazon.com/wellarchitected/latest/APIReference/API_Answer.html
- https://docs.aws.amazon.com/wellarchitected/latest/APIReference/API_ListLensReviewImprovements.html
- https://docs.aws.amazon.com/wellarchitected/latest/APIReference/API_ListWorkloads.html
- https://docs.aws.amazon.com/service-authorization/latest/reference/list_wellarchitected.html
- https://aws.amazon.com/well-architected-tool/pricing/

AWS Config and Trusted Advisor:

- https://docs.aws.amazon.com/config/latest/developerguide/operational-best-practices-for-wa-Reliability-Pillar.html
- https://docs.aws.amazon.com/config/latest/developerguide/operational-best-practices-for-wa-Security-Pillar.html
- https://docs.aws.amazon.com/wellarchitected/latest/userguide/activate-ta-for-workload.html
