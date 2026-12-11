#!/usr/bin/env python3
"""Read-only inventory of a repo's devenv setup.

Usage:
  python3 inspect-devenv.py [--root DIR] [--json]

Prints a Markdown summary (or JSON with --json): devenv files, stdlib pin,
enabled languages/presets/tools/linters/services, scripts, tasks, processes,
env variable NAMES (never values), policy waivers, and CI workflows.

Stdlib only. Never writes to the repo.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

DEVENV_FILES = [
    "devenv.nix",
    "devenv.yaml",
    "devenv.local.nix",
    "devenv.local.yaml",
    ".envrc",
]

# option path -> regex. Values are captured loosely; this is an inventory,
# not a Nix parser.
PATTERNS = {
    "languages": re.compile(r"languages\.([A-Za-z0-9_-]+)\.enable\s*=\s*true"),
    "presets": re.compile(r"presets\.([A-Za-z0-9_.-]+)\.enable\s*=\s*true"),
    "tools": re.compile(r"tools\.([A-Za-z0-9_.-]+)\.enable\s*=\s*true"),
    "linters": re.compile(r"linters\.([A-Za-z0-9_-]+)\.enable\s*=\s*true"),
    "services": re.compile(r"services\.([A-Za-z0-9_-]+)\.enable\s*=\s*true"),
    "processes": re.compile(r"processes\.([A-Za-z0-9_.-]+)\s*="),
    "scripts": re.compile(r"scripts\.([A-Za-z0-9_.:-]+)\s*="),
    "tasks": re.compile(r"tasks\.\"?([A-Za-z0-9_.:-]+)\"?\s*="),
    "env": re.compile(r"env\.([A-Za-z_][A-Za-z0-9_]*)\s*="),
    "waivers": re.compile(r"stdlib\.policy\.([A-Za-z0-9_.-]+)\.waiver"),
    "providedBy": re.compile(r"stdlib\.policy\.([A-Za-z0-9_.-]+)\.providedBy"),
    "policyModes": re.compile(r"stdlib\.categories\.policies\.([A-Za-z0-9_.\"-]+)\.mode\s*=\s*\"([a-z]+)\""),
    "packages": re.compile(r"^\s*packages\s*=", re.MULTILINE),
    "enterShell": re.compile(r"^\s*enterShell\s*=", re.MULTILINE),
}

YAML_PATTERNS = {
    "stdlibInput": re.compile(r"devenv-stdlib\s*:\s*$", re.MULTILINE),
    "stdlibUrl": re.compile(r"devenv-stdlib[\s\S]{0,200}?url\s*:\s*(.+)"),
    "requireVersion": re.compile(r"^\s*require_version\s*:\s*(\w+)", re.MULTILINE),
    "devenvInput": re.compile(r"devenv\s*:\s*$", re.MULTILINE),
}


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def find_nix_roots(root: Path, limit: int = 20) -> list[Path]:
    """devenv.nix files, shallow first, skipping build/vendor dirs."""
    skip = {".git", ".direnv", "node_modules", "target", "dist", "build", "result"}
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in skip and not d.startswith("."))
        if "devenv.nix" in filenames:
            found.append(Path(dirpath) / "devenv.nix")
            if len(found) >= limit:
                break
    return found


def scan_text(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for key, rx in PATTERNS.items():
        hits = sorted({m.group(1) if m.groups() else "yes" for m in rx.finditer(text)})
        if hits:
            out[key] = hits
    return out


def merge(dst: dict, src: dict) -> None:
    for key, values in src.items():
        bucket = dst.setdefault(key, [])
        for value in values:
            if value not in bucket:
                bucket.append(value)


def inventory(root: Path) -> dict:
    info: dict = {
        "root": str(root.resolve()),
        "devenvFiles": [],
        "roots": [],
        "stdlib": {},
        "envrc": None,
        "presetsDir": False,
        "toolsDir": False,
        "categoriesFile": None,
        "devcontainer": False,
        "workflows": [],
        "summary": {},
    }

    for name in DEVENV_FILES:
        path = root / name
        if path.exists():
            info["devenvFiles"].append(str(path.relative_to(root)))

    yaml_path = root / "devenv.yaml"
    if yaml_path.exists():
        text = read(yaml_path)
        m = YAML_PATTERNS["stdlibUrl"].search(text)
        info["stdlib"]["pinned"] = bool(m)
        if m:
            info["stdlib"]["url"] = m.group(1).strip().strip('"')
        m = YAML_PATTERNS["requireVersion"].search(text)
        if m:
            info["stdlib"]["requireVersion"] = m.group(1)

    nix = read(root / "devenv.nix") + "\n" + read(root / "devenv.local.nix")
    if "devenv-stdlib" in nix or "lib.devenv.load" in nix:
        info["stdlib"]["loaded"] = "lib.devenv.load" in nix

    info["envrc"] = ".envrc" in info["devenvFiles"]
    info["presetsDir"] = (root / "presets").is_dir()
    info["toolsDir"] = (root / "tools").is_dir()
    for candidate in ("categories.nix", "categories-overlay.nix"):
        if (root / candidate).exists():
            info["categoriesFile"] = candidate
    info["devcontainer"] = (root / ".devcontainer").is_dir()

    workflows = root / ".github" / "workflows"
    if workflows.is_dir():
        info["workflows"] = sorted(p.name for p in workflows.glob("*.y*ml"))

    merged: dict[str, list[str]] = {}
    for devenv_nix in find_nix_roots(root):
        rel = str(devenv_nix.relative_to(root))
        info["roots"].append(rel)
        merge(merged, scan_text(read(devenv_nix)))
        local = devenv_nix.parent / "devenv.local.nix"
        if local.exists():
            merge(merged, scan_text(read(local)))
    info["summary"] = merged
    return info


def render_markdown(info: dict) -> str:
    s = info["summary"]
    lines = [f"# devenv inventory: {info['root']}", ""]

    lines.append("## Files")
    if info["devenvFiles"]:
        lines.append(", ".join(f"`{f}`" for f in info["devenvFiles"]))
    else:
        lines.append("_No devenv files at the root._")
    lines.append("")

    lines.append("## devenv-stdlib")
    pin = info["stdlib"]
    if pin.get("pinned"):
        lines.append(f"- pinned: `{pin.get('url', 'unknown')}`")
    else:
        lines.append("- not pinned in `devenv.yaml`")
    lines.append(f"- load call in nix: {'yes' if pin.get('loaded') else 'no'}")
    if "requireVersion" in pin:
        lines.append(f"- `require_version`: {pin['requireVersion']}")
    lines.append("")

    if info["roots"]:
        lines.append("## devenv roots")
        lines.extend(f"- `{r}`" for r in info["roots"])
        lines.append("")

    def section(title: str, key: str) -> None:
        values = s.get(key)
        if values:
            lines.append(f"## {title}")
            lines.extend(f"- `{v}`" for v in values)
            lines.append("")

    section("Languages enabled", "languages")
    section("Presets enabled", "presets")
    section("Tools enabled", "tools")
    section("Linters enabled", "linters")
    section("Services enabled", "services")
    section("Processes", "processes")
    section("Scripts", "scripts")
    section("Tasks", "tasks")
    section("Env variable names (values not read)", "env")
    section("Policy waivers", "waivers")
    section("providedBy", "providedBy")
    section("Policy modes", "policyModes")

    lines.append("## Directories")
    lines.append(f"- `presets/`: {'yes' if info['presetsDir'] else 'no'}")
    lines.append(f"- `tools/`: {'yes' if info['toolsDir'] else 'no'}")
    lines.append(f"- categories overlay: {info['categoriesFile'] or 'no'}")
    lines.append(f"- devcontainer: {'yes' if info['devcontainer'] else 'no'}")
    lines.append(f"- direnv `.envrc`: {'yes' if info['envrc'] else 'no'}")
    lines.append("")

    if info["workflows"]:
        lines.append("## GitHub workflows")
        lines.extend(f"- `{w}`" for w in info["workflows"])
        lines.append("")

    lines.append("## Notes for the interview")
    if not info["devenvFiles"]:
        lines.append("- No devenv yet: offer a fresh setup (`devenv-setup`) or a migration (`devenv-migrate`).")
    if not pin.get("pinned"):
        lines.append("- Pin missing: round A should confirm the target revision.")
    if not s.get("linters"):
        lines.append("- No linters enabled: round B can propose the quality baseline.")
    if not s.get("languages"):
        lines.append("- No languages enabled: round A must ask which toolchains are used.")
    if not info["envrc"]:
        lines.append("- No `.envrc`: ask direnv vs manual `devenv shell`.")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repo root (default: .)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    root = Path(args.root)
    if not root.is_dir():
        print(f"inspect-devenv: not a directory: {root}", file=sys.stderr)
        return 2

    info = inventory(root)
    if args.json:
        print(json.dumps(info, indent=2, sort_keys=True))
    else:
        print(render_markdown(info))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
