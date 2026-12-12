#!/usr/bin/env python3
"""Render a template into a new directory, after the runtime profile gate passes.

Usage:
    python render.py <pattern> <destination> --answers answers.json [--today YYYY-MM-DD]
    python render.py ecs-web <existing-repo> --infra-only --answers answers.json

Copier does the rendering and the answer validation. This script adds what Copier
does not: it refuses a destination that already exists, refuses an untested or
failing runtime profile, and leaves nothing behind when rendering fails.

--infra-only adds infrastructure to an app that already exists: it writes only infra/,
infra/README.md, docs/runbook.md, .verify/ and .copier-answers.yml, and refuses when any
of them is already there. Only ecs-web supports it: the image is the app's own.

Prints JSON on success. Exit codes: 0 rendered; 1 profile FAIL or render error;
2 profile UNVERIFIED; 3 destination exists.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

import profiles

SKILL = Path(__file__).resolve().parents[1]
INFRA_ONLY_PATTERNS = {"ecs-web"}
# Rendered path -> path in the existing repository.
INFRA_ONLY_FILES = {"infra": "infra", "README.md": "infra/README.md", "docs/runbook.md": "docs/runbook.md",
                    ".verify": ".verify", ".copier-answers.yml": ".copier-answers.yml"}


def template_revision():
    # shortcut: install.py --codex writes the copied revision; an edit made after the copy does not show.
    copied = SKILL / ".revision"
    if copied.is_file():
        return copied.read_text(encoding="utf-8").strip() + "+copied"
    try:
        head = subprocess.run(["git", "-C", str(SKILL), "rev-parse", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(SKILL), "status", "--porcelain", "--", "."],
                               capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{head}{'+uncommitted' if dirty else ''}"


def template_defaults(template: Path) -> dict:
    import yaml

    config = yaml.safe_load((template / "copier.yml").read_text(encoding="utf-8"))
    return {key: value.get("default") for key, value in config.items()
            if not key.startswith("_") and isinstance(value, dict)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pattern", choices=sorted(profiles.TEMPLATE_PACKAGING))
    parser.add_argument("destination", type=Path)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--today", type=date.fromisoformat, default=date.today())
    parser.add_argument("--infra-only", action="store_true",
                        help="add infra/ to an existing repository instead of creating a project")
    args = parser.parse_args(argv)

    destination = args.destination.resolve()
    if args.infra_only:
        if args.pattern not in INFRA_ONLY_PATTERNS:
            print(f"--infra-only supports {', '.join(sorted(INFRA_ONLY_PATTERNS))}, not {args.pattern}",
                  file=sys.stderr)
            return 1
        if not destination.is_dir():
            print(f"{destination} is not a directory; --infra-only adds to an existing repository",
                  file=sys.stderr)
            return 3
        taken = [path for path in INFRA_ONLY_FILES.values() if (destination / path).exists()]
        if taken:
            print(f"{destination} already has {', '.join(taken)}; --infra-only never overwrites", file=sys.stderr)
            return 3
    elif destination.exists():
        print(f"{destination} exists; render into a new directory", file=sys.stderr)
        return 3

    template = SKILL / "templates" / args.pattern
    answers = json.loads(args.answers.read_text(encoding="utf-8"))
    if args.infra_only:
        if answers.get("runtime", profiles.APP_RUNTIME) != profiles.APP_RUNTIME:
            print(f"--infra-only deploys the app's own image; leave runtime out of the answers, "
                  f"not {answers['runtime']}", file=sys.stderr)
            return 1
        answers["infra_only"], answers["runtime"] = True, profiles.APP_RUNTIME
    elif answers.get("infra_only"):
        print("infra_only is set by --infra-only, not in the answers", file=sys.stderr)
        return 1
    # Copier drops an answer it has no question for, so a misplaced setting would vanish without a word.
    unknown = sorted(set(answers) - set(template_defaults(template)))
    if unknown:
        print(f"{args.pattern} asks no question for {', '.join(unknown)}. Set a Terraform variable the template "
              f"does not ask for (such as secret_refs or app_environment) in infra/envs/<environment>.tfvars "
              f"after rendering", file=sys.stderr)
        return 1
    chosen = {**template_defaults(template), **answers}

    gate = profiles.resolve(SKILL / "profiles", args.pattern, chosen["runtime"], chosen["architecture"],
                            profiles.TEMPLATE_PACKAGING[args.pattern], args.today, region=chosen["aws_region"])
    if gate.status != "PASS":
        print(f"runtime profile {gate.status}: " + "; ".join(gate.reasons), file=sys.stderr)
        return profiles.EXIT_CODES[gate.status]

    import copier

    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{destination.name}-", dir=destination.parent))
    written = []
    try:
        copier.run_copy(str(template), str(staging / "project"), data=answers,
                        defaults=True, quiet=True, unsafe=False)
        if args.infra_only:
            for source, target in INFRA_ONLY_FILES.items():
                rendered, placed = staging / "project" / source, destination / target
                if not placed.parent.exists():
                    written.append(placed.parent)
                    placed.parent.mkdir(parents=True)
                written.append(placed)
                (shutil.copytree if rendered.is_dir() else shutil.copy2)(rendered, placed)
        else:
            (staging / "project").rename(destination)
    except Exception as error:
        for placed in reversed(written):
            if placed.is_dir():
                shutil.rmtree(placed, ignore_errors=True)
            else:
                placed.unlink(missing_ok=True)
        print(f"render failed: {error}", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    print(json.dumps({
        "destination": str(destination),
        "pattern": args.pattern,
        "infra_only": args.infra_only,
        "profile_id": gate.profile_id,
        "template_revision": template_revision(),
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
