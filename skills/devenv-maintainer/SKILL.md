---
name: devenv-maintainer
description: Change the devenv-stdlib package itself - modules, stdlib helpers, docs, tests, toolchain catalog, releases. Use when working inside a devenv-stdlib checkout, when asked to "fix devenv-stdlib", add a framework entity, update the language snapshot, or prepare a release.
---

# Maintainer guide for devenv-stdlib

This skill is for changing the package, not for consuming it. Consumers pin
the flake; maintainers clone the repo.

## Workstation

- Ubuntu 24.04 or 26.04 LTS (x86_64/aarch64), `curl`, a user that can create
  `/nix`.
- Host `prek`, `nixfmt`, `statix`, `deadnix` (Homebrew on the host).
- Commit on the host, not inside Docker (VMware user namespaces make `bwrap`
  flaky).

```sh
./setup.sh
devenv shell
```

Languages stay **off** in this repo. Do not enable `languages.javascript` or
`languages.typescript` to work on `docs/`; Node comes from `pkgs.nodejs`.
`devenv.local.nix` is gitignored here.

## Daily loop

> When `devenv-tasks-mcp` is running (`devenv up` starts it), call the MCP tool
> for a task instead of `devenv tasks run` - the tool name is the task name
> sanitized (`devenv:test-devenv-unit` -> `devenv_test-devenv-unit`). Each tool
> takes an optional `mode` (`before`, `single`, `after`, `all`; default
> `before`). The CLI commands below remain the fallback when the server is not
> running.

```sh
# edit modules/, stdlib/, docs/content/, presets/, tools/, tests/
# tasks run without a shell entry (see "Running commands"):
devenv tasks run devenv:test-devenv-unit         # nix-unit + BATS
devenv tasks run devenv:test-devenv-integration  # nixosTest, actionlint, act
devenv test                                     # enterTest + BATS
devenv update git-hooks                         # refresh only the git-hooks lock input
```

Inside an interactive shell the shortcuts `test-devenv`, `test-devenv-unit`
and `test-devenv-integration` do the same.

Do not edit `.devenv/` or other generated files.

## Module layout

`modules/` is topical: `devenv`, `hooks/`, `languages/`, `ides/`, `debtmap/`,
`openspec/`, `speckit/`, `packages/`, `update/`, `test/`, `lib/`.
`modules/devenv.nix` is the barrel imported by `devenv.yaml`.

Split a module when it mixes concerns, grows past ~100 lines, or duplicates a
pattern in the same directory. Obvious cuts land in the same change; large
ambiguous moves need a proposed tree first.

## Tests

| Suite | Role |
| --- | --- |
| `tests/unit/` | Main nix-unit suite: stdlib and cross-cutting topics |
| `tools/**/tests/{unit,integration}/` | Per-tool suites (discovered) |
| `presets/**/tests/{unit,integration}/` | Per-preset suites (discovered) |
| `tests/setup/setup.bats` | `setup.sh` |
| `tests/update.bats` | publisher vs consumer update |
| `tests/skills.bats` | `.agents/skills/` <-> `skills-lock.json` |
| `tests/toolchain-latest.bats` | catalog alignment, no network |
| `tests/shell/*.bats` | shell helpers |
| `tests/tag-hook.bats` | failing suite blocks `git tag` |
| `tests/import-guard.bats` | `modules/hooks/import-guard.py` |
| `tests/integration/` | nixosTest, generated workflow, eval asserts |

```sh
bats -r --jobs "$(nproc)" tests
nix-unit -I nixpkgs=flake:nixpkgs -I devenv4monorepo=$PWD tools/scanners/aletheore/tests/unit/default.nix
test-devenv-unit
test-devenv-integration
build-act-image
```

Test helpers: `tests/lib/{harness,suite,discover-suites,mock-framework}.nix`.
Main-suite loader tests use `tests/fixtures/mock-framework/`, not production
trees.

Adding a public option, task, script or exported path requires updating the
goldens: `tests/unit/stdlib/api.nix` and `tests/unit/surface.nix`.

## Import guard

`stdlib-import-guard` runs `modules/hooks/import-guard.py` on every `*.nix`:

- Only files under `stdlib/`, `flake.nix`, and the tests listed in
  `modules/hooks/import-guard-tests.txt` may name `stdlib/` by path.
- A file under `tools/` or `presets/` may name paths only inside its own
  tree. Tests beside a leaf are exempt.
- The list has no wildcards. A new test that imports `stdlib/` by path adds
  its own line, in order.

## Docs

The site is Vite + React + Spectrum in `docs/`, content in
`docs/content/*.md`, imported with `?raw`. New top-level topics are imported in
`docs/src/sections.ts`.

```sh
docs-dev     # http://localhost:5173
docs-build   # docs/dist
```

Keep `docs/content/stdlib.md` field tables in sync with the code. The README
is marketing - do not mirror the docs into it.

## Toolchain catalog

```sh
refresh-toolchain-latest
```

Fetches endoflife.date into `modules/languages/catalog.json` and
`includes/toolchain-latest.yml`. Bump `devenv` deliberately: update
`devenv.yaml`/lock, `require_version`, the CLI install pin, and
`stdlib/devenv-supported.nix` when the language/service snapshot changes.

## Pins and update

```sh
update                    # rewrite in-tree pins + hashes
devenv update git-hooks   # lock only
# devenv update nixpkgs   # only when intended
refresh-toolchain-latest  # endoflife catalog
```

Non-Nix tools: `devenv tasks run non-nix:add -- ...`, or edit
`modules/non-nix/catalog.toml` with the required one-line comment. See
`devenv-non-nix-catalog`.

Vendored agent skills: `skills add ... -a cursor -y` from the repo root, then
list the source in `.agents/skills/README.md`.

## Commits, tags, releases

- Conventional Commits (`feat:`, `fix:`, `docs:`, `ci:`, `test:`, `chore:`).
- `!` before the colon or a `BREAKING CHANGE:` footer -> major release.
- semantic-release runs on push to `master`/`main` after integration tests,
  unless `RELEASE_HOLD` is `true`. While held, no tag, no release, no
  `stdlib/version.nix` rewrite.
- `stdlib/version.nix` holds `version`; `apiVersion` is its major component.
- A `prek` hook runs pre-commit + commit-msg; `hooks/reference-transaction`
  runs the suite on tag creation. `DEVENV_SKIP_TAG_TESTS=1` bypasses it.

## Specs and product locks

- Wiki = human-facing product lock (PRDs).
- `openspec/specs/` = OpenSpec living specs (brownfield).
- `specs/` + `.specify/memory/constitution.md` = Spec Kit feature specs
  (stricter gates).
- Keep them aligned. Do not paste Wiki prose into spec context.

Work one feature per worktree/branch; stack related PRs with `gh stack`.

## PR checklist

- [ ] Scope is one topic; commit subject passes commitlint.
- [ ] `test-devenv-unit` green; integration if workflows changed.
- [ ] Goldens updated for API/surface changes.
- [ ] Docs updated for user-facing options.
- [ ] Import guard passes.
- [ ] Generated files regenerated, not hand-edited.
- [ ] No language enables in the publisher `devenv.nix`.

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

`devenv-authoring` (entities + tests), `devenv-ci` (workflows),
`devenv-non-nix-catalog` (catalog pins), `devenv-troubleshooting`.
