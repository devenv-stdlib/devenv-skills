# Testing entities: nix-unit and BATS

Two runners, two jobs:

| Runner | Use for |
| --- | --- |
| **nix-unit** | Pure Nix: declarations, meta, project payload evaluation, categories, policies, obligations, golden surfaces. |
| **BATS** | Shell: scripts, hooks, catalog tooling, setup, anything that spawns processes. |

## nix-unit

### Layout

Per-owner suites live beside the leaf and are discovered automatically:

```
tools/observability/otel-cli/
  otel-cli.nix
  tests/unit/
    default.nix     # suite entry
    meta.nix        # topic files
    project.nix
presets/python/lint/ruff/
  tests/unit/
    default.nix
    ...
```

`tests/unit/default.nix` is always the same:

```nix
# Per-owner nix-unit suite. Discovered by tests/lib/discover-suites.nix.
let
  lib = import <nixpkgs/lib>;
  suite = import <devenv4monorepo/tests/lib/suite.nix> { inherit lib; };
in
suite.load ./.
```

`suite.load` imports every topic `*.nix` in the directory (except
`default.nix` and `harness.nix`) and merges their attrsets. Duplicate test
names throw.

Topic files receive the harness:

```nix
{ lib, stdlib, versions, contains, ... }:
{
  testSomething = {
    expr = ...;
    expected = ...;
  };
}
```

`tests/lib/harness.nix` provides `lib`, `stdlib` (the repo's stdlib),
`ci`, `project`, `debtmap`, `versions`, a `policy` helper and `contains`.

### Run

```sh
# inside devenv shell
nix-unit -I nixpkgs=flake:nixpkgs -I devenv4monorepo=$PWD \
  tools/observability/otel-cli/tests/unit/default.nix

# all owner suites + main suite through the stdlib task
nix-unit:test

# nix-unit + BATS
test-devenv-unit
```

The `nix-unit:test` task discovers `tools/**/tests/unit/default.nix` and
`presets/**/tests/unit/default.nix`, writes JUnit XML under `junit/`, and also
runs `tests/unit/default.nix` when present.

### Test 1 - pure meta

```nix
{ lib, ... }:
let
  stdlib = import <devenv4monorepo/stdlib> { inherit lib; };
  spec = stdlib.mkTool.meta {
    name = "otel-cli";
    category = "observability";
    install = { kind = "nix"; attr = "otel-cli"; };
    upgrade = "flake";
    provides = [ ];
  };
in
{
  testMeta = {
    expr = {
      inherit (spec) name category path defaultEnable dependsOn provides;
    };
    expected = {
      name = "otel-cli";
      category = "observability";
      path = [ "observability" "otel-cli" ];
      defaultEnable = false;
      dependsOn = [ ];
      provides = [ ];
    };
  };

  testUnknownCategoryFails = {
    expr = builtins.tryEval (
      stdlib.mkTool.meta {
        name = "x";
        category = "no.such.node";
        install = { kind = "nix"; attr = "x"; };
        upgrade = "flake";
      }
    );
    expected = { success = false; value = false; };
  };
}
```

A tool meta test can read the leaf instead of re-declaring it:
`stdlib.mkTool.specs [ <devenv4monorepo/tools/.../leaf.nix> ]`.

### Test 2 - project payload with evalModules

Use a fixture that declares only the options your project payload touches.
The in-repo pattern (from `presets/cache/build-cleaner/tests/unit/project.nix`):

```nix
{ lib, ... }:
let
  devenvLoad = import <devenv4monorepo/stdlib/devenv.nix> { inherit lib; };

  freeform = lib.types.submodule {
    freeformType = lib.types.lazyAttrsOf lib.types.anything;
  };

  fixtureOptions = {
    name = lib.mkOption { type = lib.types.str; default = "fixture"; };
    packages = lib.mkOption {
      type = lib.types.listOf lib.types.anything;
      default = [ ];
    };
    assertions = lib.mkOption {
      type = lib.types.listOf lib.types.anything;
      default = [ ];
    };
    warnings = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
    };
    enterShell = lib.mkOption { type = lib.types.lines; default = ""; };
    tasks = lib.mkOption { type = freeform; default = { }; };
    scripts = lib.mkOption { type = lib.types.attrsOf freeform; default = { }; };
  };

  eval =
    extra:
    (lib.evalModules {
      modules = [
        { _module.args.pkgs = { otel-cli = "otel-cli-fixture"; }; }
        { options = fixtureOptions; config = extra; }
      ]
      ++ devenvLoad.modulesFor {
        categoryRoots = [ <devenv4monorepo/presets/observability> ];
        tools = [ <devenv4monorepo/tools/observability> ];
      };
    }).config;
in
{
  testEnabledInstallsPackage = {
    expr =
      let
        cfg = eval { tools.otel-cli.enable = true; };
      in
      {
        enabled = cfg.tools.otel-cli.enable;
        hasPackage = builtins.elem "otel-cli-fixture" cfg.packages;
        hasTask = cfg.tasks ? "otel-cli:smoke";
      };
    expected = {
      enabled = true;
      hasPackage = true;
      hasTask = true;
    };
  };

  testDisabledDoesNothing = {
    expr = (eval { }).packages;
    expected = [ ];
  };
}
```

`modulesFor` is a private loader helper used by in-repo tests. In a consumer
repo, test against the public surface instead:

```nix
{ inputs, lib, ... }:
let
  cfg = (lib.evalModules {
    modules = [
      { _module.args.pkgs = { }; }  # stub whatever your payload reads
      { options = fixtureOptions; config = { tools.my-tool.enable = true; }; }
      (inputs.devenv-stdlib.lib.devenv.load {
        presets = [ ./presets ];
        tools = [ ./tools ];
      })
    ];
  }).config;
in
{ ... }
```

If the public module needs the full devenv option surface, reuse a minimal
devenv fixture from the pin's tests rather than re-declaring hundreds of
options.

For an offline stub of a binary tool, write
`package = pkgs': pkgs'.<stub-attr> or (release pkgs');` in the leaf and set
`_module.args.pkgs = { <stub-attr> = "fixture-string"; };` in the test. Pick a
stub attribute that does not exist in the pinned nixpkgs: a tool's own name can
already be an unrelated nixpkgs package.

### Test 3 - category overlay

```nix
{ lib, ... }:
let
  stdlib = import <devenv4monorepo/stdlib> { inherit lib; };
  overlay = import <devenv4monorepo/stdlib/category-overlay.nix> {
    inherit lib;
    categories = stdlib.categories;
  };
  merged = overlay.build {
    tree.observability.cardinality = "bundle";
  };
in
{
  testOverlayAddsNode = {
    expr = (merged.resolve "observability").cardinality;
    expected = "bundle";
  };

  testOverlayCannotRedefinePinNode = {
    expr = builtins.tryEval (merged.resolve "harness").cardinality == "any-of";
    expected = false;
  };
}
```

(Adjust the private helper names to the pin; `stdlib/category-overlay.nix`
exports the builder the loader uses.)

### Test 4 - policy / obligation

```nix
{ lib, ... }:
let
  policy = import <devenv4monorepo/stdlib/policy.nix> { inherit lib; };
  obligations = import <devenv4monorepo/stdlib/obligations.nix> { inherit lib; };
in
{
  testKnownIds = {
    expr = builtins.elem "python.types" obligations.ids;
    expected = true;
  };

  testUnknownProvidesThrows = {
    expr = builtins.tryEval (
      obligations.checkProvides {
        what = "tool x";
        file = ./x.nix;
      } [ "python.nope" ]
    );
    expected = { success = false; value = false; };
  };
}
```

End-to-end obligation tests evaluate a fixture config and inspect
`config.assertions` (see `tests/unit/stdlib/policy.nix`).

### Golden surfaces

Adding a public option, task, script or exported attrpath needs a golden
update:

- `tests/unit/stdlib/api.nix` - every exported attrpath.
- `tests/unit/surface.nix` - option paths, task names, script names declared
  by loading the catalog.

The surface golden evaluates with `pkgs = throw "surface goldens must not
force pkgs"`: declaring options and task names must never force `pkgs`. A tool
without tasks or new options leaves the golden unchanged; an addition is one
line; a removal or rename is a breaking change. Add a line for an addition;
never hand-delete a path just to make the test pass.

## Import guard

Only files under `stdlib/`, `flake.nix` and the tests listed in
`modules/hooks/import-guard-tests.txt` may name `stdlib/` by path. The list is
ordered and has no wildcards, and the hook rejects an entry that no longer
names `stdlib/`: a rewritten test that is on the list must keep importing
stdlib by path. Tests beside a leaf are exempt; a leaf takes the `stdlib`
argument instead.

## BATS

### Layout

```
tests/*.bats              cross-cutting (setup, update, skills, import-guard, ...)
tests/shell/*.bats        shell helpers
tests/setup/*.bats        setup.sh
```

Per-owner BATS suites can live beside a leaf too; discovery runs
`bats --recursive tests` by default.

### Conventions

```bash
#!/usr/bin/env bats
# What this covers, in one or two lines.

bats_require_minimum_version 1.5.0

setup() {
  REPO_DIR="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
  # shellcheck disable=SC1091
  source "$REPO_DIR/includes/shell/example.sh"
  unset EXAMPLE_ENV
}

@test "example_env sets the default" {
  example_env
  [ "$EXAMPLE_ENV" = "default" ]
}

@test "example_env keeps an explicit value" {
  export EXAMPLE_ENV=explicit
  example_env
  [ "$EXAMPLE_ENV" = "explicit" ]
}

@test "example_env fails on a bad value" {
  export EXAMPLE_ENV=bad
  run example_env
  [ "$status" -ne 0 ]
  [[ "$output" == *"bad"* ]]
}
```

Rules:

- `bats_require_minimum_version 1.5.0` for `run` flags.
- Use `BATS_TEST_TMPDIR` for scratch files; never write into the repo.
- No network, no live services. Stub CLIs in a temp `PATH` dir.
- `skip` under `CI` or `GITHUB_ACTIONS` when the test needs Docker/TTY.
- Quote paths; tests run from `$BATS_TEST_DIRNAME`.
- Keep one behavior per `@test`.

### Run

```sh
bats tests/shell/docker-rootless.bats
bats -r --jobs "$(nproc)" tests
test-devenv-unit          # nix-unit + BATS
test-devenv-bats          # BATS only
```

## What to test per entity

| Entity | Minimum |
| --- | --- |
| tool | meta identity; enabled project payload; disabled no-op; provides clears its id |
| preset | applies; includes intended tools; inert when policy off; requires fails with message |
| category overlay | node resolves; cardinality enforced; collision throws |
| overlay policy | available predicate; mode on/off; unknown id throws |
| obligation provider | id known; open id clears when leaf on |
| linter catalog | backend; provides id; defaultEnable |
| golden surface | update api.nix / surface.nix for any addition |

## Debugging tests

```sh
# evaluate one expression with the same NIX_PATH
nix eval --impure --expr 'let lib = import <nixpkgs/lib>; in ...' \
  -I nixpkgs=flake:nixpkgs -I devenv4monorepo=$PWD

# one suite, verbose
nix-unit -I nixpkgs=flake:nixpkgs -I devenv4monorepo=$PWD path/to/default.nix

# a failing BATS test
bats --print-output-on-failure tests/foo.bats

# deeper Nix trace
nix eval --show-trace ...
```

Common nix-unit failures:

- `attribute 'x' missing` - the fixture options do not declare what your
  payload reads. Add the option to the fixture.
- `cannot coerce a function to a string` - you forgot to apply a module
  function or passed a function where a value is expected.
- `infinite recursion` - `project` reads `config.<option>` that it also sets.
- `anonymous lambda called with unexpected argument` - leaf signature names
  an argument the loader does not pass (`stdlib` is passed; `inputs` is not).
