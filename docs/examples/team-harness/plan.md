### Terraform plan: 1 to delete, 1 to replace, 1 to update

**Stateful resources destroyed or replaced** (data loss unless intended):

- `aws_dynamodb_table.orders`

| Address | Action | Known after apply |
| --- | --- | --- |
| `aws_lambda_function.api` | update | qualified_arn, version |
| `aws_dynamodb_table.orders` | replace | arn |
| `aws_cloudwatch_log_group.old` | delete |  |
