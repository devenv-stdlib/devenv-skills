#!/usr/bin/env python3
"""Scaffold a devenv-stdlib entity and its test skeleton.

Usage:
  scaffold-entity.py tool   --root . --category observability --name otel-cli
  scaffold-entity.py preset --root . --path observability/tracing \
                            --tool observability.otel-cli
  scaffold-entity.py overlay --root . --category observability \
                             --cardinality bundle [--policy-id rl-training]

Writes:
  tool:    tools/<category path>/<name>.nix
           tools/<category path>/<name>/tests/unit/{default.nix,meta.nix}
           cheats/<name>.cheat            (unless --no-cheat)
  preset:  presets/<path>.nix
           presets/<path>/tests/unit/{default.nix,apply.nix}
  overlay: categories.nix                (Form A, or Form B with --policy-id)

Never overwrites without --force. Prints every path it writes.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SUITE = """# Per-owner nix-unit suite. Discovered by tests/lib/discover-suites.nix.
let
  lib = import <nixpkgs/lib>;
  suite = import <devenv4monorepo/tests/lib/suite.nix> {{ inherit lib; }};
in
suite.load ./.
"""

TOOL_META = """{{ lib, ... }}:
let
  stdlib = import <devenv4monorepo/stdlib> {{ inherit lib; }};
  spec = stdlib.mkTool.meta {{
    name = "{name}";
    category = "{category}";
    install = {{ kind = "{kind}"; {install_extra} }};
    upgrade = "{upgrade}";
  }};
in
{{
  testMetaKeepsIdentity = {{
    expr = {{
      inherit (spec) name category path defaultEnable dependsOn provides;
    }};
    expected = {{
      name = "{name}";
      category = "{category}";
      path = {path_nix};
      defaultEnable = false;
      dependsOn = [ ];
      provides = [ ];
    }};
  }};
}}
"""

TOOL_LEAF = """# {description}
{{
  name = "{name}";
  category = "{category}";
  description = "{description}";
  install = {{
    kind = "{kind}";
{install_fields}
  }};
  upgrade = "{upgrade}";
}}
"""

PRESET_LEAF = """# {description}
{{ tools, ... }}:
{{
  path = {path_nix};
  description = "{description}";
  tools = [
{tool_refs}
  ];
}}
"""

PRESET_APPLY = """# Loader coverage for preset {path}.
{{ lib, ... }}:
let
  devenvLoad = import <devenv4monorepo/stdlib/devenv.nix> {{ inherit lib; }};

  freeform = lib.types.submodule {{
    freeformType = lib.types.lazyAttrsOf lib.types.anything;
  }};

  fixtureOptions = {{
    name = lib.mkOption {{
      type = lib.types.str;
      default = "fixture";
    }};
    packages = lib.mkOption {{
      type = lib.types.listOf lib.types.anything;
      default = [ ];
    }};
    assertions = lib.mkOption {{
      type = lib.types.listOf lib.types.anything;
      default = [ ];
    }};
    warnings = lib.mkOption {{
      type = lib.types.listOf lib.types.str;
      default = [ ];
    }};
    enterShell = lib.mkOption {{
      type = lib.types.lines;
      default = "";
    }};
    tasks = lib.mkOption {{
      type = freeform;
      default = {{ }};
    }};
    scripts = lib.mkOption {{
      type = lib.types.attrsOf freeform;
      default = {{ }};
    }};
  }};

  eval =
    extra:
    (lib.evalModules {{
      modules = [
        {{ _module.args.pkgs = {{ }}; }}
        {{
          options = fixtureOptions;
          config = extra;
        }}
      ]
      ++ devenvLoad.modulesFor {{
        categoryRoots = [ <devenv4monorepo/presets/{category_root}> ];
        tools = [ <devenv4monorepo/tools> ];
      }};
    }}).config;
in
{{
  testPresetApplies = {{
    expr =
      let
        cfg = eval {{ presets.{path}.enable = true; }};
      in
      {{
        enabled = cfg.presets.{path}.enable;
        applied = cfg.presets.{path}.result.applied;
      }};
    expected = {{
      enabled = true;
      applied = true;
    }};
  }};
}}
"""

OVERLAY_A = """# Form A category overlay: private nodes under the pin tree.
# Pass this file as `categories = ./categories.nix;` to lib.devenv.load.
{{
  {category}.description = "{description}";
  {category}.cardinality = "{cardinality}";
}}
"""

OVERLAY_B = """# Form B category overlay: a private node plus an overlay-local policy.
# Pass this file as `categories = ./categories.nix;` to lib.devenv.load.
{{ stdlib }}:
{{
  tree.{category}.categoryPolicy = "{policy_id}";
  policies.{policy_id} = stdlib.categories.policy.mkOverlayPolicy {{
    message = "{policy_message}";
    available = cfg: cfg.{available_path} or false;
  }};
}}
"""

CHEAT = """% {name}, devenv-stdlib

# {description}

# Run it
{name} --help

# Common workflow
# {name} <args>
"""


def fail(message: str) -> int:
    print(f"scaffold-entity: {message}", file=sys.stderr)
    return 1


def nix_list(items: list[str]) -> str:
    if not items:
        return "[ ]"
    inner = " ".join(f'"{item}"' for item in items)
    return f"[ {inner} ]"


def write(path: Path, content: str, force: bool) -> bool:
    if path.exists() and not force:
        print(f"skip (exists): {path}")
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"wrote: {path}")
    return True


def tool(args: argparse.Namespace, root: Path) -> int:
    if "/" in args.name or args.name.startswith("_"):
        return fail("tool name must be a plain leaf name, not a path")
    category_dir = Path(*args.category.split("."))
    leaf = root / "tools" / category_dir / f"{args.name}.nix"
    test_dir = root / "tools" / category_dir / args.name / "tests" / "unit"

    install_fields = {
        "nix": f'    attr = "{args.install_attr or args.name}";',
        "catalog": f'    name = "{args.install_attr or args.name}";',
        "project": "    # project-only tool: no package pin",
        "binary": "    package = pkgs: pkgs.callPackage ./package.nix { };",
        "vscode-extension": '    publisher = "publisher";\n    extension = "extension";',
        "docker-image": '    image = "owner/image";',
    }[args.install_kind]
    install_extra = ""
    if args.install_kind == "nix":
        install_extra = f'attr = "{args.install_attr or args.name}";'
    elif args.install_kind == "catalog":
        install_extra = f'name = "{args.install_attr or args.name}";'

    upgrade = args.upgrade or {
        "nix": "flake",
        "binary": "self",
        "project": "none",
    }.get(args.install_kind, "catalog")

    path = args.category.split(".") + [args.name]
    write(
        leaf,
        TOOL_LEAF.format(
            description=args.description,
            name=args.name,
            category=args.category,
            kind=args.install_kind,
            install_fields=install_fields,
            upgrade=upgrade,
        ),
        args.force,
    )
    if not args.no_tests:
        write(test_dir / "default.nix", SUITE, args.force)
        write(
            test_dir / "meta.nix",
            TOOL_META.format(
                name=args.name,
                category=args.category,
                kind=args.install_kind,
                install_extra=install_extra,
                upgrade=upgrade,
                path_nix=nix_list(path),
            ),
            args.force,
        )
    if not args.no_cheat and args.install_kind != "project":
        write(
            root / "cheats" / f"{args.name}.cheat",
            CHEAT.format(name=args.name, description=args.description),
            args.force,
        )
    return 0


def preset(args: argparse.Namespace, root: Path) -> int:
    segments = [s for s in args.path.split("/") if s]
    if len(segments) < 2:
        return fail("preset --path needs at least <category>/<name>")
    leaf = root.joinpath("presets", *segments).with_suffix(".nix")
    test_dir = root.joinpath("presets", *segments, "tests", "unit")

    refs = "\n".join(
        f"    tools.{tool}" for tool in (args.tool or [])
    ) or "    # tools.<category>.<name>"
    write(
        leaf,
        PRESET_LEAF.format(
            description=args.description,
            path_nix=nix_list(segments),
            tool_refs=refs,
        ),
        args.force,
    )
    if not args.no_tests:
        write(test_dir / "default.nix", SUITE, args.force)
        write(
            test_dir / "apply.nix",
            PRESET_APPLY.format(
                path=".".join(segments),
                category_root=segments[0],
            ),
            args.force,
        )
    return 0


def overlay(args: argparse.Namespace, root: Path) -> int:
    target = root / "categories.nix"
    if args.policy_id:
        content = OVERLAY_B.format(
            category=args.category,
            policy_id=args.policy_id,
            policy_message=args.policy_message,
            available_path=args.available or "myProject.enable",
        )
    else:
        content = OVERLAY_A.format(
            category=args.category,
            description=args.description,
            cardinality=args.cardinality,
        )
    write(target, content, args.force)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="entity", required=True)

    t = sub.add_parser("tool", help="scaffold a tool declaration")
    t.add_argument("--root", default=".")
    t.add_argument("--category", required=True)
    t.add_argument("--name", required=True)
    t.add_argument("--install-kind", default="nix",
                   choices=["nix", "catalog", "project", "binary",
                            "vscode-extension", "docker-image"])
    t.add_argument("--install-attr", default=None)
    t.add_argument("--upgrade", default=None,
                   choices=["flake", "catalog", "self", "none"])
    t.add_argument("--description", default=None)
    t.add_argument("--force", action="store_true")
    t.add_argument("--no-tests", action="store_true")
    t.add_argument("--no-cheat", action="store_true")

    p = sub.add_parser("preset", help="scaffold a preset declaration")
    p.add_argument("--root", default=".")
    p.add_argument("--path", required=True, help="attrpath, e.g. observability/tracing")
    p.add_argument("--tool", action="append", default=[], help="tool attrpath to include")
    p.add_argument("--description", default=None)
    p.add_argument("--force", action="store_true")
    p.add_argument("--no-tests", action="store_true")

    o = sub.add_parser("overlay", help="scaffold a categories overlay")
    o.add_argument("--root", default=".")
    o.add_argument("--category", required=True)
    o.add_argument("--cardinality", default="bundle",
                   choices=["exactly-one", "any-of", "zero-or-one", "bundle"])
    o.add_argument("--description", default="Private category.")
    o.add_argument("--policy-id", default=None)
    o.add_argument("--policy-message", default="Environment required")
    o.add_argument("--available", default=None,
                   help="config path for the policy predicate")
    o.add_argument("--force", action="store_true")

    args = parser.parse_args()
    root = Path(args.root)
    if not root.is_dir():
        return fail(f"not a directory: {root}")

    if args.entity == "tool":
        args.description = args.description or f"{args.name} tool."
        return tool(args, root)
    if args.entity == "preset":
        args.description = args.description or f"{args.path} preset."
        return preset(args, root)
    return overlay(args, root)


if __name__ == "__main__":
    raise SystemExit(main())
