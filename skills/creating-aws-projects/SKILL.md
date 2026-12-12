---
name: creating-aws-projects
description: "Use when starting a new AWS application in Terraform: an HTTP API on Lambda, an ECS web service, an SQS worker, a Step Functions API, an EC2 service or the network they run in; or when adding ECS infrastructure to an existing containerised app; choosing the pattern, runtime profile and inputs; rendering the tested Copier template; and checking the result. Not for changing an existing deployed project or for EKS."
---

# Creating AWS projects

Render a tested template; do not hand-write the pattern. The template carries the application stub, Terraform, IAM, logs, alarms, dashboard, runbook, mocked tests and probes, and the checks below prove the render is intact.

## Workflow

1. **Inspect first.** Read what the repo already uses (language, IaC tool, CI runner, existing modules, how the image is built) and do not ask what you can read. If the directory already holds an app, only `ecs-web` can add to it, with `--infra-only`: read `references/existing-app.md`. Stop if the repo already has `infra/`, `docs/runbook.md`, `.verify/` or `.copier-answers.yml`, or Terraform elsewhere, or if the app is not a container: the other patterns build their artifact from the template's own app.
2. **Pick the pattern.** `references/patterns.md` lists what exists and when each fits. Every profile is tested in `us-east-1` only: say so before asking anything else. Only patterns with a template can be rendered. For anything else, or for a part a template does not create (a database, a queue the app reads), do not stretch a template: say no template covers it, then write that part by hand with the `terraform-aws` skill (and `aws-ecs-fargate`, `terraform-aws-serverless` or `aws-dynamodb` where they apply) in its own root, and install and run the `aws-iac-team-harness` checks on it. Tell the user it is checked but has no sandbox evidence, unlike a template. A database goes in its own root, never in the service's (`terraform-aws` → Roots and Stateful Resources).
3. **Check the runtime profile.**
   ```bash
   python "${CLAUDE_SKILL_DIR}/scripts/profiles.py" resolve <pattern> <runtime> <architecture> <packaging> --region <aws_region>
   ```
   The last three arguments come from the pattern's profile: `python3.13 arm64 zip` for `apigw-lambda` and `sqs-lambda-worker`, `python3.13 arm64 container` for `ecs-web`, `python3.13 arm64 ami` for `alb-ec2`, `asl-jsonpath managed definition` for `apigw-step-functions`, and `none managed module` for `network`. With `--infra-only`, the runtime is `app` (`references/existing-app.md`).
   Exit 0 only. FAIL or UNVERIFIED means the combination is untested or past its runway: tell the user. Do not render a different runtime and call it supported. Read `references/runtime-selection.md` before proposing a new profile.
4. **Propose the configuration.** Fill every answer you can from the repo and the template's defaults first. Then send the user one message: a table of every answer with its source (repo, default, or user), and below it the open questions, numbered, each with the default you would use. Ask a second round only for questions an answer opened. The open questions are what has no sensible default (name, environment, account ID, alarm email, state backend) and the pattern's own:
   - `apigw-lambda`: may the API be public, and why.
   - `sqs-lambda-worker`: how long one message takes, and how many retries it deserves.
   - `apigw-step-functions`: does the workflow always end within 25 s? If not, the template does not fit.
   - `alb-ec2`: why the software needs a VM rather than a container, and a certificate ARN.
   - `ecs-web` and `alb-ec2`: read `references/services.md` (secrets, who may call it, scheduled jobs, network, outbound IPs, platform rules).
   - `--infra-only`: also `references/existing-app.md` (port, health path, settings, task size, image architecture).

   A value nobody can give now gets `SET-BEFORE-DEPLOY` in its place, listed as not done; never assume one. A question about whether the template fits (such as allow-listed outbound IPs) is not a value: report it as open and say the template may not fit. Render anyway; the answer decides whether the project is deployed, not whether it is rendered. The step is done when every answer in the JSON file you write comes from the repo, a default or the user, or is `SET-BEFORE-DEPLOY`, and every fit question is answered or reported open.
5. **Render.**
   ```bash
   uv run --with copier==9.19.1 python "${CLAUDE_SKILL_DIR}/scripts/render.py" <pattern> ./my-service --answers answers.json
   ```
   For an existing app: `render.py ecs-web <repo> --infra-only --answers answers.json`. It refuses a repo that already has any of the paths it writes (exit 3).
   It refuses an existing destination (exit 3), refuses a failing profile, and leaves nothing behind when Copier rejects the answers. Report the `template_revision` it prints.
6. **Install the harness** with the `aws-iac-team-harness` skill (`apply_harness.py`). The next step fails without it: the harness files and the `AGENTS.md` section are what make the next agent that changes the project run the same checks.
7. **Check.**
   ```bash
   python "${CLAUDE_SKILL_DIR}/scripts/check_new_project.py" ./my-service
   ```
   Every line must be PASS, except a `placeholders` FAIL, which only the user can clear. Fix FAILs in the template inputs, not by editing generated files to satisfy a check. A `placeholders` FAIL lists the `SET-BEFORE-DEPLOY` values only the user can give: report them; do not invent values to pass it. UNVERIFIED means a tool or the network was missing: install it and rerun; do not report it as passing.
8. **Report** what was generated, the check's last line, and what is not yet proven: nothing is deployed, and the profile stays `candidate` until a sandbox deploy is verified with `verify_deployment.py`.

`${CLAUDE_SKILL_DIR}` is this skill's folder; Codex doesn't set it, so use the folder this file is in.

## Do not

- Render into an existing project without `--infra-only`, or merge a template into one by hand (for example, render elsewhere and copy `infra/` across).
- Add a runtime, architecture or region to a template's choices without a profile and its evidence.
- Generate placeholder `import {}` or `moved {}` blocks: a new project has nothing to migrate.
- Treat a clean check as proof the service works: that is what the sandbox verification is for.
