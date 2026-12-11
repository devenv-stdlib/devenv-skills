#!/usr/bin/env python3
"""Validate the skills in this repo.

Checks:
  - skills/<name>/SKILL.md exists for every skill directory
  - YAML frontmatter has `name` and `description`
  - frontmatter `name` equals the directory name
  - description is non-empty and reasonably short
  - every `references/...`, `scripts/...` path mentioned in SKILL.md exists
  - bundled .py scripts compile
  - no empty skill directories

Usage: python3 scripts/check-skills.py [--root .]
Exit code 0 when clean, 1 when errors were found.
"""

from __future__ import annotations

import argparse
import py_compile
import re
import sys
from pathlib import Path

LOCAL_REF = re.compile(r"`((?:references|scripts)/[A-Za-z0-9_.\-/]+)`")


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    if not text.startswith("---\n"):
        return {}, ["missing frontmatter (file must start with ---)"]
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, ["unterminated frontmatter"]
    fields: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            errors.append(f"frontmatter line is not key: value: {line!r}")
            continue
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip().strip('"').strip("'")
    return fields, errors


def check_skill(skill_dir: Path) -> list[str]:
    errors: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"{skill_dir.name}: missing SKILL.md"]

    text = skill_md.read_text(encoding="utf-8")
    fields, fm_errors = parse_frontmatter(text)
    errors.extend(f"{skill_dir.name}: {e}" for e in fm_errors)

    name = fields.get("name")
    description = fields.get("description")
    if not name:
        errors.append(f"{skill_dir.name}: frontmatter missing `name`")
    elif name != skill_dir.name:
        errors.append(
            f"{skill_dir.name}: frontmatter name {name!r} != directory {skill_dir.name!r}"
        )
    if not description:
        errors.append(f"{skill_dir.name}: frontmatter missing `description`")
    elif len(description) > 1000:
        errors.append(
            f"{skill_dir.name}: description is {len(description)} chars (keep < 1000)"
        )

    for ref in sorted(set(LOCAL_REF.findall(text))):
        if not (skill_dir / ref).exists():
            errors.append(f"{skill_dir.name}: SKILL.md mentions missing {ref}")

    for py in (skill_dir / "scripts").glob("*.py") if (skill_dir / "scripts").is_dir() else []:
        try:
            py_compile.compile(str(py), doraise=True, cfile="/tmp/check-skills.pyc")
        except py_compile.PyCompileError as exc:
            errors.append(f"{skill_dir.name}: {py.name} does not compile: {exc}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    args = parser.parse_args()

    root = Path(args.root)
    skills_root = root / "skills"
    if not skills_root.is_dir():
        print(f"check-skills: no skills/ directory under {root}", file=sys.stderr)
        return 2

    skill_dirs = sorted(p for p in skills_root.iterdir() if p.is_dir())
    if not skill_dirs:
        print("check-skills: no skills found", file=sys.stderr)
        return 1

    errors: list[str] = []
    for skill_dir in skill_dirs:
        errors.extend(check_skill(skill_dir))

    if errors:
        for error in errors:
            print(f"error: {error}")
        return 1

    print(f"ok: {len(skill_dirs)} skills")
    for skill_dir in skill_dirs:
        print(f"  - {skill_dir.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
