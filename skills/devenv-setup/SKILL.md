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
  https://devenv.sh/getting-started/. On a host where `devenv` is installed for
  login shells only (a Nix profile), a non-interactive agent shell does not
  find it: wrap commands as `bash -lc 'devenv shell -- <command>'`.
- Ubuntu 24.04 or 26.04 LTS, x86_64 or aarch64 (the supported hosts).
- git, and optionally direnv + nix-direnv.
- A devenv-stdlib revision to pin: a release tag when one exists, otherwise
  a commit SHA.

Ask which revision to pin if the user did not say. Do not invent a tag.

## Working in the shell

Every tool command runs through the project shell from the repository root:

```sh
devenv shell -- <command> 2>&1 | tail -n 40; echo "exit: $?"
```

- Shell entry prints a long banner (hooks, unused-category warnings, build
  matrix, generated-file status) before your command's output. Filter it and
  keep the exit status; do not read the first lines as the result.
- The first entry after a configuration change takes minutes; later ones tens
  of seconds. Use long timeouts.
- Never call `cargo`, `rustc`, `prek`, `treefmt` or `nix-unit` bare: a host
  toolchain leaks in outside the shell. `prek` is on PATH only inside it.
- Quote every path. Check `git status` after hook runs and after an input
  override.
- Nix evaluates only git-known files: `git add -N <path>` makes a new preset,
  tool or skills declaration visible to evaluation.

The full details, banner contents and agent rules are in
`references/shell-and-template.md`.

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

The template also wires `nix-log` (`github:rvolosatovs/nix-log`), the private
backend for `stdlib.log`; it is optional, and tools read `stdlib.log`, never
the input. Add `rust-overlay` only when Rust channels other than nixpkgs are
used, and `nixpkgs-python` only when `languages.python.version` is set.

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
- Declaring agent skills: create `skills/<source>.nix`, pass
  `skills = [ ./skills ];` to the loader, and pin sources in
  `skills.lock.json` with `skills:update` before `skills:install`.
- A new file or directory the evaluation reads is invisible until git knows
  it: `git add -N <path>` is enough.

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
devenv test                 # builds the shell and runs enterTest
```

`devenv test` runs `enterTest`, not your language's test runner: a Rust
consumer gets no `cargo test` unless `enterTest` runs it. Add the test command
you want to `enterTest` in `devenv.local.nix`.

If the first evaluation fails:

- Obligation message -> `devenv-policy-waivers`.
- Category / overlay / cardinality -> `devenv-troubleshooting`.
- Missing input -> re-read `devenv.yaml`; run `devenv update` to refresh the
  lock.

Commit `devenv.lock`. It is the reproduction record.

## Generated files and .gitignore

Generated files are written by devenv tasks; the shell banner names each file
with its task. Refresh all of them with
`devenv tasks run stdlib:update-generated` (CI files: `ci:update-language-matrix`,
`ci:update-actionlint`, `ci:update-advisories`; the managed ignore block:
`stdlib:update-gitignore`). `.pre-commit-config.yaml` and `.debtmap.toml` are
generated and gitignored: edit the options, never the files.

`stdlib.gitignore.enable = true;` maintains a block between
`# >>> devenv-stdlib >>>` and `# <<< devenv-stdlib <<<` in `.gitignore`, from
the available languages and services, tool declarations and
`stdlib.gitignore.extra`. Hand-written lines stay outside the block;
`stdlib.gitignore.languages.<lang> = false;` drops one language's template.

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

```sh
# edit the url/revision in devenv.yaml, then
devenv update devenv-stdlib
devenv shell -- true
devenv tasks run stdlib:update-generated   # if the banner reports stale files
devenv test
```

Commit `devenv.yaml`, `devenv.lock` and the regenerated files together, and
remove workarounds the new commit makes unnecessary in the same commit.
`devenv update` without a name updates every input; name one to move only it
(`devenv update git-hooks` is the usual lock-only refresh).

When reproducing the framework's nixpkgs outside devenv, take the lock node the
root input follows, not the node literally named `nixpkgs`: the followed node
can be `nixpkgs_2` while `nixpkgs` is a years-old tree from another input.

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

## Bundled resources

- `references/shell-and-template.md` - shell entry, banner, timing, input
  overrides, option types, generated files, managed `.gitignore`, template
  contents, pin moves, skills declarations, the build-cache preset.

## Related skills

`devenv-interview` (decide what to enable), `devenv-languages`,
`devenv-hooks`, `devenv-ci`, `devenv-migrate` (bring an existing setup over),
`devenv-troubleshooting`.
