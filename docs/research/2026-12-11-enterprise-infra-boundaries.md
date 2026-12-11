# Enterprise infrastructure boundaries for `creating-aws-projects`

Date: 2026-12-11. Scope: research only; no code changed. Sources are primary (AWS docs, HashiCorp docs, provider repo, Copier docs, Backstage docs, Copilot docs). Items marked **(not re-checked)** come from memory or a search snippet I did not open; **(reasoning)** marks my own inference.

## Summary

1. Put RDS in its own Terraform root (data), separate from the service root and from the network root. Terraform runs in one root module at a time, and each root has its own state (Prescriptive Guidance, "Terraform always runs in the context of a single root module").
2. Use `manage_master_user_password = true` for RDS. RDS generates and rotates the password in Secrets Manager. The `random_password` route puts the plaintext in state; `password_wo` avoids state but the provider docs say plain-text `password` values are stored in raw state.
3. Share values between roots through SSM parameters with fixed names, read with data sources. Avoid `terraform_remote_state`: it needs access to the full state.
4. Aurora Serverless v2 has a 0.5 ACU granularity and can pause to zero. For a small, steady service a provisioned RDS instance is the simpler default (reasoning; I did not check pricing).
5. Deletion protection, a final snapshot, and a retained backup window are explicit arguments on `aws_db_instance`. Set them; the provider defaults do not protect the database.
6. Tasks in public subnets with public IPs change egress IP. A partner allow-list needs NAT with Elastic IPs (or fixed egress), which the current ecs-web template does not provide. Its network answer is "public subnets" only.
7. ECS Express Mode picks the network from the subnets it is given: public subnets give an internet-facing ALB and tasks with public IPs; private subnets (no internet gateway route) give an **internal** ALB and no public IPs ([Express Mode work page](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-work.html)). So Express cannot run an internet-facing API whose tasks sit in private subnets behind NAT: a public API with fixed egress IPs needs a plain ECS service and ALB, not Express.
8. Shared VPCs (RAM) let a participant create tasks, ENIs and security groups in the shared subnets, but not route tables, NAT gateways, internet gateways or subnets. An app root in a participant account can attach to subnets but cannot build its own network.
9. For choosing inputs, Copier `when` skips questions and Backstage `when`/`if` hide steps; the scaffolders I checked ask for missing inputs as flags or prompts, and Copilot lets you skip prompts with flags.
10. The skill already has the right instincts (SSM network handoff, refusal gates for WAF/allow-lists). Its main gap is that it renders a half-stack and asks the user to fill the holes, instead of routing to the data and network roots that the app needs.

---

## 1. State and stack boundaries

### What the sources say

- Prescriptive Guidance: "Terraform always runs in the context of a single root module." It also says to "Split a large design into nested modules that match parts of the architecture, such as the network or the data tier, instead of one module for each resource type." ([Terraform AWS provider best practices, code base structure](https://docs.aws.amazon.com/prescriptive-guidance/latest/terraform-aws-provider-best-practices/structure.html))
- Same page, on modules: "A module is worth its cost when it gives a name to something that your architecture talks about, such as a VPC network baseline, a data tier, or an application service." Split "when several teams or environments need the same set of resources, not for every group of resources." (same URL)
- Same page, on providers: "Configure providers in the root module." Each provider configuration works in one account. Cross-account work uses aliased providers. (same URL)
- HashiCorp, workspaces: "Workspaces are not appropriate for system decomposition or deployments requiring separate credentials and access controls." ([Terraform workspaces](https://developer.hashicorp.com/terraform/language/state/workspaces))
- HashiCorp, module composition: "we strongly recommend keeping the module tree flat, with only one level of child modules." Callees "receive their dependencies from the root module." ([Module composition](https://developer.hashicorp.com/terraform/language/modules/develop/composition))
- AWS DevOps blog (search snippet, not opened): a serverless app split into three stacks, network owned by infra and compute/data by app team, with "visibility gaps" as the cost of state splitting. ([Tracing failures across Terraform state boundaries](https://aws.amazon.com/blogs/devops/tracing-failures-across-terraform-state-boundaries-with-aws-devops-agent/)) (not re-checked: article body did not load)
- HashiCorp recommended practices (HCP Terraform): the overview page loaded but the detailed part1/part3 pages did not. Lifecycle and blast-radius wording **(not re-checked)**.

### Split by what changes at a different rate

| Root | Changes | Owner | Typical state risk | Notes |
| --- | --- | --- | --- | --- |
| `network` | Rarely (CIDRs, NAT, endpoints) | platform team, or the skill's network template | A bad plan can remove routes for every app | Publishes IDs to SSM |
| `data` (RDS, secret, DB security group) | Rarely (sizes, versions) | app team | Destroy loses data; the password lives here | Deletion protection, final snapshot |
| `service` (ECR, ECS/Express, ALB, IAM, alarms) | Every release | app team | Frequent plans touch only service resources | Reads network and data by SSM |
| `bootstrap` (state bucket, CI OIDC role) | Once | platform team | Compromise of CI role | Outside app roots |

Reasoning: this matches the blast-radius argument in the AWS blog snippet above. Each row is a separate `terraform plan`, so a service deploy never plans the VPC or the database. The current single-stack output does plan them on every deploy, which is why it is risky.

### Sharing outputs between roots

| Method | How | Trade-off | Source |
| --- | --- | --- | --- |
| SSM Parameter Store, fixed names, read by `data "aws_ssm_parameter"` | Network root writes `/landform/network/<name>/public-subnet-ids` (already done by the network template) | Contract is a name; no access to other state; works across accounts with the right role; a missing parameter fails the plan clearly | Repo: `templates/network/template/infra/main.tf` lines 63-86; ecs-web `main.tf` line 12 |
| `terraform_remote_state` | Reads another root's state | "its user must have access to the entire state snapshot, which often includes some sensitive information." Do not use it "if any of the resources ... work with data that you consider sensitive." | [Remote state data source](https://developer.hashicorp.com/terraform/language/state/remote-state-data) |
| HCP Terraform `tfe_outputs` | Reads outputs only | "it does not require full access to workspace state to fetch outputs." Needs HCP Terraform | same page |
| Data lookup by tag | `aws_subnets` filtered by tag | Works without a contract but breaks silently when tags drift | (reasoning) |

Recommendation: SSM with fixed names, which the skill already uses for networks. Extend the same pattern to the data root (endpoint, port, database name, secret ARN, DB security group ID).

---

## 2. Database specifics

| Topic | Finding | Source |
| --- | --- | --- |
| RDS vs Aurora Serverless v2 | Aurora Serverless v2 scales "in increments of half-ACUs" and "can scale to zero with automatic pause". Built for "variable workloads" and "development and testing". For a steady small service, a provisioned RDS instance is simpler; this is a judgement (reasoning). | [Aurora Serverless](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.html) |
| Managed master password | `manage_master_user_password = true`: "RDS generates the master user password and manages it throughout its lifecycle in Secrets Manager." Default rotation is every seven days. Deleting the DB deletes the secret. | [RDS password management](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html); [provider `aws_db_instance`](https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/main/website/docs/r/db_instance.html.markdown) |
| `random_password` in state | The provider docs: "All arguments including the username and password will be stored in the raw state as plain-text." | same provider doc |
| Write-only `password_wo` | "Write-Only argument `password_wo` is available to use in place of `password`." Requires `password_wo_version`; "Cannot be set if `manage_master_user_password` is set to `true`." Write-only needs Terraform 1.11.0 or later. The page does not name the provider version that added it. | same provider doc; [Ephemeral values and write-only arguments](https://developer.hashicorp.com/terraform/language/manage-sensitive-data/ephemeral): "Terraform does not store them in state or plan files." |
| Preference | Use the RDS-managed secret. Use `password_wo` only when a password must come from elsewhere. Managed rotation changes the password; the app must read the secret on start or rotation. | (reasoning, from the two sources above) |
| Deletion protection | Provider: "The database can't be deleted when this value is set to `true`." Default `false`. The console turns it on by default for new instances. | provider doc; [Deleting a DB instance](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_DeleteInstance.html) |
| Final snapshot | `skip_final_snapshot` defaults to `false`; `final_snapshot_identifier` "Must be provided if `skip_final_snapshot` is set to `false`." | provider doc |
| `prevent_destroy` | Terraform lifecycle meta-argument; not checked against a source (**not re-checked**). | — |
| IAM database auth | "Each token has a lifetime of 15 minutes." Supported for MariaDB, MySQL, PostgreSQL. Needs 300-1000 MiB extra memory on the instance. CloudTrail and CloudWatch "don't log IAM authentication" for token generation. | [IAM database authentication](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.html) |
| Connection limits vs task count | Each task opens its own pool; `tasks x pool size` must stay under the instance's `max_connections`. Not sourced here (**not re-checked**). | — |
| RDS Proxy | Pools connections; the Aurora page lists it as a feature for scale. Use when tasks x pool exceeds the limit. Trigger point is (reasoning). | [Aurora Serverless](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.html) |
| Flyway at start vs separate task during rolling deploy | Express Mode and ECS rolling deployments run old and new tasks together (the skill's own `patterns.md` states it). Start-up migration means two schema versions meet. Recommendation to run migrations as a one-off task before the rollout, with backward-compatible migrations (expand, then contract) — **(reasoning; not re-checked against a source)**. | skill `references/patterns.md` |

---

## 3. Network cases

### a. No network exists (sandbox or greenfield)

- Create a VPC in its own root (the skill's `network` template does this). NAT modes in the template: `none`, `single`, `per-az`, with costs "about 32 USD a month plus data" (skill's own `patterns.md`; not re-checked against pricing).
- VPC endpoints vs NAT cost: the ECR docs list the endpoints a private task needs: "Amazon ECS tasks hosted on Fargate using platform version 1.4.0 or later require both Amazon ECR VPC endpoints and the Amazon S3 gateway endpoints." Logs: "com.amazonaws.{{region}}.logs" interface endpoint is required for `awslogs` on Fargate without an internet gateway. Secrets Manager and SSM endpoints: **(not re-checked)**. ([ECR VPC endpoints](https://docs.aws.amazon.com/AmazonECR/latest/userguide/vpc-endpoints.html))
- Task networking: the ECS page opened was EC2-specific and did not settle Fargate public IP rules (**not re-checked** for Fargate).

### b. Platform team provides the network

- **Shared VPC via RAM.** "After a subnet is shared, the participants can view, create, modify, and delete their application resources in the subnets shared with them." ([Share your VPC subnets](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-sharing.html))
  - Participant **cannot**: "work with route tables", create/attach/delete internet gateways, "create, delete, or describe NAT gateways", "create, delete, or replace NACLs", "modify shared subnets", attach transit gateways, modify the VPC. ([Responsibilities and permissions](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-share-limitations.html))
  - Participant **can**: create ENIs and security groups it owns; "launch instances using non-default security groups ... unless the security group is shared with them".
  - Participant **cannot** use the default security group of the owner's VPC.
  - Enabling RAM sharing inside an organization: "you must first use the AWS RAM console or AWS CLI to enable sharing with AWS Organizations." ([RAM sharing](https://docs.aws.amazon.com/ram/latest/userguide/getting-started-sharing.html))
  - "VPC owners can't share subnets that are in a default VPC." (same limitations page)
  - Implication for the skill: a participant account's app root can take `subnet_ids` and create its own security groups, but cannot add NAT, routes or an internet gateway. Egress IP control must come from the owner.
- **Control Tower / Landing Zone Accelerator / AFT.** Not researched in depth (**not re-checked**). The LZA SSM path `/accelerator/network/vpc/<VPC-name>/id` and subnet path `/network/vpc/${0}/subnet/${1}/id` appeared in search results and a GitHub issue; I could not open the page that states them (search snippet only). Use the LZA docs to confirm before depending on them.
- **Transit Gateway with central egress, IPAM, inspection VPC, mandatory endpoints**: not researched (**not re-checked**). Reasoning: these change routing and CIDR allocation, not the app root, so the app root only needs subnet IDs and endpoint presence.

### c. How the workload discovers the network

| Method | Works with | Source / status |
| --- | --- | --- |
| Explicit `subnet_ids` answer | Any provider | Current template; `templates/ecs-web/copier.yml` validator |
| SSM parameters with a published name | Network root (own template) and LZA-style publishers | Current template; LZA names from search snippet only |
| Tags | Platform accounts that tag consistently | Reasoning; not checked against a source |
| Outputs / `terraform_remote_state` | Same organization, same state access | Sensitive; see section 1 |

What the platform team actually publishes is the open question. Ask for a contract (names and types) rather than assuming LZA paths.

### d. Stable egress IPs and ALB scheme

- **Egress IPs for partner allow-lists.** A NAT gateway has an Elastic IP; tasks in private subnets send outbound traffic through it. The current ecs-web template runs tasks in public subnets, so outbound IPs change. The skill's `patterns.md` already says so. The NAT gateway docs were not opened (**not re-checked**); the mechanism is standard.
- **ALB internal vs internet-facing.** Express Mode sets the scheme from the subnets, not from a field: "Creates an Internet-facing load balancer ... when public subnets are provided. Creates an Internal load balancer ... when private subnets are provided." ([work page](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-work.html)). Copilot, for comparison, has an explicit Backend Service type for internal-only services ([env init](https://aws.github.io/copilot-cli/docs/commands/env-init/)).
- **Private ECR, no NAT**: endpoints needed (section 3a). S3 gateway endpoint is required because "Amazon ECR uses Amazon S3 to store your image layers."

### e. Other enterprise constraints

Not researched against sources in this pass (**not re-checked**): SCPs denying regions or actions, permission boundaries on IAM roles, mandatory tags, KMS customer-managed keys, "no public IP" policy, central log accounts, one account per environment, platform-owned state buckets, CI-only applies. Reasoning: these constrain what the template may create (for example a permission boundary ARN as an answer, or a KMS key ARN for RDS and Secrets Manager via `master_user_secret_kms_key_id`, which is sourced above).

### f. ECS Express Mode and private networking

- Express Mode "Amazon ECS Express Mode services support either public or private HTTPS applications" (Express overview).
- The subnets decide both the ALB scheme and task IPs. "If you provide custom public subnets, Express Mode will provision an internet-facing ALB and turn on assignPublicIP for your tasks. If you provide private subnets (subnets without an internet gateway in their route table), Express Mode will provision an internal ALB." assignPublicIp "is disabled if you provide a private subnet, and you are then responsible for configuring a NAT gateway if your tasks need internet access." ([work page](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-work.html)). The `CreateExpressGatewayService` request itself has only `subnets` and `securityGroups` ([API reference](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_CreateExpressGatewayService.html)).
- Terraform `aws_ecs_express_gateway_service`: "At least 2 subnets must be specified"; no public-IP or internal option named on the page. ([provider doc](https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/main/website/docs/r/ecs_express_gateway_service.html.markdown))
- "the first Express Mode service for a VPC defines the subnets associated with either the internet-facing or internal load balancer for that VPC"; up to 25 services share one ALB; load balancer configuration "can not be updated" ([work page](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-work.html)). The pages do not mention VPC endpoints.
- Conclusion: Express supports (i) public API, public tasks, changing egress IPs — today's ecs-web; (ii) internal API, private tasks, egress via NAT or none. It does **not** support a public API with private tasks, which is what a public webhook sender with allow-listed egress needs. That case needs a plain `aws_ecs_service` behind an internet-facing ALB, i.e. a new pattern, not an ecs-web option. (Inference from the quoted rule; a sandbox run would confirm.)

---

## 4. Asking the user

| Scaffolder | How it gathers network/infra inputs | Source |
| --- | --- | --- |
| AWS Copilot | `init` and `env init` prompt for missing values; "You can skip the prompts by providing information via flags." Import flags: `--import-vpc-id`, `--import-public-subnets`, `--import-private-subnets`, `--import-cert-arns`. `--default-config` "Skip prompting and use default environment configuration." | [env init](https://aws.github.io/copilot-cli/docs/commands/env-init/); [init](https://aws.github.io/copilot-cli/docs/commands/init/) |
| Backstage software templates | Parameters are a sequence in the UI; steps have `if:` ("skip the step if not truthy") and parameter-level `when` that "conditionally show or hide entire steps". | [Writing templates](https://backstage.io/docs/features/software-templates/writing-templates/) |
| Copier | `when` on a question: "Condition that, if `false`, skips the question." Defaults can use Jinja from earlier answers. Interactive answers are not Jinja-rendered. | [Copier configuring](https://copier.readthedocs.io/en/stable/configuring/) |
| AWS Proton | Not checked (**not re-checked**). | — |

### Proposed questionnaire (3-5 gates)

Read first, ask second. The skill should read the repo for language, image build, existing Terraform, existing `docker-compose` or `application.yml` settings, and the account (`aws sts get-caller-identity`, `ssm get-parameters-by-path` under the expected prefix, `ec2 describe-vpcs` for a default VPC).

| # | Question | Default | If answered | Path |
| --- | --- | --- | --- | --- |
| G1 | Where does the network come from? (a) new sandbox network, (b) platform team network with subnet IDs or SSM prefix | (a) if none found | (a) render `network` first; (b) take IDs | network root / reuse |
| G2 | Must outbound calls come from fixed IPs? | yes if the app calls partner APIs with allow-lists (read from code: webhook targets, payment clients) | yes: NAT with EIPs (or stop: template does not fit); no: public subnets OK | egress path |
| G3 | Does the app need a database? (read from `pom.xml`/Flyway/JDBC URL first) | yes if Flyway or JDBC found | render `data` root; wire by SSM | data root |
| G4 | Who may call the API? (public or internal) | public needs `public_reason` | internal: Express with private subnets gives an internal ALB | service |
| G5 | Which environments and accounts? | one dev account | one root per env, account ID per env | state |

Each question has a default that is safe (fail closed: private, with NAT and deletion protection). Anything that could be read from the repo is not asked.

---

## 5. Assessment of the current skill

### Does well

- Renders from tested templates with mocked plan tests and probes; the gate and profile rules are explicit (`profiles.py`, `copier.yml` validators).
- Network handoff by SSM name (`/landform/network/<name>/public-subnet-ids`) and subnet validation (same VPC, two AZs).
- Refusal rules that match sources: WAF/own listener rules do not fit Express (cited in `patterns.md`); IAM role separation, scoped invoke, explicit auth decision; secrets never in Terraform (`secret_names` through the `secret` block; `environment` values are visible to `ecs:DescribeTaskDefinition`, the code comment says).
- Asks the partner-allow-list question and says the template does not fit rather than hiding it (`SKILL.md` step 4).
- `--infra-only` keeps the app's own image and writes only `infra/`.

### Gets wrong or misses

1. **Renders half a stack and leaves holes.** `DB URL` and user are placeholders; no database is created; the app starts against localhost defaults. Step 4 says "render anyway" for questions it cannot answer.
2. **No `data` root.** The database is the most stateful thing in the app, and the skill has no template for it. Nothing ties RDS lifecycle to the app.
3. **Public subnets only.** `network` publishes private subnet IDs and the NAT mode, but ecs-web reads only `public-subnet-ids`. Allow-listed egress is impossible in the current path. The `SKILL.md` says it "does not fit" but the workflow still renders.
4. **No stable egress.** The network template can create NAT (`nat_mode`), but does not expose or document EIP IDs for allow-lists.
5. **Secret wiring for a managed DB password is missing.** The `secret_names` path expects a Secrets Manager secret the skill creates with one JSON key per name, set by the AWS CLI. An RDS-managed secret is created by RDS and has its own shape (not re-checked: key names). The skill has no way to consume it.
6. **Migrations not addressed.** No one-off migration task; the app runs Flyway at start, which the skill does not check (reasoning: the skill's own `patterns.md` says both copies run together).
7. **Enterprise cases a–e not covered.** No platform-network contract beyond subnet IDs, no permission boundary, no KMS, no SCP awareness, no account vending.
8. **No path for a public API with fixed egress.** Express ties public ALB to public tasks (section 3f), so ecs-web cannot be given private subnets for that case; the skill needs a different pattern for it.
9. **Single-stack output** is not produced by the skill, but the team's hand-written run was; the skill's answer should be separate roots, which it currently cannot give for a database.

---

## 6. Improvements (smallest first)

| # | Change | Covers | Maintenance cost |
| --- | --- | --- | --- |
| 1 | Make G1-G3 gates in `SKILL.md` step 4: if the app needs a database or fixed egress IPs, stop and offer the `data`/`network` path instead of "render anyway". Text only. | Gaps 1, 3; cases 3d, 3b | Low: prose, plus a test in `test_template_render.py` that the gate text exists |
| 2 | Add `data` template: RDS PostgreSQL (provisioned), `manage_master_user_password = true`, `deletion_protection = true`, `skip_final_snapshot = false`, `final_snapshot_identifier`, DB security group, publish endpoint, port, DB name, secret ARN to SSM under `/<project>/<env>/data/`. New profile, tests, runbook. | Gap 2, case 3a/3b | Medium: a new template and profile; RDS engine version to track (every 180 days per the profile rule) |
| 3 | Fixed egress: network outputs NAT EIP IDs when `nat_mode != none`. For an **internal** API, ecs-web takes private subnets (Express then makes an internal ALB). For a **public** API with fixed egress, Express cannot do it (3f): add an `ecs-alb` pattern (plain ECS service + internet-facing ALB + private tasks), or say the skill does not fit. | Gap 3, 4; case 3d | Medium for the internal option; high for a new pattern (template, profile, sandbox evidence) |
| 4 | Consume the data root: ecs-web takes `data_ssm_prefix`; env gets host, port, DB name; password via `secret` block using the RDS-managed secret ARN, key names verified in sandbox. | Gap 5 | Medium: depends on 2 and on verified RDS secret JSON |
| 5 | One-off migration task (Express/ECS run-task before the rollout) and a runbook entry; app-side rule for backward-compatible migrations. | Gap 6 | Medium: new template output; reasoning-based, sandbox to confirm |

Platform-network contract (case 3b-3c) is a separate decision: ask the platform team for SSM names and types, then add an answer `network_ssm_prefix`. Cost: small in code, large in coordination. Not in the top five because it depends on a team outside this repo.

### Proposed Terraform roots for this kind of app

```
bootstrap/   (platform)   state bucket, CI OIDC role
network/     (platform or network template)
             VPC, subnets, NAT (+EIPs), endpoints
             -> SSM: /<proj>/network/<name>/{vpc-id,public-subnet-ids,private-subnet-ids,nat-eip-ids}
data/        (app team)   RDS PostgreSQL, managed secret, DB SG, deletion protection
             -> SSM: /<proj>/<env>/data/{endpoint,port,name,secret-arn,security-group-id}
service/     (app team)   ECR, ECS (Express or plain), ALB, IAM, alarms, log groups
             <- reads network and data via SSM data sources
```

Flow: `network` and `data` are applied rarely; `service` reads their SSM names. No root reads another's state file. A release runs `service` only, plus the migration task (improvement 5).

Reasoning on account layout: one account per environment is common; a shared-VPC participant account can run `service` and `data` on platform subnets, but not `network` (section 3b).

---

## 7. Where sources disagree or are contested

- Splitting state: the Prescriptive Guidance and HashiCorp both favour modules by architecture part, not per resource; the AWS DevOps snippet notes visibility costs of state splits. Contested in practice (single stack is easier to debug). Recommendation here depends on team size; I recommend splitting only at the network, data and service seams.
- `password_wo` vs managed password: both are first-party. Managed rotation changes the password on schedule, which the app must tolerate; `password_wo` leaves rotation to the team. Choose by who owns rotation.
- Express Mode private networking: settled by the work page (3f); the internal-vs-public coupling is documented, VPC endpoints are not.

---

## 8. Could not answer from primary sources

- Control Tower, LZA and AFT: partly answered in 9.1 (VPC parameter path) and 9.2 (vended VPC, default VPC). Still open: LZA subnet parameter path, LZA network config (central egress, RAM), Control Tower baseline SCPs.
- Transit Gateway central egress: answered in 9.3 (routing and NAT IPs). Still open: IPAM, inspection endpoint policy, pricing.
- Enterprise SCPs, permission boundaries, KMS policy, mandatory tags: answered in 9.5, 9.6 and 9.7. Still open: SCPs on public IPs or internet gateways, tag policies, mandatory tag rules.
- Whether Express Mode needs VPC endpoints in private subnets without NAT (pages silent). Still open for Express; the Fargate answer is in 9.4.
- Stable egress via NAT EIPs: answered in 9.3 (NAT gateway IPs are the outbound source). NAT pricing still open.
- Flyway/migration ordering in rolling deployments: partly answered in 9.10 (Flyway database lock; no AWS pre-deploy hook found). Still open: Flyway behaviour at Spring Boot startup, readiness probes.
- Connection-limit arithmetic (RDS `max_connections` formula) and RDS Proxy trigger point: formula answered in 9.11 (snippet only); RDS Proxy behaviour answered in 9.11. Trigger point still open.
- The provider version that added `password_wo` on `aws_db_instance`: answered in 9.9 (5.88.0).
- The exact key names inside an RDS-managed secret: still unanswered (9.8).
- HCP Terraform recommended-practice pages part1/part3 (did not load).
- AWS Proton.

---

## 9. Second pass: enterprise constraints

Scope: the eleven questions of the second brief, from primary sources. "Opened" means the page body was read. Items marked **(snippet only)** come from a search result and were not opened. No AWS API was called. Open items are listed in section 8.

### 9.1 Landing Zone Accelerator (LZA): SSM names and network config

- VPC ID parameter: `/accelerator/network/vpc/<VPC-name>/id`. The path appears in an error message quoted in a GitHub issue ("Unable to fetch parameters [/accelerator/network/vpc/Prod/id]"). The same issue has a maintainer statement: "As of v1.4.0 of the solution, any VPCs with shared subnets should have their SSM parameters shared cross-account to all of the share targets." ([LZA issue #151](https://github.com/awslabs/landing-zone-accelerator-on-aws/issues/151), opened; a user report and maintainer comment, not source code).
- Subnet ID parameter: the LZA parameter-store page lists `/network/vpc/${0}/subnet/${1}/id` (**snippet only**, [LZA parameter store](https://docs.aws.amazon.com/solutions/latest/landing-zone-accelerator-on-aws/accessing-solution--outputs-through-parameter-store.html)). The `/accelerator` prefix in front of it is my inference (reasoning), matching the VPC path above. Not confirmed in source.
- Source tree: a guessed file path under `source/packages/@aws-accelerator/accelerator/lib/` returned 404. The implementation guide PDF did not render (binary only). The `aws/lza-universal-configuration` networking doc describes sharing subnets per account or OU (**snippet only**, [lza-universal-configuration networking](https://github.com/aws/lza-universal-configuration/blob/main/docs/05-Networking/index.adoc)).
- Central egress and shared VPC via RAM in LZA: not confirmed from an opened page. The first-pass RAM rules (section 3b) still describe what a participant can do.

### 9.2 Control Tower and Account Factory for Terraform (AFT)

- A vended account gets a Control Tower VPC. It "is not the same as the AWS default VPC." Each such VPC has three Availability Zones (two in us-west-1), one public and two private subnets per AZ by default (nine subnets). Enabling public subnets in Account Factory creates a NAT gateway, billed by Amazon VPC. ([Control Tower and VPCs](https://docs.aws.amazon.com/controltower/latest/userguide/vpc-concepts.html), opened)
- Default VPC: Control Tower "automatically deletes the default VPC in your selected governed Regions ... for accounts that you create from the AWS Control Tower console." It does not delete it in existing or enrolled accounts. (same page, opened)
- AFT's feature option "Deleting the AWS default VPC in the AFT management account" applies to the AFT management account only. (same AFT overview, opened: [AFT overview](https://docs.aws.amazon.com/controltower/latest/userguide/aft-overview.html)). The claim that AFT does not delete default VPCs in accounts it provisions is from the feature-options page (**snippet only**).
- AFT scope: the overview says the AFT pipeline "is not intended for use in deploying resources, such as Amazon EC2 instances, that your accounts require to run your applications." So application infrastructure does not belong in AFT customizations. (same AFT overview, opened)
- Baseline SCPs and guardrails beyond Region deny: not researched in this pass.
- Opt-out of the Control Tower VPC: the walkthrough page (**snippet only**, [configure without a VPC](https://docs.aws.amazon.com/controltower/latest/userguide/configure-without-vpc.html)).

### 9.3 Centralized egress through Transit Gateway

The Prescriptive Guidance "centralized egress" page returned 404. The AWS whitepaper "Building a Scalable and Secure Multi-VPC AWS Network Infrastructure" (section "Using the NAT gateway with AWS Network Firewall for centralized IPv4 egress", opened: [whitepaper](https://docs.aws.amazon.com/whitepapers/latest/building-scalable-secure-multi-vpc-network-infrastructure/using-nat-gateway-with-firewall.html)) states:

- "Continue to use a default route in RT1 pointing all traffic to egress VPC." Spoke route tables point their default route at the Transit Gateway, which forwards to the egress VPC.
- "AWS Network Firewall does not perform network address translation for you, this function would be handled by the NAT gateway." and "return traffic will be forwarded to the NATGW IPs by default." Outbound source IPs are the egress NAT gateways' addresses.
- "Consider deploying Transit Gateway and egress VPC in a separate Network Services account to segregate access based on delegation of duties."

Implications for a workload account (reasoning, drawn from the above):
- The spoke needs no NAT gateway or internet gateway, so the skill must not create them when the network is centralized.
- Partner allow-lists are answered by the platform team's NAT Elastic IPs, not by anything the app root creates.
- Routes belong to the network team. The app root can check that its subnets have a default route to a Transit Gateway or NAT, but it cannot change them.
- Pricing: the whitepaper says centralized NAT through Transit Gateway adds a Transit Gateway data charge (**snippet only**, same whitepaper family). Not sourced in full.

### 9.4 VPC endpoints and public IPs for Fargate

From the [Fargate task networking page](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-networking.html) (opened):
- "When using a public subnet, you can optionally assign a public IP address to the task's ENI." "When using a private subnet, the subnet can have a NAT gateway attached."
- "When using container images that are hosted in Amazon ECR, you can configure Amazon ECR to use an interface VPC endpoint and the image pull occurs over the task's private IPv4 address."
- Dual-stack VPCs: for launch-time calls to ECR, SSM and Secrets Manager, "the public subnet's route table needs IPv4 (0.0.0.0/0) route to an internet gateway and the private subnet's route table needs IPv4 (0.0.0.0/0) route to an NAT gateway."

From the [ECS interface VPC endpoints page](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/vpc-endpoints.html) (opened), Fargate section:
- "Tasks using Fargate don't require the interface VPC endpoints for Amazon ECS" (`ecs`, `ecs-agent`, `ecs-telemetry`).
- Needed for private image pulls: the ECR interface endpoints (`ecr.api`, `ecr.dkr`). The S3 gateway endpoint is in the ECR page (first pass, section 3a).
- Needed to read secrets: the Secrets Manager interface endpoint.
- Needed for logs: "If your VPC doesn't have an internet gateway and your tasks use the `awslogs` log driver ... you must create an interface VPC endpoint for CloudWatch Logs" (`logs`).
- "The security group attached to the VPC endpoint must allow incoming connections on TCP port 443 from the private subnet of the VPC." Endpoints do not work cross-Region.
- SSM: the Fargate table lists "Retrieving secrets from Secrets Manager or Systems Manager" as a traffic flow, but the pages opened give no SSM endpoint rule. Whether an SSM interface endpoint is needed for SSM-parameter secrets is unanswered.

Public IP rule: the ECS Express work page (first pass, 3f) says `assignPublicIp` is turned on for public subnets and disabled for private ones. The Fargate page confirms the public-IP option only exists with a public subnet.

### 9.5 Permission boundaries

From the [IAM permissions boundaries page](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_boundaries.html) (opened):
- "A permissions boundary is an advanced feature for using a managed policy to set the maximum permissions that an identity-based policy can grant to an IAM entity." Effective permissions are the intersection of the identity policy and the boundary.
- Delegation pattern: the example allows creating users only with `"iam:PermissionsBoundary"` set to a named boundary policy (`StringEquals` condition), and denies edits to that boundary policy and removal of boundaries.
- A boundary "does not provide permissions on its own." An explicit deny in a boundary overrides an allow.
- Secrets Manager: a resource-based policy can still grant `secretsmanager:GetSecretValue` past an implicit deny in a boundary (same page).
- Org membership: `organizations:DescribeOrganization` is required to view whether the account is in an organization (same page). Useful for detection.

What the template must accept (reasoning): the enterprise will attach a `iam:PermissionsBoundary` condition to role creation, so the template needs a `permissions_boundary` input (ARN, optional) and sets it on every `aws_iam_role` it creates. Without it, `CreateRole` fails with AccessDenied. The Terraform argument name is not re-checked in this pass. The condition key in the example is for user actions; the same key applies to role actions (reasoning).

### 9.6 SCPs commonly hit

- Region deny: Control Tower's landing-zone control `AWS-GR_REGION_DENY` is preventive ("Deny access to AWS based on the requested AWS Region for the landing zone"). It applies to OUs with `AWSControlTowerBaseline` enabled and is inherited down the hierarchy. The home Region cannot be denied. IAM and Organizations are exempt. "While the control is enabled, you will not be able to deploy resources in the denied Regions." An OU-level variant, `CT.MULTISERVICE.PV.1`, can target specific OUs. ([Region deny control](https://docs.aws.amazon.com/controltower/latest/userguide/region-deny.html), opened)
- Internet access: Control Tower has a control "Disallow internet access for an Amazon VPC instance managed by a customer", and an Account Factory setting that enables VPC internet access "overrides the control". ([Control Tower and VPCs](https://docs.aws.amazon.com/controltower/latest/userguide/vpc-concepts.html), opened). So the account may have a deny on internet access and an Account Factory setting that works against it. The skill cannot assume either.
- Public IPs or internet gateway creation: no opened page shows such an SCP. The Organizations SCP examples page (opened) has no region or internet gateway example. Unanswered.
- Tag policies and mandatory tags: not researched. Unanswered.
- Evaluation: "An explicit deny in any of these policies overrides the allow", and SCP, boundary and identity policy must all allow (IAM page, opened).

### 9.7 KMS customer managed keys

- RDS instance: "Once you have created an encrypted DB instance, you can't change the KMS key used by that DB instance." Choose the key at creation (`KmsKeyId` in the API). Unencrypted to encrypted needs a snapshot copy. ([RDS encryption](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Overview.Encryption.html), opened). The Terraform attribute name (`kms_key_id`) is not re-checked here.
- RDS-managed master secret: `MasterUserSecretKmsKeyId` sets the CMK. It cannot be changed after RDS manages the secret. The caller needs `kms:DescribeKey` on the CMK, and `kms:Decrypt`, `kms:GenerateDataKey` and `kms:CreateGrant` for a CMK on create or modify. Rotation needs `secretsmanager:RotateSecret`. If permissions break, `SecretStatus` becomes `impaired`. ([RDS password management](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html), opened)
- Secrets Manager secrets: any symmetric customer managed key can be used. "You can deny permission to the AWS managed key `aws/secretsmanager` and require secrets are encrypted with a customer managed key." `CreateSecret`, `GetSecretValue`, `PutSecretValue` and `UpdateSecret` need KMS permissions. The `kms:ViaService` condition key can limit a key to Secrets Manager. ([Secrets Manager encryption](https://docs.aws.amazon.com/secretsmanager/latest/userguide/security-encryption.html), opened)
- CloudWatch Logs: the key policy must have a service statement for `logs.<region>.amazonaws.com` with `kms:Encrypt`, `kms:Decrypt`, `kms:ReEncrypt*`, `kms:GenerateDataKey*` and `kms:Describe*`, scoped with `kms:EncryptionContext:aws:logs:arn` (an `ArnEquals` on the log group ARN, or `ArnLike` for the account). The caller that creates the log group with a key needs `kms:DescribeKey`. Only symmetric keys. The key must be in the same Region. ([CloudWatch Logs KMS](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/encrypt-log-data-kms.html), opened). A key the template creates without this statement will break log writes (reasoning on the failure mode; the page states the permission requirement).
- Task execution role: reading a secret needs `kms:Decrypt` on its CMK (reasoning from the Secrets Manager decrypt rule above).

### 9.8 RDS-managed master secret

- `manage_master_user_password = true` (`--manage-master-user-password`): "RDS generates the password and stores it in Secrets Manager", rotates every seven days by default, and deleting the DB deletes the secret. ([RDS password management](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html), opened)
- Secret ARN: `describe-db-instances` returns `MasterUserSecret` with `SecretArn`, `SecretStatus` and `KmsKeyId`. The sample ARN has the form `arn:aws:secretsmanager:...:secret:rds!db-...`. (same page)
- JSON key names: **not answered.** The RDS page opened does not show the JSON keys of the secret. Do not assume `username` and `password`. Check in a sandbox before the template depends on them.
- ECS `valueFrom` syntax: `arn:aws:secretsmanager:{region}:{account}:secret:{secret-name}:{json-key}:{version-stage}:{version-id}`. "If you do not specify a JSON key, then the full contents of the secret is used." Omitted fields keep their colons, e.g. `...:username1::`. ([ECS secrets as environment variables](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html), opened). Whether this works on an `rds!` secret name is not stated (reasoning: the syntax is generic, so it should).
- Rotation and an app that reads the password once: the ECS page says "Sensitive data is injected into your container when the container is initially started. If the secret is subsequently updated or rotated, the container will not receive the updated value automatically." RDS rotation changes the database password itself. So a task started before a rotation holds the old password (reasoning). New connections from that task fail after rotation until the task is replaced (forced new deployment) or the app reads the secret again. Existing open connections may keep working until they close.

### 9.9 `password_wo` on `aws_db_instance`

- The provider CHANGELOG's 5.88.0 section lists under ENHANCEMENTS: "resource/aws_db_instance: Add `password_wo` write-only attribute". At the `v5.88.0` tag the heading reads "(Unreleased)", so confirm the release date on the Terraform registry. ([terraform-provider-aws CHANGELOG at v5.88.0](https://github.com/hashicorp/terraform-provider-aws/blob/v5.88.0/CHANGELOG.md), opened)
- Requirements from the first pass still apply: Terraform 1.11 or later, `password_wo_version`, and not combined with `manage_master_user_password`.

### 9.10 Schema migrations on ECS rolling deploys

- No AWS-authored Prescriptive Guidance or docs page for running Flyway as a separate ECS task before a rollout was found. A re:Post thread (not primary) says ECS has no pre-deploy hook, and migrations at container start run once per task (reasoning: that is how the thread reads; it is not an AWS statement).
- AWS Database Blog, cross-account pipeline in which CodeBuild runs Flyway, and the pipeline polls for success (**snippet only**, [AWS Database Blog](https://aws.amazon.com/blogs/database/building-a-cross-account-continuous-delivery-pipeline-for-database-migrations/)). This is the AWS-side example of migrations as a separate pipeline step.
- Flyway locking (opened: [Redgate Flyway FAQ](https://documentation.red-gate.com/fd/frequently-asked-questions-277579363.html)): "Flyway uses the locking technology of your database to coordinate multiple nodes." "This ensures that even if multiple instances of your application attempt to migrate the database at the same time..." So concurrent starts are serialised by the database lock. The lock wait and its retry count (`lockRetryCount`, default 50 at one-second intervals) are from the Flyway 7.1.0 release note (**snippet only**, [flywaydb.org](https://flywaydb.org/blog/flyway-7-1-0)).
- Concurrency is solved by the lock; compatibility is not. Old and new tasks run together during a rolling deploy (skill's `patterns.md`). A start-time migration therefore runs while old code is still serving (reasoning). The schema must be backward-compatible (expand, then contract) either way.
- Flyway behaviour inside Spring Boot startup: not answered.

### 9.11 RDS connection limits and RDS Proxy

- Default `max_connections` (PostgreSQL): `LEAST({DBInstanceClassMemory/9531392}, 5000)`. MySQL: `DBInstanceClassMemory/12582880`. Both are from search results of AWS docs (**snippet only**). I could not open the parameter table page. The formula is from my reading of those results, not verified in full.
- `DBInstanceClassMemory` is not the instance's nominal memory: it "subtracts memory reserved for the operating system and the RDS processes ... the number is always somewhat lower than the memory figures shown in the instance class tables." ([RDS parameter formula variables](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ParamValuesRef.html), opened). So the limit must be read from the instance, not computed from the instance class.
- RDS Proxy (opened: [RDS Proxy](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html)): "RDS Proxy establishes a database connection pool and reuses connections in this pool." "To protect a database against oversubscription, you can control the number of database connections that are created." Application connections above the pool are "queued or throttled", and "If connection requests exceed the limits you specify, RDS Proxy rejects application connections."
- RDS Proxy constraints (opened): same VPC as the DB, not publicly accessible, one target DB instance per proxy, database credentials from Secrets Manager or IAM. Up to 200 secrets per proxy.
- Trigger point for adding a proxy: not in any opened source. Reasoning: add it when `tasks x pool size` approaches the instance's `max_connections`, or when task churn (deploys, scaling) opens many connections quickly. The sizing rule is my own.

### 9.12 What the skill should ask or detect

Reasoning on top of the sourced facts above. "Cited" means the call or key appears in a page opened in this pass; "not cited" means it is a standard call I did not verify. No call here is an AWS API call made during this research.

| Fact | Detect with a read-only call | Ask the user | Safe default |
| --- | --- | --- | --- |
| Network is platform-owned (LZA, shared VPC, central egress) | `ssm` parameters under `/accelerator/network/vpc/` (prefix from issue #151; the call is not cited, verify it exists). `ec2 describe-subnets` and `describe-route-tables` (not cited) to see a default route to a Transit Gateway or NAT. | Which subnet IDs or SSM names to use; whether egress is central. | Consume the subnets. Never create NAT or IGW in a spoke. |
| Egress IPs needed | Route target of the default route (not cited, see above). | Does a partner allow-list the app's outbound IP? | Yes: require NAT EIPs owned by the platform team. If none, stop: the template does not fit (existing G2). |
| Private subnets without NAT | Route table and endpoints (not cited). | Is there a NAT or endpoint set? | Require ECR `api` and `dkr` endpoints, S3 gateway, Secrets Manager and `logs` endpoints, or stop. |
| Default VPC present | `ec2 describe-vpcs --filters isDefault=true` (not cited). | None; report it. | Do not depend on it. Do not delete it (the skill has no right to). |
| Allowed Regions | Control Tower and SCP state (not cited, no call named). | Which Region to deploy into. | The Region in the request only; fail with a clear message if it is not allowed. |
| Permission boundary required | `iam get-role` shows `PermissionsBoundary` (not cited). Existing boundary policy (not cited). | The boundary ARN (or none). | Accept an optional `permissions_boundary`; set it on every role when given. |
| Org membership | `organizations:DescribeOrganization` (cited, permission in the IAM page). | None. | Treat as enterprise if the call succeeds. |
| RDS-managed secret | `rds describe-db-instances --db-instance-identifier` gives `MasterUserSecret` (cited). `secretsmanager describe-secret` for metadata (cited in the ECS page). Do not call `get-secret-value`; it returns the password. | Which KMS key for the secret. | Use the Secrets Manager default key unless the account requires a CMK. |
| Secret JSON keys | None. Needs a sandbox. | None. | Do not guess key names. Mark the secret step as blocked until verified. |
| Log group KMS key | `logs describe-log-groups --log-group-name-prefix` shows `kmsKeyId` (cited). `kms get-key-policy` (cited). | Which key to use. | Create the key with the logs statement in 9.7, or use no key and say so. |
| Migrations | None. | Whether migrations may run as a separate task or pipeline step. | Separate task before rollout, backward-compatible schema (reasoning). |
| Connection budget | Read the instance's `max_connections` parameter (not cited in this pass). | Expected task count and pool size. | Small pool per task; add RDS Proxy only when the budget is exceeded (reasoning). |

Questions the skill must ask (reasoning, one per gate):
1. Is the network owned by a platform team, and where do the subnet IDs or SSM names come from?
2. Must outbound calls come from fixed IPs?
3. Which Region? Is a permission boundary ARN required? Is a KMS key required for the secret and the logs?
4. May migrations run as a separate task, and is the schema backward-compatible?

Fail-closed defaults: no NAT or IGW in a spoke; no secret value in Terraform; the RDS-managed secret for the DB password; no guessing of key names; no default-VPC use.

---

## Sources

Primary, opened:

- Prescriptive Guidance, Terraform AWS provider best practices, code base structure: https://docs.aws.amazon.com/prescriptive-guidance/latest/terraform-aws-provider-best-practices/structure.html
- HashiCorp, Terraform workspaces: https://developer.hashicorp.com/terraform/language/state/workspaces
- HashiCorp, remote state data source: https://developer.hashicorp.com/terraform/language/state/remote-state-data
- HashiCorp, ephemeral values and write-only arguments: https://developer.hashicorp.com/terraform/language/manage-sensitive-data/ephemeral
- HashiCorp, module composition: https://developer.hashicorp.com/terraform/language/modules/develop/composition
- HashiCorp, Terraform recommended practices (overview only): https://developer.hashicorp.com/terraform/cloud-docs/recommended-practices
- terraform-provider-aws, `aws_db_instance` (raw doc): https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/main/website/docs/r/db_instance.html.markdown
- terraform-provider-aws, `aws_ecs_express_gateway_service` (raw doc): https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/main/website/docs/r/ecs_express_gateway_service.html.markdown
- AWS RDS, password management with Secrets Manager: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html
- AWS RDS, deleting a DB instance: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_DeleteInstance.html
- AWS RDS, IAM database authentication: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.IAMDBAuth.html
- AWS Aurora, Serverless v2: https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.html
- AWS ECS, Express Mode overview: https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-overview.html
- AWS ECS API, CreateExpressGatewayService: https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_CreateExpressGatewayService.html
- AWS ECS, Express Mode service defaults (networking, ALB scheme): https://docs.aws.amazon.com/AmazonECS/latest/developerguide/express-service-work.html
- AWS ECS, task networking (EC2 page, partial): https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task-networking.html
- AWS ECR, interface VPC endpoints: https://docs.aws.amazon.com/AmazonECR/latest/userguide/vpc-endpoints.html
- AWS VPC, sharing subnets: https://docs.aws.amazon.com/vpc/latest/userguide/vpc-sharing.html
- AWS VPC, shared subnet responsibilities: https://docs.aws.amazon.com/vpc/latest/userguide/vpc-share-limitations.html
- AWS RAM, sharing your resources: https://docs.aws.amazon.com/ram/latest/userguide/getting-started-sharing.html
- AWS Copilot CLI, env init: https://aws.github.io/copilot-cli/docs/commands/env-init/
- AWS Copilot CLI, init: https://aws.github.io/copilot-cli/docs/commands/init/
- Backstage, writing software templates: https://backstage.io/docs/features/software-templates/writing-templates/
- Copier, configuring questions: https://copier.readthedocs.io/en/stable/configuring/

Opened but not usable (page body did not load): AWS LZA parameter store page (https://docs.aws.amazon.com/solutions/latest/landing-zone-accelerator-on-aws/accessing-solution--outputs-through-parameter-store.html); AWS DevOps blog on Terraform state boundaries (https://aws.amazon.com/blogs/devops/tracing-failures-across-terraform-state-boundaries-with-aws-devops-agent/); Prescriptive Guidance patterns index (https://docs.aws.amazon.com/prescriptive-guidance/latest/patterns/).

Seen in search results only (not opened): LZA SSM path details (https://github.com/awslabs/landing-zone-accelerator-on-aws/issues/177); LZA Terraform blog (https://aws.amazon.com/blogs/mt/using-terraform-with-landing-zone-accelerator-on-aws/).

Second pass, opened (section 9):

- AWS ECS, Fargate task networking: https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-networking.html
- AWS ECS, interface VPC endpoints: https://docs.aws.amazon.com/AmazonECS/latest/developerguide/vpc-endpoints.html
- AWS ECS, passing Secrets Manager secrets as environment variables: https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html
- AWS IAM, permissions boundaries for IAM entities: https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_boundaries.html
- AWS Control Tower, Region deny control: https://docs.aws.amazon.com/controltower/latest/userguide/region-deny.html
- AWS Control Tower, VPCs overview: https://docs.aws.amazon.com/controltower/latest/userguide/vpc-concepts.html
- AWS Control Tower, Account Factory for Terraform overview: https://docs.aws.amazon.com/controltower/latest/userguide/aft-overview.html
- AWS whitepaper, Building a Scalable and Secure Multi-VPC AWS Network Infrastructure (NAT gateway with Network Firewall, centralized egress): https://docs.aws.amazon.com/whitepapers/latest/building-scalable-secure-multi-vpc-network-infrastructure/using-nat-gateway-with-firewall.html
- AWS RDS, password management with Secrets Manager: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html
- AWS RDS, encrypting Amazon RDS resources: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Overview.Encryption.html
- AWS RDS, DB parameter formula variables: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ParamValuesRef.html
- AWS RDS Proxy: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html
- AWS CloudWatch Logs, encrypt log data with KMS: https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/encrypt-log-data-kms.html
- AWS Secrets Manager, secret encryption and decryption: https://docs.aws.amazon.com/secretsmanager/latest/userguide/security-encryption.html
- terraform-provider-aws, CHANGELOG at tag v5.88.0: https://github.com/hashicorp/terraform-provider-aws/blob/v5.88.0/CHANGELOG.md
- LZA GitHub issue #151 (user report and maintainer comment; not source code): https://github.com/awslabs/landing-zone-accelerator-on-aws/issues/151
- Redgate Flyway, FAQ (locking): https://documentation.red-gate.com/fd/frequently-asked-questions-277579363.html

Second pass, search snippet only (not opened):

- LZA, accessing solution outputs through Parameter Store: https://docs.aws.amazon.com/solutions/latest/landing-zone-accelerator-on-aws/accessing-solution--outputs-through-parameter-store.html (snippet only)
- AWS RDS, quotas and constraints (max_connections formula): https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_Limits.html (snippet only)
- AWS Control Tower, configure without a VPC: https://docs.aws.amazon.com/controltower/latest/userguide/configure-without-vpc.html (snippet only)
- AWS Database Blog, cross-account CD pipeline for database migrations (CodeBuild and Flyway): https://aws.amazon.com/blogs/database/building-a-cross-account-continuous-delivery-pipeline-for-database-migrations/ (snippet only)
- Flyway 7.1.0 release note (lockRetryCount): https://flywaydb.org/blog/flyway-7-1-0 (snippet only)
- aws/lza-universal-configuration, networking docs: https://github.com/aws/lza-universal-configuration/blob/main/docs/05-Networking/index.adoc (snippet only)

Second pass, attempted and not usable: LZA implementation guide PDF (binary, did not render); LZA source file guessed path under `awslabs/landing-zone-accelerator-on-aws` (404); Prescriptive Guidance centralized egress page (404); Flyway concepts page (404); Organizations SCP examples (opened, no region or internet-gateway example).

Local repository files read: `skills/creating-aws-projects/SKILL.md`, `references/patterns.md`, `references/runtime-selection.md`, `templates/ecs-web/copier.yml`, `templates/ecs-web/template/infra/main.tf`, `templates/network/template/infra/main.tf`, `templates/network/template/infra/outputs.tf`, `docs/decisions/*.md` (headers and key sections), `skills/aws-iac-team-harness/SKILL.md`.
