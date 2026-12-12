---
name: terraform-aws
description: "Use when writing or reviewing Terraform for AWS: module layout, naming, one root deployed to several environments, state backends and locking, resources also edited in the console, IAM least privilege and confused-deputy conditions, KMS key policies, keeping secrets out of state, an RDS database and its own root, OIDC for CI, GitHub Actions plan and apply pipelines, or promoting one build to each environment. Not for creating a new application (creating-aws-projects) or installing repository checks (aws-iac-team-harness)."
---

# Terraform AWS

## Quick Reference

| Topic | Reference File | Key Insight |
|-------|---------------|-------------|
| Module structure | `references/terraform-structure.md` | Don't wrap single resources in modules |
| Naming conventions | `references/terraform-structure.md` | Consistent `name_prefix` locals pattern |
| State management | `references/terraform-structure.md` | S3 native locking (Terraform 1.10+) — DynamoDB lock is deprecated |
| State backend bootstrap | `references/terraform-structure.md` | Separate bootstrap project with local state, SSE-KMS, CI/CD access policy |
| IAM & security | `references/security-iam.md` | LeadingKeys for multi-tenant, policy composition, confused deputy, KMS key policy |
| Checkov (DynamoDB, Lambda, API GW) | `references/security-iam.md` | CKV_AWS_28/119 (DynamoDB), CKV_AWS_258 (Lambda URL), CKV_AWS_76/CKV2_AWS_29 (API GW) |
| Secrets in Terraform state | `references/security-iam.md` | Use `ephemeral` resource (Terraform 1.10+); protect state with SSE-KMS S3 backend |
| Databases, separate roots | this file → Roots and Stateful Resources | Network, data and service roots; values through SSM; RDS-managed password; plan for rotation |
| CI/CD OIDC federation | `references/security-iam.md` + `references/cicd-patterns.md` | `aws_iam_openid_connect_provider` + `sts:AssumeRoleWithWebIdentity` — no static keys |
| CI/CD pipelines | `references/cicd-patterns.md` | Use OIDC — never store AWS keys as secrets |
| Environments in one root | `references/terraform-structure.md` | `env/<env>.s3.tfbackend` + `env/<env>.tfvars`; `*.auto.tfvars` loads in every environment; validation blocks POC switches in prod |
| Console and Terraform both edit a resource | `references/terraform-structure.md` | One owner per resource; `removed` with `destroy = false` hands it to the console |
| Multi-env pipelines | `references/cicd-patterns.md` | Per-branch backend keys, env resolver, ephemeral cleanup |
| Promotion and saved plans | `references/cicd-patterns.md` | Build once and promote the digest; dev re-plans on merge, prod applies the approved saved plan; plan files are cleartext |
| Pipeline safety | `references/cicd-patterns.md` | Concurrency per env, environment protection gates, drift detection |

## Critical Anti-Patterns

### Module Design
- **Don't** wrap single AWS resources in modules — encapsulate logical groupings (Lambda + Role + Log Group)
- **Don't** nest modules more than 2 levels deep — keep hierarchy flat

### IAM & Security
- **Don't** use `Resource: "*"` in IAM policies — scope to specific ARNs with conditions
- **Don't** attach `AdministratorAccess` to Lambda execution roles
- **Don't** omit `source_arn` on `aws_lambda_permission` when `principal` is a service — leaves the function open to confused deputy attacks across accounts
- **Don't** scope Lambda execution role logs permissions to `*` — pre-create `aws_cloudwatch_log_group` in Terraform and scope to that log group ARN; eliminates `logs:CreateLogGroup` on wildcard
- **Don't** use `sqs:*` on `*` for Lambda SQS consumers — only three actions are required: `sqs:ReceiveMessage`, `sqs:DeleteMessage`, `sqs:GetQueueAttributes`, scoped to the specific queue ARN
- **Don't** use `server_side_encryption { enabled = true }` alone for DynamoDB — no `kms_key_arn` uses AWS-owned key and fails Checkov CKV_AWS_119
- **Don't** rely on the default KMS key policy in production — the default `kms:*` on the account principal delegates access to any IAM role with `kms:*`; use explicit per-role statements
- **Don't** set `authorization_type = "NONE"` on `aws_lambda_function_url` — publicly invocable without auth; fires Checkov CKV_AWS_258
- **Don't** use `data "aws_secretsmanager_secret_version"` in Terraform ≥ 1.10 — use `ephemeral` to avoid writing the secret value to state

### Roots and Stateful Resources (databases)
- **Don't** put the network, the database and the service in one root. Split where the owner, the rate of change or the cost of a bad plan differs: network (rarely, often the platform team; a bad plan cuts every app's routes), data (rarely; a bad plan loses data), service (every release). Do not split further than that: each split adds a contract and an apply order, and alarms or a service's IAM role belong with the service. Each root has its own state ([Prescriptive Guidance](https://docs.aws.amazon.com/prescriptive-guidance/latest/terraform-aws-provider-best-practices/structure.html): split "parts of the architecture, such as the network or the data tier", not one module per resource type)
- **Don't** read another root's outputs with `terraform_remote_state`: the reader needs access to that root's whole state. Publish the values a consumer needs (endpoint, port, secret ARN, security group ID) to SSM parameters with fixed names, and read them with data sources
- **Don't** set a database master password from `random_password`, a variable or a literal: `password` and `master_password` are stored in plain text in state and plan files. Use `manage_master_user_password = true` (RDS creates it in Secrets Manager), or write-only `password_wo` (AWS provider 5.88+, Terraform 1.11+). The harness check `HARNESS_AWS_13` fails the first. [RDS password management](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html)
- **Don't** wire an RDS-managed secret into ECS and stop there. RDS rotates it every seven days by default, and ECS injects a secret only when a container starts ([ECS secrets](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html)), so a task started before a rotation opens new connections with the old password. Choose one and write it down: the app re-reads the secret when authentication fails, a forced new deployment follows each rotation, or rotation is changed by a recorded decision. Read the secret's JSON key names from a deployed secret before relying on them
- **Don't** leave deletion to defaults: set `deletion_protection = true`, `skip_final_snapshot = false` and a `final_snapshot_identifier`. The provider defaults leave deletion protection off
- **Don't** choose a database's KMS key later: an encrypted instance's key cannot be changed after creation ([RDS encryption](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Overview.Encryption.html)), and nor can the managed secret's (`master_user_secret_kms_key_id`). If the account requires customer managed keys, ask for them before the first apply
- **Don't** put schema migrations in the database root. The schema changes with the app's releases, and old and new tasks run together during a rollout: a migration must work with both versions (expand, then contract). Flyway serialises concurrent migrators with a database lock ([Flyway FAQ](https://documentation.red-gate.com/fd/frequently-asked-questions-277579363.html)); that solves concurrency, not compatibility
- **Don't** size the pool without the database's limit: tasks × pool size must stay under `max_connections`, which RDS computes from the instance's usable memory. Past that, or with heavy task churn, consider RDS Proxy ([RDS Proxy](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html))

### CI/CD
- **Don't** run `terraform apply`, `destroy`, `state` commands, `-target` or `-auto-approve` from an agent session. Apply runs in CI from the approved saved plan. The `aws-iac-team-harness` skill installs the checks and the reference workflow.
- **Don't** store AWS credentials as GitHub/CI secrets — use OIDC federation
- **Don't** apply to prod without an approved saved plan. Dev may re-plan and apply on merge, because the pull request's plan is stale by then
- **Don't** accept "apply only with `-target`" as a working rule. It means a resource has two owners; give each one owner (`terraform-structure.md`). The one exception is a first deploy that must create the image repository before an image can exist (`aws-ecs-fargate` → Images); it runs once and then stops
- **Don't** trust an apply role only for `ref:refs/heads/main` when the job uses an `environment`. Its OIDC `sub` is the environment form
- **Don't** keep saved plan files as long-lived CI artifacts. They hold sensitive values in cleartext
- **Don't** use `cancel-in-progress: true` on apply/destroy jobs — cancelling mid-apply corrupts state
- **Don't** skip `default_tags` with `Branch` tag — orphaned resources become untrackable
- **Prefer** object format `environment: { name: ${{ needs.x.outputs.y }} }` for dynamic environment names — more explicit, avoids ambiguity in YAML parsers
- **Don't** rely on dynamic `environment: name:` without pre-creating the environment in repo settings — non-existent names silently create unprotected environments with no reviewers

## Decision Frameworks

### When to Create a Module
| Create a Module | Use Resource Directly |
|-----------------|----------------------|
| 3+ resources always deployed together | Single resource with no dependencies |
| Reused across 2+ environments or repos | One-off resource |
| Encapsulates non-obvious wiring (IAM + resource) | Simple resource with standard config |

## Version Matrix

| Feature | Terraform Core | Terraform AWS Provider |
|---------|---------------|------------------------|
| S3-native state locking (no DynamoDB lock table) | 1.10+ | any |
| Ephemeral resources for secrets | 1.10+ | any |

## Cost questions

For prices, use the AWS Pricing MCP server (`awslabs.aws-pricing-mcp-server`). Its [README](https://github.com/awslabs/mcp/tree/main/src/aws-pricing-mcp-server) has the setup. Prices in this skill are dated examples, not quotes.

---

## Reference Loading Strategy

Load **only** the reference file that matches the user's question. Never bulk-load all three.

| User is asking about | Load |
|---------------------|------|
| Module structure, naming, state, backend buckets, several environments, console ownership | `references/terraform-structure.md` |
| IAM policies, least privilege, role design, SCPs, Checkov checks, KMS, secrets in state, OIDC | `references/security-iam.md` |
| CI/CD, GitHub Actions, OIDC, pipelines, promotion, saved plans, ephemeral envs, drift | `references/cicd-patterns.md` |

For infrastructure **reviews**: load `terraform-structure.md` and `security-iam.md`. Only add `cicd-patterns.md` if the review scope includes pipeline config.
