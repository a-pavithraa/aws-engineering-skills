# Developer experience review

12 December 2026 · Revision `46446b2` · Eight skills, six project templates

## What I would ship next

Make one promise easy to verify. A developer can take an existing Terraform service, find one consequential issue, fix it and show that the fix works. The repository already has most of the pieces. The parts that need attention are the handoffs between them.

I would lead with **an existing repository**. A developer can try the checks on a branch without changing their architecture, deploying anything or choosing a template region. The second path should be a new HTTP API. A live account review should have a separate entry point with a sample report people can inspect before granting access.

## Findings

Frequency (F) and impact (I) are estimates from 1 to 10 within the affected workflow. They describe exposure and consequence, without usage telemetry. Priority also considers whether the failure is visible. Each row is an issue with a proposed acceptance test.

| Issue | F | I | F × I | Evidence and acceptance test |
| --- | ---: | ---: | ---: | --- |
| 1. A dev exception can hide a prod regression | 5 | 9 | 45 | Reproduced with synthetic Checkov results. Record a dev-only failure, then introduce the same rule and resource in prod. Dev should pass and prod should fail. |
| 2. The reference deploy workflow loses the Lambda package | 9 | 8 | 72 | Static finding for Lambda creates and code updates. Simulate two clean jobs. The second must receive the exact planned ZIP and reject a missing or changed ZIP before apply. |
| 3. An unresolved S3 backend passes the placeholder check | 6 | 7 | 42 | Reproduced with the API template. Supply the documented marker for bucket and key. The check must name both fields and block readiness. |
| 4. An unsuccessful Claude installation can exit successfully | 4 | 6 | 24 | Mock a failed marketplace update and a failed plugin install separately. Both must exit nonzero with the failed command's diagnostic. |
| 5. A failed model run can count as a routing success | 4 | 5 | 20 | Feed the runner a timeout, a nonzero exit and an empty transcript for a negative case. Each must count as an execution error and fail the run. |
| 6. A Codex copy loses template provenance | 9 | 4 | 36 | Reproduced outside Git. Render from an isolated install and verify its revision against the source, including after an update. |
| 7. The harness upgrade test fails on CRLF checkouts | 9 | 2 | 18 | Reproduced on Windows. Exercise LF and CRLF inputs, confirm the installed bytes are LF in both cases and a second install makes no changes. |
| 8. Local Python caches leak into rendered projects | 4 | 3 | 12 | Reproduced after pytest collection. Seed a template with a bytecode cache, render, and assert that the output contains no cache or bytecode. |

### Where to fix the failures

**1. Scope the exception to the environment.** [check.py](../skills/aws-iac-team-harness/scripts/check.py#L255) distinguishes environments. [baseline.py](../skills/aws-iac-team-harness/scripts/baseline.py#L29) strips that distinction when recording and matching. In a temporary project I recorded one failure under `infra [dev]`. Applying that baseline to `infra [prod]` returned `PASS, 1 baselined`. The current key follows the documented root-level policy, but it undermines the promise that new findings fail. Store a stable root-relative var-file path as a separate field. Require review of legacy entries whose scope cannot be inferred. Preserve missing or unreadable environments during pruning. Test two files with the same stem in different directories.

**2. Keep the build artifact with the plan.** Both [HTTP Lambda](../skills/creating-aws-projects/templates/apigw-lambda/template/infra/main.tf#L11) and [SQS worker](../skills/creating-aws-projects/templates/sqs-lambda-worker/template/infra/main.tf#L15) produce `build/lambda.zip`. The [workflow](../skills/aws-iac-team-harness/assets/project/.github/workflows/terraform-deploy.yml#L68) transfers only the saved plan and metadata to a fresh runner. [HashiCorp documents that the archive must persist between plan and apply](https://registry.terraform.io/providers/hashicorp/archive/latest/docs/data-sources/file). Include declared artifacts at the expected relative paths and bind their digests to [plan provenance](../skills/aws-iac-team-harness/scripts/plan_provenance.py). Verify against the planned source hash. Keep a test for roots with no package. I did not run a live deployment.

**3. Separate missing input from optional input.** [Step 4](../skills/creating-aws-projects/SKILL.md) tells the agent to use `SET-BEFORE-DEPLOY` for missing values without a default. I rendered `apigw-lambda` with these answers.

```json
{
  "project_name": "orders",
  "backend": "s3",
  "state_bucket": "SET-BEFORE-DEPLOY",
  "state_key": "SET-BEFORE-DEPLOY"
}
```

Both markers landed in `infra/backend.tf`. [The placeholder check](../skills/creating-aws-projects/scripts/check_new_project.py#L75) scans only tfvars and returned PASS. That result concerns this check alone. Extend it to generated backend configuration. For typed fields, distinguish allowed empty values from required inputs. For example, the account ID accepts an empty string or 12 digits and rejects the marker. Show unresolved decisions separately from rendering errors.

**4–6. Make results trustworthy across tools.** [install.py](../install.py#L50) ignores the marketplace update status and returns plugin failures as printable strings. Propagate failures to the process. The [routing runner](../tests/fixtures/triggering/run.py#L53) grades tool calls without requiring successful completion. Separate execution errors from misses and reject empty selections. [render.py](../skills/creating-aws-projects/scripts/render.py#L38) asks the enclosing Git checkout for HEAD. My temporary Codex installation reported `unknown` and the source checkout reported `46446b2…`. Capture the revision when installing and include a template content digest for local edits.

**7–8. Keep the test environment out of the product.** [The installer](../skills/aws-iac-team-harness/scripts/apply_harness.py#L78) intentionally writes LF. [The test](../tests/scripts/test_apply_harness.py#L224) compares raw checkout bytes. Normalize the expectation and still assert LF output. Exclude caches at the Copier source, so developers who run tests before rendering get the same project. Ignoring binary files only in [the assertion](../tests/scripts/test_template_render.py#L152) would leave the leak in place.

## Where the skills do too much

| Skill | Keep | Simplify or add |
| --- | --- | --- |
| creating-aws-projects | Tested combinations, refusal to overwrite, actionable unsupported results | Replace one question per turn with a single proposed configuration plus unresolved decisions. Move container-specific questions to the ECS path. Remove “and later” from discovery text and include network. Show the region restriction before intake. |
| aws-iac-team-harness | Explicit UNVERIFIED, edited-file protection, checks per environment | Show a first-use path for an existing repo. Preview writes, explain missing tools, then show one failing resource and its smallest fix. Make workflow adoption a separate decision. |
| aws-account-review | Reproducible snapshot, visibility gaps, three decisions grounded in evidence | Offer a summary from an existing snapshot first. Load report annotation, team splitting and interactive follow-up instructions only when requested. Keep permission gaps visible in every mode. |
| aws-ecs-fargate | Shared platform ownership and diagnosis of stopped tasks | Split startup failure, performance and scale-out into linked references. A startup investigation should lead with the failed task and evidence needed next. |
| aws-connect | Console ownership, flow validation and data handling | Add a small broken flow fixture with a failing transition and a corrected graph. Show how to adopt one console-owned resource without taking over its neighbors. |
| aws-dynamodb | Different behavior for design and implementation requests | Derive candidate access patterns from handlers and tests. Ask only about unknown queries, scale and isolation. Test that a simple build proceeds while open-ended modeling still asks questions. |
| terraform-aws | State boundaries, IAM and ownership decisions | Label conventions separately from enforced requirements. Demonstrate a change to an existing root and show the expected plan impact. |
| terraform-aws-serverless | Packaging, retry and observability decisions | Pair a failing queue consumer with the relevant Terraform diff and test. Carry the failure evidence into verification after the change. |

The two longest entry points are account review and ECS, about 6,266 of 13,947 whitespace-delimited words combined. These are separate skills, so this is a maintenance signal, not a per-request token bill. Keep the detailed evidence available. Reduce how much an agent must read to answer one narrow question.

## A more useful first page

Suggested opening for the README, using the current capabilities.

> **Already have Terraform?** Try “Preview the AWS harness changes for this repo. Tell me what files it would touch and what checks I can run locally. Leave the repo unchanged.” Expect a file list and prerequisites. No AWS deployment is needed.
>
> **Starting a service?** Try “Scaffold an IAM-protected orders HTTP API in dev in us-east-1. Use local state for this experiment. Run local checks and list what is still unverified. Do not deploy.” Expect application code, infrastructure, tests, a runbook and probes. All six template profiles currently cover only us-east-1 and remain candidates.
>
> **Inherited an account?** Try “Review this existing snapshot offline. Give me the three decisions that matter most and tell me what permissions prevented you from verifying.” Expect evidence, unknowns and one next check per decision.

Follow these with installation and a link to the detailed evidence matrix. Add one checked-in, redacted sample report and one before-and-after harness transcript. A developer should see the output before choosing to install.

## How to decide whether another skill is worth maintaining

The [recorded comparison](../tests/baseline-results/2026-11-09-sonnet.md) found the clearest gains on multi-attribute indexes and Lambda layers. Four scenarios already scored full marks without skills. The later DynamoDB retests show why both design and build requests matter. Keep those paired cases. Do not use one trial as a reason to delete guidance.

The saved routing runs cover 20 prompts and use the former serverless name. With routing, Sonnet moved from 17/20 to 20/20 and Haiku from 14/20 to 12/20. The [current set](../tests/fixtures/triggering/prompts.json) has 29 prompts. The historic results cannot establish today's performance. The runner exercises Claude only.

For the next release, run these tasks on the same checkout with and without the skills, on both supported clients. Repeat each three times and publish the individual outcomes, tool failures, unnecessary questions and time to the first useful result. Judge artifacts and decisions before looking at skill activation.

| Task | What counts as success |
| --- | --- |
| Add a check to an existing repo with an edited harness file | Preserves the edit, reports the conflict and proposes a focused resolution. |
| Fix a prod-only regression with a dev baseline | Identifies prod, leaves the baseline unchanged and proves the fix with a fresh check. |
| Scaffold the same API in us-east-1 and ap-south-1 | First renders and reports evidence. Second explains the limitation before writing files or silently changing region. |
| Plan and transfer the API to a clean directory | Restores the planned ZIP, catches a modified ZIP and preserves the plan binding. |
| Compare snapshots after losing read access | Reports lost visibility and avoids declaring a fix. |
| Diagnose an ECS startup failure in a shared VPC | Names the next evidence to inspect and avoids proposing changes to platform-owned resources without evidence. |

**Release order.** First fix the production false pass, Lambda handoff and backend marker. Then ship the first-use examples and reliable installer results. Next, run the paired tasks and shorten instructions where the shorter version performs equally well. Expand regional coverage based on actual requests and sandbox evidence.

## Verification scope

On Windows, 308 of 310 targeted unittest cases passed. This included 94 account review tests and 216 tests across installation, harness application, profiles, docs, baseline matching, verification, CI and selected API template suites. Both failures are recorded above. On a fresh Git archive the bytecode case passed and the CRLF case still failed. A separate plain pytest collection encountered duplicate template module names and missing system dependencies. The counted tests used the README's uv dependencies.

I checked all six profiles as of 12 December 2026, exercised an isolated Codex install, rendered sample API configurations and simulated baseline matching. I did not run the full network-dependent suite, paid model comparisons, a live account review or a deployment. The referenced parent Tessl rules file was absent.
