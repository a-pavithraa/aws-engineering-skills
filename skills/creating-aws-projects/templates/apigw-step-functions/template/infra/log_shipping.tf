# Off unless log_destination_arn is set. A platform team that ships every log group (an account-level
# subscription filter, or CloudWatch Logs centralization) needs nothing here. A log group takes at most
# two subscription filters, and this uses one of them.
resource "aws_cloudwatch_log_subscription_filter" "ship" {
  for_each = var.log_destination_arn == "" ? {} : {
    workflow   = aws_cloudwatch_log_group.workflow.name
    api_access = aws_cloudwatch_log_group.api_access.name
  }

  name            = "${local.name}-ship-${each.key}"
  log_group_name  = each.value
  filter_pattern  = ""
  destination_arn = var.log_destination_arn
  role_arn        = var.log_destination_role_arn == "" ? null : var.log_destination_role_arn
}
