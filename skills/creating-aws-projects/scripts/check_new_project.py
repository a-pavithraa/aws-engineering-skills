#!/usr/bin/env python3
"""Check a project rendered from a template in this skill.

Runs the shared harness checks (aws-iac-team-harness/scripts/check.py) and adds four
that only make sense right after rendering:

- template-syntax: no Copier/Jinja syntax ({{, {%, [[) left in project files; ${{ is allowed.
  In a render.py --infra-only project only the rendered files are scanned: the app's are its own
- runtime-profile: the runtime/architecture recorded in .copier-answers.yml still
  passes the profile gate (scripts/profiles.py)
- placeholders: no Terraform or tfvars file (backend.tf, a hand-written root) still holds
  SET-BEFORE-DEPLOY, the marker SKILL.md has the agent write for a value only the user can give
- harness-installed: the project holds the current harness files and AGENTS.md section,
  so the next agent that changes it runs the same checks

Usage:
    python check_new_project.py <project> [--json] [--today YYYY-MM-DD]

Exit codes as check.py: 0 all PASS, 1 any FAIL, 2 otherwise UNVERIFIED.
"""

import argparse
import importlib.util
import json
import re
import sys
from datetime import date
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL.parent / "aws-iac-team-harness" / "scripts"))
sys.path.insert(0, str(SKILL / "scripts"))

import apply_harness  # noqa: E402
import check  # noqa: E402
import profiles  # noqa: E402

# By path, not `import render`: aws-account-review has a render.py too, and one process can import both.
_render_spec = importlib.util.spec_from_file_location("creating_aws_projects_render", SKILL / "scripts" / "render.py")
render = importlib.util.module_from_spec(_render_spec)
_render_spec.loader.exec_module(render)

# ${{ is a GitHub Actions expression in the harness workflows, not a Copier placeholder.
TEMPLATE_SYNTAX = re.compile(r"(?<!\$)\{\{|\{%|\[\[")
SKIP_DIRS = {".terraform", ".git", "build", "__pycache__"}
PLACEHOLDER = "SET-BEFORE-DEPLOY"


def read_answers(project: Path) -> dict:
    path = project / ".copier-answers.yml"
    if not path.is_file():
        return {}
    answers = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([A-Za-z_]\w*): ?(.*)$", line)
        if match:
            answers[match.group(1)] = match.group(2).strip().strip("'\"")
    return answers


def template_syntax(project: Path):
    leftovers = []
    if read_answers(project).get("infra_only") == "true":
        scanned = [project / p for p in render.INFRA_ONLY_FILES.values()]
        paths = dict.fromkeys(f for p in scanned for f in (p.rglob("*") if p.is_dir() else [p]))
    else:
        paths = project.rglob("*")
    for path in paths:
        parts = path.relative_to(project).parts
        if not path.is_file() or any(p in SKIP_DIRS for p in parts):
            continue
        if TEMPLATE_SYNTAX.search(path.read_text(encoding="utf-8", errors="ignore")):
            leftovers.append(path.relative_to(project).as_posix())
    if leftovers:
        return check.CheckResult("template-syntax", ".", "FAIL", ", ".join(leftovers),
                                 "render again with every answer supplied; do not hand-edit placeholders")
    return check.CheckResult("template-syntax", ".", "PASS")


def placeholders(project: Path):
    found = [f"{path.relative_to(project).as_posix()}:{n}"
             for path in sorted(p for suffix in ("*.tf", "*.tfvars") for p in project.rglob(suffix))
             if not any(p in SKIP_DIRS for p in path.relative_to(project).parts)
             for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if PLACEHOLDER in line]
    if found:
        return check.CheckResult("placeholders", ".", "FAIL", ", ".join(found),
                                 f"ask the user for each value and replace {PLACEHOLDER}; do not invent one")
    return check.CheckResult("placeholders", ".", "PASS")


def harness_installed(project: Path):
    report = apply_harness.Installer(project, dry_run=True, workflows=False).run()
    missing = [r["path"] for r in report if r["action"] in ("added", "updated")]
    conflicts = [r["path"] for r in report if r["action"] == "conflict"]
    if not missing and not conflicts:
        return check.CheckResult("harness-installed", ".", "PASS")
    detail = "; ".join(part for part in (
        f"missing or out of date: {', '.join(missing)}" if missing else "",
        f"edited by hand: {', '.join(conflicts)}" if conflicts else "") if part)
    fix = (f"run python {SKILL.parent / 'aws-iac-team-harness' / 'scripts' / 'apply_harness.py'} {project}"
           + ("; merge the edited files by hand first" if conflicts else ""))
    return check.CheckResult("harness-installed", ".", "FAIL", detail, fix)


def runtime_profile(project: Path, today: date):
    answers = read_answers(project)
    pattern = Path(answers.get("_src_path", "")).name
    if not answers or pattern not in profiles.TEMPLATE_PACKAGING:
        return check.CheckResult("runtime-profile", ".", "UNVERIFIED",
                                 "no .copier-answers.yml from a known template; cannot tell which profile applies")
    result = profiles.resolve(SKILL / "profiles", pattern, answers.get("runtime"), answers.get("architecture"),
                              profiles.TEMPLATE_PACKAGING[pattern], today, region=answers.get("aws_region"))
    return check.CheckResult("runtime-profile", ".", result.status,
                             result.profile_id or "; ".join(result.reasons),
                             "" if result.status == "PASS" else "; ".join(result.reasons))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("project", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today())
    args = parser.parse_args(argv)

    project = args.project.resolve()
    tools = {tool: check.resolve_tool(tool, None) for tool in ("terraform", "tflint", "checkov")}
    results = [template_syntax(project), placeholders(project), runtime_profile(project, args.today),
               harness_installed(project)]
    results += check.Checker(project, check.default_harness_dir(project), tools).run_all()
    report = check.report_dict(results)

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        check.print_human(report)
    return check.aggregate(results)[1]


if __name__ == "__main__":
    sys.exit(main())
