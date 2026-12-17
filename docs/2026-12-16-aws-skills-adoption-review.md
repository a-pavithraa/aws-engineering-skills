# AWS skills adoption and reliability review

16 December 2026 · Local branch `feat/account-report-ux` at `593af61`, including the local account-review edits. The committed tree matched [the merge of PR #7](https://github.com/a-pavithraa/aws-serverless-skill/pull/7) at `73a9a2f`.

**Protect existing decisions first.** An empty checkout can cause the Terraform harness to erase a baseline. A missing baseline file can also make an account report appear to have no prior decisions. Both workflows should explain what evidence is missing and preserve earlier work.

This supplements the [developer experience review](developer-experience-review.md), [account report review](account-report-review.md) and [AI decision support proposal](design/account-review-ai-decisions.md). Earlier concerns about separate dev and prod exceptions, failed Claude installs and template revision tracking already have regression coverage.

## Findings

Frequency and impact are estimates from 1 to 10 within each workflow. Priority also considers whether the change is reversible.

| Priority | Finding | Frequency | Impact | Product |
|---|---|---:|---:|---:|
| P0 | An unverified scan can erase baseline entries | 3 | 10 | 30 |
| P1 | Team reports silently ignore explicit scope and output requests | 4 | 8 | 32 |
| P1 | A missing decision file silently starts a fresh review | 5 | 7 | 35 |
| P1 | A workload note can rely entirely on another workload's findings | 5 | 7 | 35 |
| P2 | The agent and browser use different keys to merge decisions | 3 | 8 | 24 |

### 1. Require evidence before retiring a Terraform exception

[check.py](../skills/aws-iac-team-harness/scripts/check.py#L329) supports scanning only affected roots. [baseline.py](../skills/aws-iac-team-harness/scripts/baseline.py#L97) treats unmatched entries as retired unless their root appears in a set of unverified roots. A skipped root never enters that set. The [prune precondition](../skills/aws-iac-team-harness/scripts/baseline.py#L109) checks for unverified Checkov and TFLint results but misses the no-roots result.

- **Partial check.** In a two-root fixture, selecting a change in A selected only A. Passing its successful result into the matcher classified the exception in B as retired. This produces incorrect advice. Prune performs its own full scan.
- **Empty checkout.** In a disposable directory with a synthetic baseline and no Terraform files, the actual check exited 2 with `UNVERIFIED roots` and recommended pruning. Prune exited 0, printed `removed 1 entry whose finding is gone` and left zero entries.

Require a completed scan of the applicable tool, root and environment before declaring a finding gone. If a team intentionally removes a root, provide an explicit review path for orphaned entries.

**Acceptance tests.** An empty checkout must leave the baseline byte-for-byte unchanged and exit nonzero. Checking A must make no retirement claim about B. A complete clean scan of B must still allow retirement. Test a partial environment selection too.

### 2. Respect the requested report scope

In [review.py](../skills/aws-account-review/scripts/review.py#L1953), the team-report branch returns before the single-report path applies scope or writes additional outputs. With the bundled admin fixture, combining `--scope tag:Project=does-not-exist`, `--by-tag Project` and `--json` returned 0, wrote a report for a different project and produced no requested JSON file.

**Acceptance test.** Use two teams and a narrow scope. Reject unsupported combinations before writing files or generate only in-scope reports and all requested outputs. Explain which files each mode produces.

### 3. Distinguish a missing baseline from an intentional first review

[review.py](../skills/aws-account-review/scripts/review.py#L1967) loads decisions only when the supplied path is a file. A nonexistent path supplied with `--baseline` returned 0 and showed 44 open findings and zero baselined findings on the admin fixture. A developer could mistake a typo for newly discovered work.

**Acceptance test.** Allow omission and a valid empty list. Reject missing paths, directories and malformed input before replacing a previous report. Show how many decisions were loaded, applied, expired and left unverified.

### 4. Check that workload notes cite relevant evidence

[load_notes](../skills/aws-account-review/scripts/review.py#L1825) independently validates the workload name and the existence of citations. The admin fixture accepted a note using only a finding from a resource belonging exclusively to another workload. The report attached it to the target workload.

**Acceptance test.** Reject unrelated-only evidence. Accept direct citations and documented shared dependencies. Allow account-level decisions to span workloads. Tell the agent which citation needs correction.

### 5. Use one identity for saved decisions

The [agent instructions](../skills/aws-account-review/SKILL.md#L132) say to replace a decision using ID and resource. The [browser export](../skills/aws-account-review/scripts/render.py#L427) and [baseline matcher](../skills/aws-iac-team-harness/scripts/baseline.py#L37) also include the root, which identifies account and region. This is a static instruction mismatch. No actual agent overwrite was observed.

**Acceptance test.** Start with two entries sharing a rule and resource but having different roots. Update one via each path. Both outputs must preserve the other root. Use a deterministic merge keyed by `(id, root, resource)` and keep decisions with the owner.

## Make the first useful experience easy to try

Put three example requests before the eight-skill [README catalog](../README.md).

| Developer request | What the agent should demonstrate |
|---|---|
| “Show me what this account review would tell an owner.” | Use the two bundled snapshots offline. Compare one finding across both and explain what lost visibility means. No account access required. |
| “Review this existing Terraform service without changing it.” | Identify roots and environments, preview harness changes, check an isolated copy and explain one actionable result. State what remains unverified. |
| “Create a small HTTP API and show what remains before deployment.” | Explain the template choice, unresolved inputs, local checks and precise scope of sandbox evidence. Stop before deployment. |

Evaluate a complete agent conversation. Ask the agent to explain one finding, propose a fix in an authorized repository and describe what would verify it. Score whether it distinguishes a passing local check from a verified live outcome. Repeat with reduced visibility and a pre-existing owner decision.

## Suggested pull requests

1. Protect the Terraform baseline on empty and partial scans. Include a real temporary-directory prune test.
2. Validate report options and decision inputs before writing outputs. Align agent and browser merge behavior.
3. Validate workload citations and add the offline two-snapshot walkthrough. Evaluate the agent's explanation with full and limited visibility.

## Verification scope

The focused offline run reported **167 tests passed**. It covered account review, installation, documentation, trigger-runner behavior, profiles, baseline units and three harness installer cases. The initial module invocation lacked the tests directory on the import path. The rerun used the following PowerShell commands from the repository root.

```powershell
$env:PYTHONPATH = (Resolve-Path tests/scripts).Path
uv run --offline --no-project --with copier==9.19.1 --with pyyaml --with boto3 python -m unittest test_account_review test_install test_docs test_baseline.ApplyBaselineTest test_baseline.EnvironmentLabelTest test_triggering_runner test_profiles test_apply_harness.ApplyHarnessTest.test_dry_run_writes_nothing test_apply_harness.ApplyHarnessTest.test_edited_owned_file_is_kept_and_reported test_apply_harness.ApplyHarnessTest.test_repeat_install_changes_nothing
```

Additional reproductions used synthetic temporary projects and bundled fixtures. No live account, deployment, full Terraform integration suite or live model routing evaluation was used. The suggested regression tests have not been added.
