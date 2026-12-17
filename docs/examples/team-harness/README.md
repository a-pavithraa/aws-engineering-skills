# What the team harness catches

A pull request changes one line in `infra/observability.tf`. Both versions encrypt the SNS topic. Only one uses the template's key policy that grants CloudWatch access.

```diff
-  kms_master_key_id = "alias/aws/sns"
+  kms_master_key_id = aws_kms_key.alarms.arn
```

![Before and after comparison showing that only the Checkov step failed before the fix](comparison.png)

The [first run](before.json) exited with code 1. Terraform validation, nine mocked Terraform tests and three application tests passed. The custom Checkov rule `HARNESS_AWS_3` traced the alarm to `aws_sns_topic.alarms` in `infra [dev]` and flagged lines 30–33. The [second run](after.json) exited with code 0 after restoring the template's customer managed key.

The [original sandbox experiment](../../evidence/task-6-sandbox/README.md#defect-found-only-by-the-deployment) explains the rule. The alarm fired, but CloudWatch could not publish to SNS. The [AWS explanation](https://repost.aws/knowledge-center/cloudwatch-configure-alarm-sns) covers the KMS permissions the service needs. The local check detects this known configuration mistake. To confirm delivery, trigger a controlled test in a sandbox and check receipt with the intended responder.

## Reproduce the comparison

Run from the repository root. The example creates a temporary API Gateway and Lambda project, installs the harness, runs the broken and restored versions sequentially, then removes the temporary project. It uses mocked Terraform tests and never runs apply. Allow network access for dependencies and provider downloads.

```bash
uv run --no-project --with copier==9.19.1 --with pyyaml python docs/examples/team-harness/demo.py
```

Recorded on 17 December 2026 with Terraform 1.14.4, TFLint 0.65.0 and Checkov 3.4.3 on PATH. The JSON files omit the local harness directory. Timings vary. A check that cannot run reports `UNVERIFIED`. Treat that as an incomplete review.

## Adopt checks without ignoring old problems

Suppose a reviewer accepts one existing log retention finding in dev until a ticket is due. The [baseline tests](../../../tests/scripts/test_baseline.py) exercise these outcomes.

| Next change | Expected result for that finding |
| --- | --- |
| Same rule, resource and dev environment before expiry | Covered by the recorded exception |
| Same rule and resource in prod | Fails |
| Same rule on a second resource | Fails |
| Original finding after expiry | Fails |
| Scanner could not run | Unverified |

A reviewer records the owner, reason and expiry. The exception stays visible in version control. See the [baseline instructions](../../../skills/aws-iac-team-harness/SKILL.md#adopt-a-repository-with-existing-findings).

## Review a destructive plan

This independent [synthetic plan](../../../tests/fixtures/plans/replace-and-delete.json) needs only Python. It includes sample sensitive values so you can check that the summary omits them.

```bash
python3 skills/aws-iac-team-harness/scripts/plan_summary.py tests/fixtures/plans/replace-and-delete.json
```

The [generated summary](plan.md) lists a Lambda update, an old log group deletion and replacement of `aws_dynamodb_table.orders`. Ask why the orders table needs replacement and how the team will preserve its data before approving. The summary flags the risk. Approval and enforcement depend on your [CI configuration](../../../skills/aws-iac-team-harness/references/deployment-workflows.md).
