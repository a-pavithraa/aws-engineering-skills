# Observability checks, `prove-alarms` and log shipping: sandbox evidence

Date: 2026-12-10. Account `123456789012` (the `personal` AWS profile), region `us-east-1`, local Terraform state. Template revision `ea05da4+uncommitted`. Terraform 1.14.4, Checkov 3.4.3.

A scratch root (not in the repo) created the destination a platform team would own: an S3 bucket, a Firehose stream with CloudWatch Logs decompression and message extraction, the role CloudWatch Logs assumes to write to it, and an alarm whose topic uses `alias/aws/sns`.

| Step | Result |
| --- | --- |
| `prove-alarms` on the alarm whose topic uses `alias/aws/sns` | exit 1: `FAIL alarm-action:...-broken-route Failed to execute action arn:aws:sns:...: CloudWatch Alarms does not have authorization to access the SNS topic encryption key.` |
| Render `apigw-lambda`, `log_destination_arn` = the Firehose stream, `log_destination_role_arn` = the role | plan: 20 to add, two `aws_cloudwatch_log_subscription_filter.ship` (`lambda`, `api_access`) |
| Checkov `HARNESS_AWS_1`–`12` on the plan JSON | `HARNESS_AWS_1`, `2`, `7` pass; `HARNESS_AWS_6` soft-fails (no `alarm_email`, as designed) |
| Apply | 20 added |
| `verify_deployment.py verify` | `verify-deployment: PASS (pass 6, fail 0, unverified 2)`, exit 0 |
| `verify_deployment.py prove-alarms` | `verify-deployment: PASS (pass 5, fail 0, unverified 1)`, exit 0: each of the four alarms' ALARM action published to the topic. No one is subscribed, so no one was notified |
| S3 after one minute | two objects: the function's JSON log line for the probe's request ID, and the API access log lines (the signed 200 and the unsigned request's IAM authorizer error), as plain JSON |
| Plans of `sqs-lambda-worker` and `apigw-step-functions` (not applied) | `HARNESS_AWS_10` passes both queues, `HARNESS_AWS_4` the dead-letter queue, `HARNESS_AWS_7` the REST API, `HARNESS_AWS_8` the state machine |

Earlier, a plan of task definitions (not applied) showed `HARNESS_AWS_12` failing one built with `file()`, which passes on source because Checkov cannot read the file.

Not run live: `HARNESS_AWS_9` (load balancer), `HARNESS_AWS_11` (EventBridge rule) and `HARNESS_AWS_12` on a deployed task. They are proved on the `observed-resources` fixture only.
