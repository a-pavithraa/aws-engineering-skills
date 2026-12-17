# Tests

Three kinds of test, from cheapest to dearest:

| What | Where | Needs | Runs |
|------|-------|-------|------|
| Script unit tests | `tests/scripts/` | Python 3.13, `uv` | CI on every PR (offline set below), or locally |
| Check and render tests | `tests/scripts/test_checks.py`, `test_template_render.py`, `test_baseline.IntegrationTest` | Terraform, TFLint 0.65.0, Checkov 3.4.3, network | Locally, about 15 minutes |
| Agent behavior | `fixtures/scenarios/run.py`, `fixtures/triggering/run.py` | `claude` CLI, model spend | By hand, before changing a skill's guidance |
| Real-account runs | `fixtures/account-review/`, `docs/evidence/` | An AWS sandbox account | By hand, before promoting a profile or changing review rules |

## Script unit tests

The whole suite, as `README.md` gives it:

```bash
uv run --no-project --with copier==9.19.1 --with pyyaml --with boto3 python -m unittest discover -s tests/scripts
```

The offline set, which CI runs (`.github/workflows/tests.yml`) and which takes under a minute. Run it from `tests/scripts` so the modules import without `PYTHONPATH`:

```bash
cd tests/scripts
uv run --no-project --with copier==9.19.1 --with pyyaml --with boto3 python -m unittest \
  test_docs test_install test_profiles test_ci test_triggering_runner \
  test_account_review test_verification test_apply_harness \
  test_baseline.ApplyBaselineTest test_baseline.PruneTest test_baseline.EnvironmentLabelTest
```

One module or one class: `python -m unittest test_account_review.PlantedFixtureTest` from the same folder.

| Module | Covers |
|--------|--------|
| `test_docs` | README, marketplace and SKILL.md stay in step with the skills, scripts, checks, templates and profiles; verified dates stay under a year old |
| `test_install` | `install.py` for Claude Code and Codex |
| `test_profiles` | `creating-aws-projects` profile files and their validation |
| `test_template_render` | Copier templates render, and Terraform validates (needs Terraform) |
| `test_checks` | `aws-iac-team-harness` check command against `fixtures/checks/` (needs all tools) |
| `test_ci` | The generated GitHub Actions workflows |
| `test_apply_harness` | Installing the harness into a project |
| `test_baseline` | Baselining existing findings; `IntegrationTest` needs all tools |
| `test_verification` | `verify_deployment.py` against fake AWS responses |
| `test_account_review` | `aws-account-review` collect, review, render and serve, scored on `fixtures/account-review/snapshots/` |
| `test_triggering_runner` | The routing runner does not count a crashed session as a pass |

The Terraform plugin cache (`terraform_cache.py`) is not safe for concurrent use: run one suite at a time.

## Agent behavior

**Routing.** `fixtures/triggering/run.py` runs each prompt in `prompts.json` in a fresh headless session and checks the expected skill loads, or none of ours for prompts that should not trigger. It writes `--out` (default `results.json`); past runs are in `fixtures/triggering/results/`.

**RED/GREEN scenarios.** `baseline-scenarios.md` holds 8 scenarios for the three guidance skills below. `fixtures/scenarios/run.py` runs each prompt twice in fresh sessions, RED with no skills and GREEN with this repository's skills, and writes the answers to `--out` (default `report.md`; past runs are in `baseline-results/`) for judging against each scenario's success criteria. Record the arguments an agent uses to skip the guidance in `rationalizations.md`, then change the skill to answer them and run again.

| Skill | Scenarios |
|-------|-----------|
| `terraform-aws` | 1, 2, 3 |
| `aws-dynamodb` | 4, 5, 6 |
| `terraform-aws-serverless` | 7, 8 |

The script-backed skills (`aws-account-review`, `aws-iac-team-harness`, `creating-aws-projects`) are tested through their scripts above, not through scenarios. `aws-ecs-fargate` and `aws-connect` have no scenarios yet.

## Real-account runs

`fixtures/account-review/README.md` plants known findings in a sandbox account, and `score.py` scores a review of it against `expected.json`. The template sandbox runs are recorded in `docs/evidence/<run>/README.md`. A profile stays `candidate` until a person reviews that evidence, so keep the raw logs.
