#!/usr/bin/env python3
"""Re-generate the built-in ACP Official agent Registration form snapshot（Question on the reading page (for this device) agent The list starts from here）。

    python3 ops/development/update_acp_registry.py                    # Download the latest version from the official address
    python3 ops/development/update_acp_registry.py --from registry.json  # Using the files that have already been downloaded
    python3 ops/development/update_acp_registry.py --check            # Only compare，Do not write；Variations of exit codes 1

The application does not require internet connectivity during runtime to access the registration form，I only trust this snapshot from the warehouse（`retainpdf-providers` of `acp/registry-snapshot.json`，
During compilation include_str!）. The snapshot format is fixed：agent Press id Sorting, Key Sorting, Two-space Indentation，Running the same dataset will not result in diff。

npx / uvx Installed agent The registration form doesn't include the command name after the installation：uvx That's the package name，npx needs to be investigated npm of `bin` Written
`acp/agents.json` of `bins`（Manually verified list）。 This will list the names that are still missing from the list，When connected, also check for [information/updates] npm On `bin`
（`--no-npm` Not to investigate），Fill in the missing parts `bins` Or `hidden` Okay，The script should not be modified `agents.json`。

方案：docs/ops/planning/reader-ask/20261126-ACPOfficial Registration Form.md。
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ACP_DIR = REPO_ROOT / "backend" / "packages" / "retainpdf-providers" / "src" / "acp"
SNAPSHOT = ACP_DIR / "registry-snapshot.json"
OVERRIDES = ACP_DIR / "agents.json"
SOURCE_URL = "https://cdn.agentclientprotocol.com/registry/v1/latest/registry.json"
USER_AGENT = "retainpdf-acp-registry-sync"
DISTRIBUTIONS = ("binary", "npx", "uvx")


def normalize(raw: dict) -> dict:
    """Verify the shape，Press id Sorting；Unrecognized fields are left as they are（Backend read-only access）。"""
    agents = raw.get("agents")
    if not isinstance(agents, list) or not agents:
        raise ValueError("registry has no agents")
    seen: set[str] = set()
    for agent in agents:
        agent_id = agent.get("id") if isinstance(agent, dict) else None
        if not isinstance(agent_id, str) or not agent_id:
            raise ValueError(f"agent without id: {agent!r:.200}")
        if agent_id in seen:
            raise ValueError(f"duplicate agent id {agent_id}")
        seen.add(agent_id)
        distribution = agent.get("distribution")
        if not isinstance(distribution, dict) or not any(key in distribution for key in DISTRIBUTIONS):
            raise ValueError(f"agent {agent_id} has no binary / npx / uvx distribution")
    return {**raw, "agents": sorted(agents, key=lambda agent: agent["id"])}


def render(snapshot: dict) -> str:
    return json.dumps(snapshot, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def missing_bins(snapshot: dict, overrides: dict) -> list[tuple[str, str]]:
    """Only npx Installation,`bins` And `hidden` There is nothing inside agent：(id, npm Package name). There are binary The command name inside the compressed package，No need to fill it in."""
    bins = overrides.get("bins", {})
    hidden = overrides.get("hidden", {})
    missing = []
    for agent in snapshot["agents"]:
        distribution = agent["distribution"]
        npx = distribution.get("npx")
        if not npx or "binary" in distribution or agent["id"] in bins or agent["id"] in hidden:
            continue
        missing.append((agent["id"], package_name(npx["package"])))
    return missing


def package_name(spec: str) -> str:
    """`@scope/name@1.2.3` → `@scope/name`。"""
    at = spec.rfind("@")
    return spec[:at] if at > 0 else spec


def npm_bins(package: str) -> list[str]:
    url = "https://registry.npmjs.org/" + urllib.parse.quote(package, safe="@") + "/latest"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        meta = json.loads(response.read().decode("utf-8"))
    bins = meta.get("bin") or {}
    if isinstance(bins, str):
        return [meta["name"].split("/")[-1]]
    return sorted(bins)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--from", dest="source", type=Path, default=None, help="a downloaded registry.json")
    parser.add_argument("--check", action="store_true", help="compare only; exit 1 if the snapshot would change")
    parser.add_argument("--no-npm", action="store_true", help="do not look up npm bin names for missing entries")
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT, help=argparse.SUPPRESS)
    parser.add_argument("--overrides", type=Path, default=OVERRIDES, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.source:
        raw = json.loads(args.source.read_text(encoding="utf-8"))
    else:
        request = urllib.request.Request(SOURCE_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = json.loads(response.read().decode("utf-8"))
    snapshot = normalize(raw)
    text = render(snapshot)
    current = args.snapshot.read_text(encoding="utf-8") if args.snapshot.exists() else ""
    if args.check:
        if text != current:
            print(f"{args.snapshot.name}: out of date ({len(snapshot['agents'])} agents upstream)")
            return 1
        print(f"{args.snapshot.name}: up to date")
    elif text != current:
        args.snapshot.write_text(text, encoding="utf-8")
        print(f"{args.snapshot.name}: wrote {len(snapshot['agents'])} agents")
    else:
        print(f"{args.snapshot.name}: unchanged ({len(snapshot['agents'])} agents)")

    overrides = json.loads(args.overrides.read_text(encoding="utf-8"))
    for agent_id, package in missing_bins(snapshot, overrides):
        hint = ""
        if not args.no_npm:
            try:
                hint = f" npm bin: {', '.join(npm_bins(package)) or '(none)'}"
            except Exception as error:  # If a snapshot cannot be found, it will not affect the process
                hint = f" npm lookup failed: {error}"
        print(f"warning: {agent_id} ({package}) is npx-only and has no entry in agents.json bins/hidden;{hint}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
