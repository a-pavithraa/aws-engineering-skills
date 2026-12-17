#!/usr/bin/env python3
"""Record legacy findings so existing code can adopt the harness while new code meets every rule.

Usage (people, not agents, run this):
    python baseline.py record <project> --owner TEAM --reason "why, with a ticket" --expires YYYY-MM-DD
    python baseline.py prune <project>

A baseline entry tolerates one finding: the same check ID on the same resource (or file,
for TFLint) in the same root and environment (`infra [dev]`), so a dev entry never hides the
same finding in prod. Entries that name a root without its environment, as releases before
2026-12-12 wrote them, no longer match a per-environment finding: record them again. It never
disables a rule. A new instance of a recorded rule,
or a finding that replaces a fixed one, still fails. Entries expire; an expired entry stops
tolerating its finding. `prune` drops entries whose finding is gone.

The file is harness/baseline.json. Review changes to it like code.
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

BASELINE = Path("harness") / "baseline.json"
REQUIRED = ("id", "root", "resource", "owner", "reason", "expires")


class BaselineError(ValueError):
    pass


def base_root(root: str) -> str:
    return root.split(" [", 1)[0]


def identity(check_id, root, resource):
    return f"{check_id} {root} {resource}"


def finding_identity(finding, root):
    return identity(finding["id"], root, finding.get("resource") or finding.get("file", ""))


def entry_identity(entry):
    return identity(entry["id"], entry["root"], entry["resource"])


def validate(entries):
    for entry in entries:
        if not isinstance(entry, dict):
            raise BaselineError(f"baseline entry is not an object: {entry!r}")
        # str(None) is "None", so check the type before emptiness: a null owner must not pass for a name.
        missing = [key for key in REQUIRED if not isinstance(entry.get(key), str) or not entry[key].strip()]
        if missing:
            raise BaselineError(f"baseline entry {entry.get('id')} {entry.get('resource')} lacks {', '.join(missing)}")
        try:
            date.fromisoformat(entry["expires"])
        except ValueError as error:
            raise BaselineError(f"baseline entry {entry_identity(entry)}: expires is not YYYY-MM-DD") from error
    return entries


def load(project: Path):
    path = project / BASELINE
    if not path.is_file():
        return []
    return validate(json.loads(path.read_text(encoding="utf-8")).get("findings", []))


SCANNERS = ("checkov", "tflint")  # the checks whose findings a baseline entry can tolerate


def apply(results, entries, today: date, scanners=SCANNERS, per_rule=False):
    """Return results with tolerated findings removed, and the identities of entries nothing matched.

    Only a completed result from one of `scanners` counts as having scanned a root: a passing fmt or app-tests
    result on the same label says nothing about the linter's findings there. With `per_rule`, result ids are the
    rules themselves (the account review), and a result covers only the entries of its own rule."""
    by_identity = {entry_identity(e): e for e in entries}
    matched, scanned, unverified_roots = set(), set(), set()
    applied = []
    for result in results:
        if result.status == "UNVERIFIED":
            unverified_roots.add(base_root(result.root))
        elif result.id in scanners:
            # the exact label: "infra [dev]" says nothing about "infra [prod]"
            scanned.add((result.id if per_rule else None, result.root))
        if not result.findings:
            applied.append(result)
            continue
        kept, tolerated = [], 0
        for finding in result.findings:
            key = finding_identity(finding, result.root)
            entry = by_identity.get(key)
            if entry is None:
                kept.append(finding)
                continue
            matched.add(key)
            if date.fromisoformat(entry["expires"]) < today:
                kept.append({**finding, "fix": f"baseline entry expired on {entry['expires']} "
                                                f"(owner {entry['owner']}); fix it: {finding.get('fix', '')}"})
            else:
                tolerated += 1
        if kept:
            detail = f"{len(kept)} finding(s)" + (f", {tolerated} baselined" if tolerated else "")
            applied.append(type(result)(result.id, result.root, "FAIL", detail, result.fix, kept))
        else:
            applied.append(type(result)(result.id, result.root, "PASS", f"{tolerated} baselined", "", []))
    # Retire only what a completed scan of the entry's own root and environment no longer reports. A root or
    # environment that was skipped (--changed, --var-file) or unverified says nothing about its entries.
    retired = sorted(key for key, e in by_identity.items()
                     if key not in matched and (e["id"] if per_rule else None, e["root"]) in scanned
                     and base_root(e["root"]) not in unverified_roots)
    return applied, retired


def write(project: Path, entries):
    path = project / BASELINE
    path.parent.mkdir(parents=True, exist_ok=True)
    entries = sorted(entries, key=entry_identity)
    path.write_text(json.dumps({"findings": entries}, indent=2) + "\n", encoding="utf-8", newline="\n")


def current_findings(project: Path):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import check

    tools = {tool: check.resolve_tool(tool, None) for tool in ("terraform", "tflint", "checkov")}
    results = check.Checker(project, check.default_harness_dir(project), tools).run_all()
    # A finding is only "gone" when the tool that reports it completed for its root. An unverified
    # root, or no roots at all (an empty or partial checkout), means nothing can be retired.
    incomplete = [f"{r.id} {r.root}: {r.detail}" for r in results
                  if r.status == "UNVERIFIED" and r.id in ("checkov", "tflint", "roots")]
    return results, incomplete


def record(project: Path, owner, reason, expires):
    results, incomplete = current_findings(project)
    if incomplete:
        print("cannot record a baseline from an incomplete scan:\n  " + "\n  ".join(incomplete), file=sys.stderr)
        return 2
    entries = {entry_identity(e): e for e in load(project)}
    added = 0
    for result in results:
        if result.id not in ("checkov", "tflint"):
            continue
        for finding in result.findings:
            entry = {"id": finding["id"], "root": result.root,
                     "resource": finding.get("resource") or finding.get("file", ""),
                     "owner": owner, "reason": reason, "expires": expires}
            if entry_identity(entry) not in entries:
                entries[entry_identity(entry)] = entry
                added += 1
    write(project, validate(list(entries.values())))
    print(f"recorded {added} new finding(s); {len(entries)} in {BASELINE.as_posix()}")
    return 0


def orphaned(results, entries):
    """Entries whose root no scanner saw at all: the root or environment file was removed or renamed."""
    seen = {r.root for r in results if r.id in SCANNERS}
    return sorted((e for e in entries if e["root"] not in seen), key=entry_identity)


def prune(project: Path):
    results, incomplete = current_findings(project)
    if incomplete:
        print("cannot prune from an incomplete scan:\n  " + "\n  ".join(incomplete), file=sys.stderr)
        return 2
    entries = load(project)
    _, retired = apply(results, entries, date.today())
    write(project, [e for e in entries if entry_identity(e) not in set(retired)])
    print(f"removed {len(retired)} entr{'y' if len(retired) == 1 else 'ies'} whose finding is gone")
    # A full scan found no such root, so these can never be matched or retired. Only a person knows whether the
    # root was deleted (remove the entries) or is missing from this checkout (keep them).
    orphans = orphaned(results, entries)
    if orphans:
        print(f"kept {len(orphans)} entr{'y' if len(orphans) == 1 else 'ies'} naming roots this scan did not find; "
              f"if the root is gone, delete them from {BASELINE.as_posix()}:\n  "
              + "\n  ".join(f"{entry_identity(e)} (owner {e['owner']}, expires {e['expires']})" for e in orphans))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    rec = sub.add_parser("record")
    rec.add_argument("project", type=Path)
    rec.add_argument("--owner", required=True)
    rec.add_argument("--reason", required=True)
    rec.add_argument("--expires", required=True, type=lambda v: date.fromisoformat(v).isoformat())
    pr = sub.add_parser("prune")
    pr.add_argument("project", type=Path)
    args = parser.parse_args(argv)
    project = args.project.resolve()
    if args.command == "record":
        return record(project, args.owner, args.reason, args.expires)
    return prune(project)


if __name__ == "__main__":
    sys.exit(main())
