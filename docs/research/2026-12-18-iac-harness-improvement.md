# How much can the IaC team harness still improve?

Date: 2026-12-18. Scope: research only; no code changed. Subject: `skills/aws-iac-team-harness` (SKILL.md, `references/`, `scripts/`, `assets/`), its tests (`tests/scripts/test_apply_harness.py`, `test_checks.py`, `test_baseline.py`, `test_ci.py`), the decisions in `docs/decisions/` and the two reviews of December 2026. Sources are primary: HashiCorp docs and Terraform source, Checkov docs and source, TFLint README, GitHub docs, Claude Code docs, the ChatGPT/Codex skills page, Python docs. Items marked **(judgement)** are my own inference; everything else cites the file or URL it comes from.

## Question

How well can we improve the harness? Where is the remaining room, and where is the harness already as good as the tools allow?

## Summary

1. The harness is in good shape. The four suites pass: **102 tests, 22 subtests, 0 failures** in 14 min 4 s on Windows with Terraform 1.14.4, TFLint 0.65.0 and Checkov 3.4.3 (run 2026-12-18; see "Current state" for the stdin caveat). Both December reviews' harness findings (dev exception hiding prod, lost Lambda ZIP, unverified scan erasing the baseline) already have code and tests behind them.
2. The largest remaining gap is not in checks but in **enforcement inside the agent**. SKILL.md line 10 says "Hooks provide feedback", but the installer writes no hook or permission rule: the "do not run `terraform apply`" rule (`AGENTS.section.md` line 24) is prose. Claude Code deny rules and `PreToolUse` hooks are enforced by the tool, not the model, and a plugin can ship them. Effort S.
3. `plan_summary.py` silently drops Terraform's `forget` actions (`plan_summary.py` lines 25–30). A `removed {}` block with `destroy = false`, which the AGENTS section tells agents to use instead of `state rm`, is exactly the case it hides. It also never reads `format_version`, `applyable`, `complete` or `errored`. Effort S.
4. The plan-stage Checkov scan runs without `--deep-analysis`, the flag Checkov documents for connecting resources through `local`s, which is the harness's own recorded "one reference only" limitation. Effort S to add, M to prove.
5. Pinned tool versions are behind (Terraform 1.14.4 vs 1.17.3, TFLint 0.65.0 vs 0.66.0, Checkov 3.4.3 vs 3.4.15 on 2026-12-18) and live in `run:` lines Dependabot cannot see. Effort S; the risk is check-ID drift, which `coverage.md` would have to be re-verified against.
6. The credibility gap the harness's own documents name three times is **sandbox evidence** for `watch-rollout` and the repeated probes. No code change closes it; a sandbox run does.
7. The multi-hop graph limitations (`aws_sqs_queue_redrive_policy`, target-group alarms) cannot be fixed inside Checkov: YAML follows one reference, and Checkov's Python custom policies are attribute checks on one resource. The honest options are Rego over plan JSON (a new tool) or leaving the documented workaround. I rank that "not worth doing now".

Overall: a handful of small, well-sourced changes (items 2–5) and one evidence run (item 6). No large redesign is justified.

---

## Current state

### What the harness does

| Piece | What it does | Where |
| --- | --- | --- |
| `check.py` | Per Terraform root: `fmt`, `init -backend=false`, `validate -json`, `tflint --format=json`, Checkov once per environment var-file with `--external-checks-dir harness/checkov`, `terraform test`; plus `app-tests`. Reports `PASS`/`FAIL`/`UNVERIFIED`, exit 0/1/2. A missing tool, failed init, timeout or unresolved values is `UNVERIFIED`, never `PASS`. | `scripts/check.py` lines 1–22 (docstring), 74–82 (`run`), 170–195 (`root_checks`), 234–237 (tflint), 255–280 (checkov per var-file), 321–329 (terraform test) |
| `baseline.py` | A person records legacy findings with owner, reason, expiry; one entry tolerates one finding by check ID + root + environment + resource; `prune` refuses an incomplete scan and reports orphans instead of deleting them. | `scripts/baseline.py` lines 74–115 (`apply`), 138–186 (`record`, `prune`) |
| `apply_harness.py` | Installs `harness/*.py`, `.tflint.hcl`, `checkov/*.yaml`, one marked `AGENTS.md` section, optionally two workflows; `lock.json` of SHA-256 digests so a rerun updates untouched files and reports edited ones as `conflict`. | `scripts/apply_harness.py` lines 53–127 |
| `plan_summary.py` | Summarizes `terraform show -json`: address, action, `known_after_apply` keys, destructive and stateful-destructive lists; prints no values. | `scripts/plan_summary.py` lines 25–73 |
| `plan_provenance.py` | Binds a saved plan to commit, account, region, root, environment, Terraform version, backend, plan SHA-256 and each `build/` file; `verify` refuses any mismatch. | `scripts/plan_provenance.py` lines 33–75 |
| `verify_deployment.py` | Runtime verification: target, artifact, probes, logs, trace, alarms, alerting; `watch-rollout`, `prove-alarms`, `residue`, `source-hash`. 1,094 lines. | `scripts/verify_deployment.py` docstring lines 1–70 |
| Workflows | `harness-checks.yml`: credential-free on every PR. `terraform-deploy.yml`: plan on `main` with a plan role, Checkov plan scan, provenance, 1-day artifact; apply after environment approval with an apply role. | `assets/project/.github/workflows/` |
| Custom checks | `HARNESS_AWS_1`–`13`, YAML graph and attribute policies; each justified against Checkov 3.4.3's catalogue. | `assets/project/harness/checkov/`, `references/coverage.md` lines 1–45 |

### Test run

```
cmd /c "python -m pytest tests/scripts/test_apply_harness.py tests/scripts/test_checks.py tests/scripts/test_baseline.py tests/scripts/test_ci.py -q < NUL"
102 passed, 22 subtests passed in 844.29s (0:14:04)
```

The first attempt, from a shell with no usable stdin handle (the agent tool's PowerShell), reported **65 failed, 45 passed**. Every failure was the same `OSError: [WinError 50] The request is not supported` raised from `subprocess.run` while duplicating the inherited stdin handle (`tests/scripts/test_apply_harness.py` line 46; the same pattern at `test_checks.py` lines 61, 157, 406 and in `check.py` line 76). With `< NUL` all 102 pass. The failures were environmental, but see opportunity 7: the harness's own `run()` inherits stdin too, and an agent shell is exactly where `check.py` runs.

### Limitations the harness already records

- "The repeated probes and `watch-rollout` are unit-tested only, not yet run against a sandbox account." (`SKILL.md` line 80–81; `references/coverage.md` rows for `instances`/`agree` and `rollout`; `references/deployment-workflows.md` line 60; `docs/decisions/multi-instance.md` "Not done".)
- "The reference `terraform-deploy.yml` does not run it [`watch-rollout`]." (`deployment-workflows.md` line 58.)
- "One reference only." A graph connection follows one reference; an alarm naming a queue through a `local` failed; two-hop `and` conditions passed a service whose target group had no alarm. (`coverage.md` line 47.)
- "Inline `redrive_policy` only." `aws_sqs_queue_redrive_policy` is not recognized. (`coverage.md` line 48; `multi-instance.md` "Checks that follow more than one reference".)
- Values unknown until apply "are a plan-stage concern: plan JSON marks them in `after_unknown`, and the plan stage must treat them as unknown, not as absent." (`coverage.md` line 56.) `plan_summary.py` does this (`unknown_keys`, lines 43–46); the Checkov plan scan's handling is not tested in this repo.
- `HARNESS_AWS_12` passes on source when `container_definitions` comes from `file()` or a `for` expression; only the plan scan catches it. (`coverage.md` row `HARNESS_AWS_12`.)
- Checkov's `checkov.cmd` launcher on Windows runs the first `python` on PATH. (`SKILL.md` "Windows"; `coverage.md` "Windows note".)

### What the reviews asked for and what is done

| Review item | Status in code |
| --- | --- |
| Dev exception hides prod regression (`developer-experience-review.md` row 1) | Fixed: per-environment labels in `check.py` lines 135–140, matcher in `baseline.py`; tests `test_a_dev_entry_does_not_hide_the_same_finding_in_prod`, `test_scanning_dev_says_nothing_about_prod` |
| Deploy workflow loses the Lambda ZIP (row 2) | Fixed: `build/` uploaded with the plan (`terraform-deploy.yml` lines 68–76), digests bound in `plan_provenance.py` lines 33–37; tests `ProvenanceArtifactTest`, `test_the_build_folder_travels_with_the_plan` |
| Unverified scan erases baseline (`2026-12-16-aws-skills-adoption-review.md` P0) | Fixed: `record`/`prune` refuse incomplete scans (`baseline.py` lines 125–135, 139–142, 167–170), orphans reported not deleted; tests `test_empty_checkout_leaves_the_baseline_unchanged`, `test_checking_one_root_says_nothing_about_another` |
| "Show a first-use path for an existing repo" (`developer-experience-review.md` table) | Done in prose: `SKILL.md` "Read-only review"; `docs/examples/team-harness/` has a before/after run |

---

## Opportunities

Ranked by value for effort. "Verified" names the primary source; "(judgement)" marks my inference.

### 1. Turn the "do not apply" rule into a check the agent cannot talk past

**Gap.** `SKILL.md` line 10: "Hooks provide feedback; authority comes from IAM and protected CI." `AGENTS.section.md` line 24 lists the forbidden commands (`apply`, `destroy`, `import`, `state rm|mv|push`, `force-unlock`, `-target`, `-auto-approve`, `-lock=false`). Nothing in `assets/project/` or `apply_harness.py` installs a hook or a permission rule, so the harness's own philosophy ("turns rules into checks that fail", `SKILL.md` line 8) stops at the agent boundary. IAM is the real authority, as the skill says; this adds the feedback layer the skill already promises.

**Verified.**
- Claude Code: "Permission rules are enforced by Claude Code, not by the model. Instructions in your prompt or `CLAUDE.md` shape what Claude tries to do, but they don't change these rules." Deny rules take `Bash(<pattern>)`; `.claude/settings.json` is "Single project ... can be committed to the repo". ([Configure permissions](https://code.claude.com/docs/en/permissions))
- A `PreToolUse` hook with `matcher: Bash` and `if: Bash(rm *)` returns `permissionDecision: "deny"` with a reason; the hook can inspect the full command string, so regex matching is possible. Hook locations include `.claude/settings.json` (shareable) and **plugin `hooks/hooks.json`** ("When plugin is enabled ... bundled with the plugin"). A Windows PowerShell variant exists. ([Hooks](https://code.claude.com/docs/en/hooks))
- The marketplace plugin that ships this skill is `.claude-plugin/marketplace.json` (`aws-infrastructure-skills`), so the hook can travel with the skill instead of being written into a project's `settings.json`.

**Shape (judgement).** Ship `hooks/hooks.json` in the plugin with one `PreToolUse` handler on `Bash|PowerShell` running a small script that denies `terraform` invocations whose arguments contain `apply`, `destroy`, `import`, `state`, `force-unlock`, `-target`, `-auto-approve` or `-lock=false`, with the reason text from `AGENTS.section.md`. Do not use a bare prefix deny such as `Bash(terraform apply *)`: `terraform -chdir=infra apply tfplan` does not start with `terraform apply`, and `Bash(terraform *)` would also block `plan`, `validate` and `test`.

**Effort.** S (one JSON file, one script, a unit test that feeds the hook sample tool inputs). **Risk.** Low. Codex has no documented equivalent on the skills page I read (open question below), so the AGENTS.md prose stays as the Codex path. A hook can be disabled by the user, so this is feedback, not authority, as the skill already states.

### 2. Make `plan_summary.py` honest about every plan action and the plan's own status flags

**Gap.** `action_of` (`plan_summary.py` lines 25–30) maps `["delete","create"]`/`["create","delete"]` to `replace`, passes `create`/`update`/`delete`, and returns `None` for anything else, which `summarize` (line 55) then skips. `summarize` never reads `format_version`, `applyable`, `complete` or `errored`.

**Verified.**
- Terraform's plan JSON code lists the valid actions as `["no-op"]`, `["create"]`, `["read"]`, `["update"]`, `["delete","create"]`, `["create","delete"]`, `["delete"]`, **`["forget"]`**, **`["create","forget"]`**, and `actionString` also emits `["forget","create"]`. ([internal/command/jsonplan/plan.go](https://raw.githubusercontent.com/hashicorp/terraform/main/internal/command/jsonplan/plan.go)) `IsReplace()` counts `ForgetThenCreate` and `CreateThenForget` as replacements. ([internal/plans/action.go](https://raw.githubusercontent.com/hashicorp/terraform/main/internal/plans/action.go))
- The published format doc still lists only the seven older actions and says consumers should "Ignore any object properties with unrecognized names", increment minor for additions, and "Reject any input which reports an unsupported major version" of `format_version`. It also defines `applyable` ("wrapping automations should use this flag as their primary condition"), `complete` and `errored`. ([JSON output format](https://developer.hashicorp.com/terraform/internals/json-format))
- A `removed` block "instructs Terraform to remove a resource from state"; with `lifecycle { destroy = false }` it removes "from state without destroying the actual resource". ([`removed` block](https://developer.hashicorp.com/terraform/language/block/removed)) `AGENTS.section.md` line 25 tells agents to "Use `import {}`, `moved {}` and `removed {}` blocks instead of state commands."

**(judgement)** The `removed`-without-destroy path is the `Forget` action in the source; I did not run a plan to confirm the JSON spelling in 1.14.4. A fixture plan in `test_ci.py` would settle it in one test. Either way the summary should: list `forget` as its own action (a resource leaving state is a reviewable event, and the AGENTS section is steering agents toward it); treat `*forget*` pairs as `replace`; print `applyable`/`complete`/`errored` on the first line; and refuse a `format_version` with a major other than `1`.

**Effort.** S. **Risk.** None to existing behaviour; new rows appear only when the plan has those actions.

### 3. Add `--deep-analysis` to the plan-stage Checkov scan

**Gap.** `terraform-deploy.yml` line 56–58 runs `checkov -f plan.json --framework terraform_plan --external-checks-dir harness/checkov --repo-root-for-plan-enrichment "$TF_ROOT"`. `coverage.md` line 47 records that an alarm naming a queue through `local.dlq_name` fails the graph connection on source.

**Verified.** Checkov: "Using the `--deep-analysis` flag in combination with the `--repo-root-for-plan-enrichment` flag will combine the graph of the Plan file scan and the Terraform files scans. This allows Checkov to make graph connections where there is incomplete information in the Plan file. For example, locals do not have the connections defined in the plan file but can make that connection with the Deep Analysis." ([Terraform Plan Scanning](https://www.checkov.io/7.Scan%20Examples/Terraform%20Plan%20Scanning.html)) The flag exists in the CLI parser: "Combine the TF Plan and TF graphs to make connections not available in either". ([checkov/common/util/ext_argument_parser.py](https://raw.githubusercontent.com/bridgecrewio/checkov/main/checkov/common/util/ext_argument_parser.py))

**(judgement)** Whether it resolves the specific `dimensions = { QueueName = local.dlq_name }` case is not stated; it has to be observed. `test_subscription_left_out_by_one_environment_is_flagged_in_its_plan_only` (`test_checks.py` line 401) already builds plans of a fixture with mocked providers, so the scaffolding for a "local in dimensions" plan fixture exists. If it works, `coverage.md`'s "One reference only" note becomes "HCL stage only", and the workaround ("name the resource attribute in `dimensions`") stays as advice rather than a rule.

**Effort.** S to add the flag; M to add the fixture and update `coverage.md`. **Risk.** Scan time ("Note that these will increase scan times"); if it does not connect, nothing is lost.

### 4. One source of truth for tool versions, read by Dependabot

**Gap.** Terraform `1.14.4`, TFLint `v0.65.0` and `checkov==3.4.3` are literal in `harness-checks.yml` lines 25, 29, 30 and `terraform-deploy.yml` lines 24, 53. `pip install checkov==3.4.3` inside a `run:` step has no manifest. On 2026-12-18 the latest releases were Terraform v1.17.3 (2026-12-02), TFLint v0.66.0 (2026-11-08), Checkov 3.4.15, tflint-ruleset-aws v0.50.0 (2026-10-23, so that pin is current). (GitHub releases API for `hashicorp/terraform`, `terraform-linters/tflint`, `terraform-linters/tflint-ruleset-aws`; PyPI JSON for `checkov`.)

**Verified.** Dependabot version updates support `github-actions` (action SHAs and tags), `pip` (a `requirements.txt` is a manifest), `pre-commit` and `terraform` ecosystems. ([Dependabot options reference](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference)) The action SHAs in both workflows are already pinned with version comments, which is the form Dependabot updates.

**Shape (judgement).** Add `harness/requirements.txt` (`checkov==3.4.3`) and `pip install -r harness/requirements.txt` in both workflows; move the Terraform and TFLint versions to `.tool-versions` or repository variables; ship a `.github/dependabot.yml` asset under `--workflows` for `github-actions` and `pip`. The harness's own test suite is the acceptance test for a bump: `test_every_template_passes_every_check` and the fixture tests pin the behaviour, and `coverage.md` records which Checkov version its IDs were read from, so a bump PR must rerun that check (`checkov --list --framework terraform`).

**Effort.** S. **Risk.** Medium: a Checkov minor can add or rename checks, which changes what `check.py` reports and what the baseline matches. That risk exists today and is silent; this makes it a reviewed PR.

### 5. Run a sandbox to earn the "PASS" on `watch-rollout` and repeated probes

**Gap.** Stated three times (`SKILL.md` line 80–81, `coverage.md` last two rows, `deployment-workflows.md` line 60, `multi-instance.md` "Not done"): unit-tested with fakes only. The ECS field names the watch relies on were "verified 2026-11-15" against the API reference, and the `ecs-web` sandbox of 2026-11-09 observed a `DRAINING` status the reference does not list (`deployment-workflows.md`, ECS bullet).

**Verified.** The harness already cites the owning sources: [ECS `Deployment`](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_Deployment.html), [`ServiceDeployment`](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_ServiceDeployment.html), [Auto Scaling `InstanceRefresh`](https://docs.aws.amazon.com/autoscaling/ec2/APIReference/API_InstanceRefresh.html). No new fact is needed; what is missing is the run.

**Effort.** M (a sandbox `ecs-web` deploy, a rollout watched end to end with both source hashes, a broken image failing `rollout-result`; evidence folder like `docs/evidence/task-8-ecs-sandbox`). **Risk.** AWS cost and time; a finding that the fakes were wrong, which is the point.

### 6. Pass the environment var-file to TFLint as `check.py` already does for Checkov

**Gap.** `check.py` runs TFLint once per root with no variables (lines 234–237) while Checkov runs once per environment file (lines 255–280). `coverage.md` line 56 explains why Checkov needs the var-file; the same expressions reach TFLint rules.

**Verified.** TFLint accepts `--var-file=FILE` and `--var='foo=bar'`. ([TFLint README](https://raw.githubusercontent.com/terraform-linters/tflint/master/README.md))

**(judgement)** Most `tflint-ruleset-aws` rules check literal values, and TFLint skips evaluation it cannot resolve rather than guessing, so the practical gain is small. Running TFLint per environment would also change its result label (`infra [dev]`), which changes the identity of existing TFLint baseline entries, exactly the migration the harness already did once for Checkov (`baseline.py` docstring). I rank it low: do it only when a real TFLint finding depends on a variable.

**Effort.** S. **Risk.** Baseline identity change for TFLint entries.

### 7. Give subprocesses an explicit stdin, and run the suite somewhere other than a laptop

**Gap.** `check.py` `run()` (line 76) and the test helpers (`test_apply_harness.py` line 46; `test_checks.py` lines 61, 157, 406) call `subprocess.run` without `stdin`. In a shell with no inheritable stdin handle this raised `WinError 50` and failed 65 of 110 tests (see "Test run"). This repository has no `.github/workflows/` of its own, so the 14-minute suite runs only when someone runs it.

**Verified.** `subprocess.DEVNULL`: "Special value that can be used as the stdin, stdout or stderr argument to Popen and indicates that the special file `os.devnull` will be used." ([Python `subprocess`](https://docs.python.org/3/library/subprocess.html))

**(judgement)** `stdin=subprocess.DEVNULL` in `run()` is also correct behaviour: none of `terraform`, `tflint` or `checkov` should read a terminal during a check, and `-input=false` is already passed to Terraform. A CI workflow for this repository would need Terraform, TFLint and Checkov on the runner, which the shipped `harness-checks.yml` already shows how to install.

**Effort.** S (one keyword argument in five places; one workflow). **Risk.** None.

### 8. Emit GitHub annotations from `check.py --json` and `terraform test`

**Gap.** `harness-checks.yml` prints `check.py`'s human output to the log. Findings carry `file` and `lines` (`check.py` lines 246–251 for TFLint, 297–304 for Checkov), so the data for inline PR annotations exists and is thrown away. `terraform_test` keeps only the last 15 lines of text (line 328).

**Verified.**
- Workflow commands: `::error file={name},line={line},endLine={endLine},title={title}::{message}` "will create an annotation, which can associate the message with a particular file in your repository." ([Workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands))
- `terraform test -json` "Displays machine-readable JSON output" and `-junit-xml=<path>` "Saves a test report in JUnit XML format"; each `run` block becomes a `<testcase>`, a failure a `<failure>` with the assertion message. ([`terraform test`](https://developer.hashicorp.com/terraform/cli/commands/test))
- TFLint can emit `sarif`, `checkstyle` and `junit` as well as `json`. ([TFLint README](https://raw.githubusercontent.com/terraform-linters/tflint/master/README.md))

**(judgement)** A `--github` flag on `check.py` that prints one `::error` line per finding is the smallest version and needs no code-scanning licence; SARIF upload would, on private repositories. Parsing `terraform test -json` instead of the text tail would let `check.py` name the failing `run` block in its finding. Useful, not urgent.

**Effort.** S for `::error`, M for `terraform test -json` parsing. **Risk.** None.

### 9. Account for Codex 0.176's skill list

**Gap.** The harness's trigger surface is a 560-character `description` (`SKILL.md` lines 2–3). The skill name, `aws-iac-team-harness`, does not say "review Terraform" or "check".

**Verified.** "Starting in version 0.176.0, Codex CLI omits skill descriptions from the model's initial skill list by default ... the default list includes only names and locations ... If the task appears only in a skill's description, mention the skill explicitly or give it a name that describes the task." The default context budget for the list is 2 % of the context window. ([Build skills](https://learn.chatgpt.com/docs/build-skills)) Claude Code still reads descriptions and supplies `${CLAUDE_SKILL_DIR}`, which `SKILL.md` line 21–24 already handles for both tools. ([Claude Code skills](https://code.claude.com/docs/en/skills))

**(judgement)** The repo's measured fix for under-triggering is the AGENTS.md "Skills" section (`docs/decisions/skills-revamp.md`: 20/20 with it on Sonnet), and that section names `aws-iac-team-harness` for "These checks, a baseline, or verifying a deployment", so installed projects are covered. Uninstalled first use in Codex is the exposed case. Renaming is costly (marketplace, install paths, every doc); a Codex-only `agents/openai.yaml` with `short_description` does not feed the model list. The cheapest honest step is to add a Codex 0.176+ case to the triggering fixtures and record the result, then decide.

**Effort.** S to measure. **Risk.** Renaming breaks installs; measuring breaks nothing.

---

## Things not worth doing, and why

| Idea | Why not |
| --- | --- |
| Fix the multi-hop graph limitations inside Checkov (`aws_sqs_queue_redrive_policy`, target-group alarms) | Checkov's YAML policies "check the connection state between types of resources" following one reference, and its Python custom policies "support checking the state of a resource's attributes" on one resource's `conf`. ([Custom Policies Overview](https://www.checkov.io/3.Custom%20Policies/Custom%20Policies%20Overview.html), [Python Custom Policies](https://www.checkov.io/3.Custom%20Policies/Python%20Custom%20Policies.html)) The harness observed the two-hop failure directly (`coverage.md` line 47). The documented workaround (inline `redrive_policy`, alarm on the service) is the right answer at the HCL stage. |
| Rego over plan JSON (conftest) or `tflint-ruleset-opa` for those rules | Conftest evaluates arbitrary JSON with Rego and can emit `--output github` annotations ([conftest](https://www.conftest.dev/)), so it can do the joins. It is a fourth tool, a second policy language and a second place for teams to look. `tflint-ruleset-opa` is "experimental. This means frequent breaking changes." ([tflint-ruleset-opa README](https://raw.githubusercontent.com/terraform-linters/tflint-ruleset-opa/main/README.md)) Revisit only if a real repository hits the DLQ-resource or target-group case and the workaround is refused. **(judgement)** |
| Plan-stage scans on pull requests | A plan needs credentials for provider and data-source code; the workflow design is that "Pull request code never gets credentials" (`deployment-workflows.md`). The post-merge plan scan is the deliberate trade, and `harness-checks.yml` has `contents: read` only (`test_never_gets_cloud_credentials`). The `HARNESS_AWS_12` `file()` gap closes after merge, before apply, which is where it must close. |
| `queue: max` on the deploy concurrency group | GitHub's default (`queue: single`) replaces a pending run with the newer one ([Control workflow concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)); the harness documents that behaviour (`deployment-workflows.md`). A queued older plan would be stale after the newer apply and Terraform would refuse it anyway, so replacing is correct. |
| A Checkov `__change_actions__` policy to flag deletes of stateful resources | Checkov supports it ([Terraform Plan Scanning](https://www.checkov.io/7.Scan%20Examples/Terraform%20Plan%20Scanning.html)), but `plan_summary.py` already lists `stateful_destructive` without a scanner dependency and without printing values. Two sources of the same fact drift. |
| Replacing TFLint + Checkov with one scanner (Trivy, OPA) | `coverage.md` maps every requirement to a check and a proving test against the current tools, with 13 custom policies in Checkov's YAML. Nothing a replacement adds is on the gap list above. **(judgement)** |
| Auto-fixing the Windows `checkov.cmd` launcher from `check.py` | The failure is in the user's install; `check.py` already reports it as `UNVERIFIED` with the fix, and `--checkov` overrides it. A heuristic that picks another interpreter would hide which Checkov ran. **(judgement)** |

## Open questions

1. Does Codex offer a shareable command-deny mechanism comparable to Claude Code deny rules or `PreToolUse` hooks? The skills page I read describes skill scopes, `agents/openai.yaml` and `allow_implicit_invocation` only. Until answered, opportunity 1 is Claude Code only.
2. Does `checkov --deep-analysis` connect `dimensions = { QueueName = local.dlq_name }` to the queue in practice? Needs the fixture plan described in opportunity 3.
3. Does `removed { lifecycle { destroy = false } }` appear as `["forget"]` in `terraform show -json` on 1.14.4? The source says the action exists; a one-plan fixture confirms the spelling.
4. Which Checkov versions between 3.4.3 and 3.4.15 changed any ID in `coverage.md`'s table? Answered by `checkov --list --framework terraform` on the new pin, as `coverage.md` did on 2026-11-15.
5. How does `tflint` without `--var-file` treat a rule whose input is `var.x`: skip, or evaluate with the default? I did not find this stated in the README; it decides whether opportunity 6 is worth the baseline migration.

## Sources

Repository (paths relative to the repo root):

- `skills/aws-iac-team-harness/SKILL.md`
- `skills/aws-iac-team-harness/references/coverage.md`
- `skills/aws-iac-team-harness/references/deployment-workflows.md`
- `skills/aws-iac-team-harness/scripts/check.py`, `baseline.py`, `apply_harness.py`, `plan_summary.py`, `plan_provenance.py`, `verify_deployment.py`
- `skills/aws-iac-team-harness/assets/project/.github/workflows/harness-checks.yml`, `terraform-deploy.yml`
- `skills/aws-iac-team-harness/assets/project/AGENTS.section.md`, `harness/.tflint.hcl`, `harness/checkov/HARNESS_AWS_*.yaml`
- `tests/scripts/test_apply_harness.py`, `test_checks.py`, `test_baseline.py`, `test_ci.py`
- `docs/developer-experience-review.md`, `docs/2026-12-16-aws-skills-adoption-review.md`
- `docs/decisions/multi-instance.md`, `deployment-runner.md`, `skills-revamp.md`, `account-review.md`
- `docs/examples/team-harness/README.md`
- `.claude-plugin/marketplace.json`

Primary sources:

- https://developer.hashicorp.com/terraform/internals/json-format
- https://raw.githubusercontent.com/hashicorp/terraform/main/internal/command/jsonplan/plan.go
- https://raw.githubusercontent.com/hashicorp/terraform/main/internal/plans/action.go
- https://developer.hashicorp.com/terraform/language/block/removed
- https://developer.hashicorp.com/terraform/cli/commands/test
- https://www.checkov.io/7.Scan%20Examples/Terraform%20Plan%20Scanning.html
- https://www.checkov.io/3.Custom%20Policies/Custom%20Policies%20Overview.html
- https://www.checkov.io/3.Custom%20Policies/YAML%20Custom%20Policies.html
- https://www.checkov.io/3.Custom%20Policies/Python%20Custom%20Policies.html
- https://raw.githubusercontent.com/bridgecrewio/checkov/main/checkov/common/util/ext_argument_parser.py
- https://raw.githubusercontent.com/terraform-linters/tflint/master/README.md
- https://raw.githubusercontent.com/terraform-linters/tflint-ruleset-opa/main/README.md
- https://api.github.com/repos/terraform-linters/tflint-ruleset-aws/releases/latest
- https://api.github.com/repos/terraform-linters/tflint/releases/latest
- https://api.github.com/repos/hashicorp/terraform/releases/latest
- https://pypi.org/pypi/checkov/json
- https://www.conftest.dev/
- https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference
- https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency
- https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands
- https://code.claude.com/docs/en/skills
- https://code.claude.com/docs/en/hooks
- https://code.claude.com/docs/en/permissions
- https://learn.chatgpt.com/docs/build-skills (redirect target of https://developers.openai.com/codex/skills)
- https://docs.python.org/3/library/subprocess.html
- https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_Deployment.html (as cited by the harness)
- https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_ServiceDeployment.html (as cited by the harness)
- https://docs.aws.amazon.com/autoscaling/ec2/APIReference/API_InstanceRefresh.html (as cited by the harness)
