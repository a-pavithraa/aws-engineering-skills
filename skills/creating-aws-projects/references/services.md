# Questions for `ecs-web` and `alb-ec2`

Long-running services: tasks or instances that stay up behind a load balancer. Each section is one or more of the open questions in step 4; read the repo before asking any of them.

## Secrets and who may call it (`ecs-web`)

- Which secrets the app reads: names only, never values. They go in `secret_names`. A secret another project owns, such as the master user secret RDS manages for a database, goes in `secret_refs` (its full ARN and JSON key), set in `infra/envs/<environment>.tfvars` after rendering: it is not an answer, and `render.py` refuses it as one.
- Why anyone who reaches the load balancer may call it: the load balancer authenticates no one. If the app checks a token itself, say so in `public_reason`, and name the paths that skip the check (login, sign-up, refresh).
- Whether a WAF, load balancer access logs, own listener rules or another deployment strategy are required. If so, the template does not fit (`patterns.md` says why).

## Scheduled jobs and task count

Keep two tasks or instances (the default). Find every scheduled or singleton job: timers, pollers, outbox re-publishers. In an existing app, search the code for all of them (`@Scheduled`, cron expressions, timer or polling loops) and check each one for a shared lock (ShedLock on the app's database, or a `for update skip locked` claim); one safe job says nothing about the others. In a new app, ask. Two copies run an unlocked job twice: name each such job to the user; the template cannot fix it.

One copy (`min_tasks` or `min_instances` = 1) needs `single_task_reason` or `single_instance_reason`: ask why, and say that every rollout still runs the old and the new copy together, so in-memory timers, limits and caches exist twice for those minutes.

## Network

Ask where the network comes from; the templates do not use the default VPC.

- **None yet** (a sandbox or a new account): offer to render the `network` template first, as its own project.
- **The platform team provides it** (subnets shared into the account, a Control Tower or Landing Zone Accelerator account): take their subnet IDs and do not render `network`. Such an account usually cannot create NAT, internet gateways or routes, and traffic from its private subnets leaves through the platform's central egress, whose IPs are the ones a partner allow-lists. Ask which subnets are public (a route to an internet gateway) and which are private.

`ecs-web` decides from the subnets: public subnets give an internet-facing load balancer and tasks with public IPs; private subnets give an internal load balancer that only the network can reach. A public API needs public subnets; if the platform offers only private ones, `ecs-web` cannot serve a public API there. Private subnets without NAT also need VPC endpoints for ECR (`ecr.api`, `ecr.dkr`), S3 (gateway), CloudWatch Logs and Secrets Manager: ask whether they exist.

## Outbound IPs

Ask, as its own question: does any partner allow-list the app's outbound IPs (webhook receivers, payment providers, partner APIs)? `ecs-web` tasks in public subnets call out from changing public IPs. If one does, `ecs-web` does not fit a public API: fixed IPs need tasks in private subnets behind NAT, and Express Mode gives private subnets an internal load balancer.

## Platform rules

In any account the user does not fully own, ask whether IAM roles must carry a permission boundary or resources must use customer managed KMS keys (an SCP or the platform team's rules say so). The templates set neither: if either is required, say the template does not fit before rendering; the apply would fail with AccessDenied.
