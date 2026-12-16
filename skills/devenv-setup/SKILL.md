---
name: devenv-setup
description: Wire devenv-stdlib into a repository - pin the flake input, import lib.devenv.load, add local overrides and direnv, and verify the first shell. Use when a repo has no devenv at all, when devenv exists but does not use devenv-stdlib, or when asked to bootstrap a monorepo development environment from scratch.
---

# Set up devenv-stdlib in a repo

Goal: a repository where `devenv shell` gives every developer the same
toolchain, and where the framework catalog is loaded through one pin.

## Prerequisites

- Nix with flakes enabled, and `devenv` on PATH.
  `./setup.sh` from the devenv-stdlib checkout installs both, or follow
  https://devenv.sh/getting-started/.
- Ubuntu 24.04 or 26.04 LTS, x86_64 or aarch64 (the supported hosts).
- git, and optionally direnv + nix-direnv.
- A devenv-stdlib revision to pin: a release tag when one exists, otherwise
  a commit SHA.

Ask which revision to pin if the user did not say. Do not invent a tag.

## Step 1 - pin the input in `devenv.yaml`

Create or edit `devenv.yaml` at the repo root:

```yaml
# yaml-language-server: $schema=https://devenv.sh/devenv.schema.json
inputs:
  devenv-stdlib:
    url: github:devenv-stdlib/devenv-stdlib/<tag-or-sha>

  # Reuse the pin's locked nixpkgs so both evaluate the same tree.
  nixpkgs:
    follows: devenv-stdlib/nixpkgs

  # Match the modules the pin was tested against.
  devenv:
    url: github:cachix/devenv/v2.4.0?dir=src/modules

  git-hooks:
    url: github:cachix/git-hooks.nix

  treefmt-nix:
    url: github:numtide/treefmt-nix
    inputs:
      nixpkgs:
        follows: nixpkgs

  # Needed when languages.python.version is set.
  nixpkgs-python:
    url: github:cachix/nixpkgs-python
    inputs:
      nixpkgs:
        follows: nixpkgs

  # Needed for Rust channels other than nixpkgs.
  rust-overlay:
    url: github:oxalica/rust-overlay
    inputs:
      nixpkgs:
        follows: nixpkgs

imports:
  - ./devenv.nix

require_version: true
```

Drop inputs the repo does not need. Keep `nixpkgs.follows` - it is lockfile
wiring, not a binary cache.

**Do not** import the pin under `imports:` with `flake: false`. That pulls the
remote's own `devenv.nix` (the publisher dogfood checkout), not a consumer
module. Pin the flake as an input and put the load call in `./devenv.nix`.

## Step 2 - load the catalog in `devenv.nix`

```nix
{ inputs, ... }:
{
  # The v2.4.0 modules tag still ships latest-version = 2.3.1; align with
  # the release CLI so require_version: true matches.
  devenv.latestVersion = "2.4.0";

  imports = [
    (inputs.devenv-stdlib.lib.devenv.load {
      presets = [ ./presets ];
      tools = [ ./tools ];
      # categories = ./categories.nix;        # optional overlay
      # devenvModules = inputs.devenv;         # discover new language ids
    })
  ];
}
```

Notes:

- Both `presets` and `tools` are optional. Omit an argument until that
  directory exists: a missing presets path fails evaluation; a missing tools
  path is skipped.
- Never pass the framework's own `presets/` or `tools/` - `load` rejects them.
- `categories` accepts a path to a `.nix` file (function receives `lib` and
  `stdlib`) or an attrset. See `devenv-authoring`.
- `devenvModules` unions the pin's language/service snapshot with the ids in
  the devenv tree.

## Step 3 - local overrides

Create `devenv.local.nix` for per-project or personal settings:

```nix
{ ... }:
{
  name = "my-project";

  languages.python.enable = true;

  # presets.python.lint.ruff.enable = true;
  # packages = [ pkgs.hello ];
}
```

- In a **consumer monorepo**, commit `devenv.local.nix` (team settings).
- For personal taste, either keep it untracked or import a gitignored
  `devenv.local.nix` from a committed file.
- `devenv.local.nix` is automatically merged by devenv; do not import it
  yourself.

## Step 4 - direnv (optional)

Commit `.envrc`:

```sh
use devenv
```

Then each developer runs `direnv allow` once. Without direnv:

```sh
eval "$(devenv hook bash)"   # once per shell
devenv allow
```

## Step 5 - verify

```sh
devenv shell -- true        # evaluates and enters the shell
devenv info                 # versions and inputs
devenv test                 # if enterTest / tests exist
```

If the first evaluation fails:

- Obligation message -> `devenv-policy-waivers`.
- Category / overlay / cardinality -> `devenv-troubleshooting`.
- Missing input -> re-read `devenv.yaml`; run `devenv update` to refresh the
  lock.

Commit `devenv.lock`. It is the reproduction record.

## Monorepo patterns

Pick one and state it in the plan:

1. **One root devenv** at the repo root; every package shares the shell.
   Simplest. Use when all languages are wanted everywhere.
2. **One devenv per project** (`apps/api/devenv.nix`, `apps/web/devenv.nix`)
   with a shared pin in each `devenv.yaml`, or a shared flake input via
   `devenv.yaml` `inputs`. More isolation, more duplication.
3. **Root shell + per-project `devenv.local.nix`** imported from the root.
   Middle ground: one pin, per-project enables.

For option 2, keep the pin revision identical across roots or the toolchains
drift again.

## Updating the pin

> When `devenv-tasks-mcp` is running (`devenv up` starts it), call the MCP tool
> for a task instead of `devenv tasks run` - the tool name is the task name
> sanitized (`devenv:test-devenv-unit` -> `devenv_test-devenv-unit`). Each tool
> takes an optional `mode` (`before`, `single`, `after`, `all`; default
> `before`). The CLI commands below remain the fallback when the server is not
> running.

```sh
# edit the url/revision in devenv.yaml, then
devenv update
devenv shell -- true
devenv tasks run devenv:test-devenv-unit   # if the repo has tests
```

Bump deliberately: read the pin's release notes / `docs/content/stdlib.md`
for renamed options. `lib.version` and `lib.apiVersion` are available from
`inputs.devenv-stdlib.lib`.

## What "done" looks like

- `devenv.yaml` pins one revision and follows nixpkgs.
- `devenv.nix` imports exactly one `lib.devenv.load` call.
- `devenv.local.nix` holds project enables.
- `devenv.lock` committed.
- `devenv shell -- true` succeeds.
- The user knows whether `devenv.local.nix` is committed or personal.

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

`devenv-interview` (decide what to enable), `devenv-languages`,
`devenv-hooks`, `devenv-ci`, `devenv-migrate` (bring an existing setup over),
`devenv-troubleshooting`.
