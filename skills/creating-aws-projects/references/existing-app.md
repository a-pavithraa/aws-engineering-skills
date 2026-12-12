# Adding `ecs-web` to an existing app (`--infra-only`)

The app keeps its own image; the render writes only `infra/`, `docs/runbook.md`, `.verify/` and `.copier-answers.yml`.

## Runtime profile

Pass `app` as the runtime: `profiles.py resolve ecs-web app arm64 container --region <aws_region>`. The image is the app's own, so the gate checks the infrastructure's evidence (pattern, architecture, region), not a language runtime. Leave the runtime out of the answers file; `render.py` sets `app`. Whether the app starts within the health checks and fits its memory is the app's, and only the first deploy and the verifier show it.

## Questions to read or ask

Read each from the code first; ask only what the code does not settle.

- **Port** the app listens on (`container_port`).
- **Health path** (`health_check_path`): one that answers 200 with a JSON object when the app can take requests, and checks neither the database nor other services. If it does, an outage there fails every task's health check and the service replaces them all. For Spring Boot use `/actuator/health/readiness`, with `management.endpoint.health.probes.enabled=true` outside Kubernetes; plain `/actuator/health` includes the database.
- **Every setting whose default works only on a laptop**: database URL and user, hosts of other services, anything defaulting to `localhost`. Each must be set on AWS, or the app starts against its local default. Secrets go in `secret_names`, a secret another project owns (the RDS-managed database secret) in `secret_refs`; plain settings go in `app_environment` in `infra/envs/<environment>.tfvars` after rendering. List every one for the user, secret or not.
- **Task size** (`cpu`, `memory`): the 256/512 defaults suit the template's small Python app, not a JVM. For a JVM start at 1024/2048 and say it is a guess the first deploy checks. A Buildpacks image sizes the heap from the task's memory; another JVM image needs `-XX:MaxRAMPercentage`.
- **Image architecture**: how the image is built for `linux/arm64`; an x86 image fails only when a task starts. A Dockerfile: `docker buildx build --platform linux/arm64`. Spring Boot Buildpacks (`spring-boot:build-image`, `bootBuildImage`): set `imagePlatform` to `linux/arm64`. This is a change to the app, outside what `render.py` writes: tell the user what to change and leave the build to them. Either way, `docker image inspect --format '{{.Architecture}}' <image>` must print `arm64`.
- **Traces**: where the app sends them. An exporter to AWS needs task-role permissions the template does not grant.

## What the verifier needs from the app

Tell the user that the deployment verifier needs the app to echo the `x-correlation-id` header and log it as `correlation_id` in a JSON line; without that, its probe and logs checks fail.
