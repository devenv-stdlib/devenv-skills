---
name: devenv-authoring
description: Write custom entities for devenv-stdlib - tools, presets, categories, category policies, obligations/providers, linter catalog entries - and test them with nix-unit and BATS. Use when a repo needs something the framework does not ship, when extending devenv-stdlib itself, or when asked to "write a tool/preset/category/policy" or "add tests for a devenv entity".
---

# Authoring devenv-stdlib entities

A devenv-stdlib catalog is a set of small declarative leaves:

```
tool      an installable thing         tools/<...>/<name>.nix
preset    a named switch / bundle      presets/<category>/<...>/<name>.nix
category  a node in the choice tree    stdlib/categories.nix + overlays
policy    availability of a category   stdlib/category-policy.nix + overlays
obligation a capability to cover      stdlib/obligations.nix
provider  a leaf that covers it        provides = [ "family.capability" ]
linter    a catalog check            stdlib/linters.nix
```

Every leaf is declared, validated, and tested the same way: a file returning
an attrset (or a function of `lib`/`stdlib`/`tools`/`presets`), discovered by
the loader, covered by a sibling `tests/` suite.

## Ground rules

1. **Never import `stdlib/` by relative path from a leaf.** Presets get
   `{ stdlib, tools, presets, lib }`; tools get `{ stdlib, lib }`. Use the
   argument. The import guard rejects `../stdlib`.
2. **One preset per tool by default.** Bundle only when tools must ship
   together (a cache and its cleaner). Opinionated multi-tool stacks belong in
   a consumer composition, not the framework.
3. **Names starting with `_` are skipped**, and any `tests/` directory is
   skipped by discovery. Use `_` for helpers.
4. **Every file gets a one-line comment** saying what it is.
5. **Unknown fields are errors.** Do not invent fields; the message names a
   near miss.
6. **Test beside the leaf**: `tools/<...>/<name>/tests/unit/` or
   `presets/<...>/<name>/tests/unit/`.

## Decide what you are writing

| Need | Entity | Reference |
| --- | --- | --- |
| Install a binary / provide a CLI | tool | `references/tool-declarations.md` |
| Group tools behind one switch, add project config | preset | `references/preset-declarations.md` |
| Add a choice group, change cardinality, add a policy | category overlay | `references/categories-and-policies.md` |
| Force/forbid a language policy | policy mode | `references/categories-and-policies.md` |
| Cover a required capability | obligation provider | `references/categories-and-policies.md` |
| Waive / declare external coverage | `stdlib.policy` | `references/categories-and-policies.md` |
| Add a cross-cutting check | linter catalog (upstream) | `references/categories-and-policies.md` |
| Prove it works | nix-unit / BATS | `references/testing.md` |

## Workflow

### 1. Survey before writing

```sh
# What already exists?
find tools presets -name '*.nix' -not -path '*/tests/*' | sort
# What categories exist?
nix eval --impure --expr '...'   # or read stdlib/categories.nix
# What does the pin export?
```

In a consumer repo, the pin lives in the Nix store / flake input; in the
devenv-stdlib checkout it is `./stdlib`. Prefer reusing an existing category
path over inventing a parallel one.

### 2. Scaffold

```sh
python3 scripts/scaffold-entity.py tool \
  --root . --category observability --name otel-cli \
  --install-kind nix --install-attr otel-cli

python3 scripts/scaffold-entity.py preset \
  --root . --path observability/tracing --tool observability.otel-cli

python3 scripts/scaffold-entity.py overlay \
  --root . --category observability --cardinality bundle
```

It writes the leaf, a sibling `tests/unit/default.nix`, and a topic test
skeleton. Review every generated line - a scaffold is a starting point, not a
finished entity.

### 3. Declare

Follow the reference for the entity. Keep declarations thin: install, category,
a sentence of description, and only the payload the tool actually needs.

### 4. Test

Minimum for a new tool:

- a **meta** test: `stdlib.mkTool.meta spec` keeps `name`, `path`,
  `category`, `provides`, `dependsOn`;
- a **project** test: evaluating the tool enabled produces the expected
  packages / env / tasks (use `lib.evalModules` with the fixture in
  `references/testing.md`);
- if it `provides` an obligation: a policy test showing the id clears.

Minimum for a new preset:

- it applies when enabled and `when` holds;
- it includes exactly the intended tools;
- it stays inert when its category policy is off;
- its `provides` ids are known obligation ids.

Run:

```sh
nix-unit -I nixpkgs=flake:nixpkgs -I devenv4monorepo=$PWD \
  tools/observability/otel-cli/tests/unit/default.nix
nix-unit:test          # every suite
test-devenv-unit       # nix-unit + BATS
bats -r --jobs "$(nproc)" tests
```

### 5. Document

- Add a `cheats/<leaf>.cheat` sheet for a new tool (navi discovers it by the
  first tag = leaf name).
- If the entity is part of the public pin, update `docs/content/stdlib.md` or
  `docs/content/tools.md` in devenv-stdlib.
- API surface changes need the golden files updated:
  `tests/unit/stdlib/api.nix` (exported attrpaths) and
  `tests/unit/surface.nix` (options / tasks / scripts).

### 6. Check the diff

```sh
treefmt
statix check .
deadnix --fail .
nixf-diagnose .
```

## Worked example: a tool + preset + overlay + tests

`tools/observability/otel-cli.nix`

```nix
# OpenTelemetry CLI for emitting spans from shell scripts and tasks.
{
  name = "otel-cli";
  category = "observability";
  description = "emit OpenTelemetry spans from shell scripts";
  install = {
    kind = "nix";
    attr = "otel-cli";
  };
  tasks = {
    "smoke" = {
      exec = "otel-cli --version";
    };
  };
}
```

`presets/observability/tracing.nix`

```nix
# Tracing preset: the CLI plus a default service name for local spans.
{ tools, ... }:
{
  path = [ "observability" "tracing" ];
  description = "OpenTelemetry tracing helpers.";
  tools = [ tools.observability.otel-cli ];
  project = {
    env.OTEL_SERVICE_NAME = "devenv";
  };
}
```

`categories.nix` (consumer overlay)

```nix
# Form A: add a private bundle node under the pin tree.
{
  observability.description = "Observability CLIs and agents.";
  observability.cardinality = "bundle";
}
```

`tools/observability/otel-cli/tests/unit/default.nix`

```nix
# Per-owner nix-unit suite. Discovered by tests/lib/discover-suites.nix.
let
  lib = import <nixpkgs/lib>;
  suite = import <devenv4monorepo/tests/lib/suite.nix> { inherit lib; };
in
suite.load ./.
```

`tools/observability/otel-cli/tests/unit/meta.nix`

```nix
{ lib, ... }:
let
  stdlib = import <devenv4monorepo/stdlib> { inherit lib; };
  spec = stdlib.mkTool.meta {
    name = "otel-cli";
    category = "observability";
    install = { kind = "nix"; attr = "otel-cli"; };
    upgrade = "flake";
  };
in
{
  testMetaKeepsIdentity = {
    expr = {
      inherit (spec) name category path;
      inherit (spec) provides dependsOn;
    };
    expected = {
      name = "otel-cli";
      category = "observability";
      path = [ "observability" "otel-cli" ];
      provides = [ ];
      dependsOn = [ ];
    };
  };
}
```

The full evalModules fixture for a project test is in
`references/testing.md`.

## Bundled resources

- `references/tool-declarations.md` - every tool field, install/upgrade matrix,
  examples for nix / binary / catalog / project-only / vscode / docker tools.
- `references/preset-declarations.md` - every preset field, examples,
  includes/refs, exportTasks, workflows, extraOptions.
- `references/categories-and-policies.md` - tree, cardinalities, Form A/B
  overlays, `mkOverlayPolicy`, `categoryPolicy`, must-pick, registry,
  warnings, obligations, `providedBy` / `waiver`, linter catalog.
- `references/testing.md` - nix-unit layout and harness, evalModules fixture,
  golden files, BATS conventions, what to test per entity, debugging tests.
- `scripts/scaffold-entity.py` - creates a leaf + test skeleton.

## Running commands

Enter the environment once per batch, not once per command: every
`devenv shell` entry re-runs enterShell (hook install, formatters, the status
report), so N commands in N shells pay that cost N times.

```sh
devenv tasks run <task>                    # defined task (prefer its MCP tool)
devenv -q shell -- bash -c 'cmd1 && cmd2'  # several ad-hoc commands, one entry
devenv -q shell -- cmd >/tmp/out 2>&1 || tail -n 40 /tmp/out  # tail on failure
```

- For anything the repo defines as a task, prefer its tool on the stdlib MCP
  server (`devenv-tasks-mcp`; `devenv up` starts it; the tool name is the task
  name sanitized): it is discoverable from the tool list and prints only the
  task output. Fall back to `devenv tasks run <task>` (add `--mode single` to
  skip dependency tasks you do not need).
- `-q` silences devenv logs only. Add `-O stdlib.report.enterShell:bool false`
  to drop the stdlib status report, or set `stdlib.report.enterShell = false`
  in `devenv.local.nix` for agent sessions.
- Keep output small: leave `--show-output` off unless debugging, pipe through
  `tail`/`rg`, or read a log file instead of printing everything.

## Related skills

`devenv-languages` (language presets), `devenv-policy-waivers` (obligations),
`devenv-troubleshooting` (load errors), `devenv-maintainer` (upstream rules).
