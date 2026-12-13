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

## Worktrees

Work in a separate worktree, not the main checkout: several agents can share
it. This repository uses `lane`:

```sh
lane new <name>    # branch + worktree under .lane/trees/<name>; prints the path
lane merge         # land locally
lane push          # push for a pull request
```

Never edit, stage or stash in the main checkout, and never signal a process you
did not start.

The hooks directory is shared by all worktrees: the prek shims carry an
absolute `--config` path to whichever worktree entered its devenv shell last,
so a commit from another worktree can run that worktree's hooks. Commit from
inside your own worktree's shell (`devenv shell -- git commit -F <file>`), then
prove it with
`devenv shell -- prek run --from-ref origin/main --to-ref HEAD`. See
`../devenv-troubleshooting/references/known-issues.md`.

## Daily loop

```sh
devenv shell
# edit modules/, stdlib/, docs/content/, presets/, tools/, tests/
devenv test                  # enterTest + BATS
test-devenv                  # unit then integration
test-devenv-unit             # nix-unit + BATS
test-devenv-integration      # nixosTest, actionlint, act
devenv update git-hooks      # refresh only the git-hooks lock input
```

Do not edit `.devenv/` or other generated files.

The preset suite prints an `Unused available categories` warning (for
example `lang.rust.linters`); it is known noise, not a failure.

## Module layout

`modules/` is topical: `devenv`, `hooks/`, `languages/`, `ides/`, `debtmap/`,
`openspec/`, `speckit/`, `packages/`, `update/`, `test/`, `lib/`.
`modules/devenv.nix` is the barrel imported by `devenv.yaml`.

Split a module when it mixes concerns, grows past ~100 lines, or duplicates a
pattern in the same directory. Obvious cuts land in the same change; large
ambiguous moves need a proposed tree first.

## Changing a tool's meaning

Retargeting one tool touched eleven files in practice: the tool leaf, its
preset, the cheat sheet under `cheats/`, `docs/content/languages.md`,
`docs/content/tools.md`, the option description in
`presets/<lang>/supported.nix`, a comment in
`stdlib/private/versions-matrix.nix`, `devenv.local.nix.example`,
`modules/languages/default.nix` and the two test files beside the leaves.
Grep the whole tree for the old meaning and expect unrelated hits (installed
skills, other language areas). The surface golden stays unchanged when no
option, task or script name moves.

When a tool's `project` payload needs tasks, guard them with
`lib.optionals (options ? tasks)` - `mkIf` does not suppress "option does not
exist" in test fixtures. `enterShell` is declared in the shared fixtures, so a
tool may set it and a preset test can assert on it with `lib.hasInfix`.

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
nix-unit -I nixpkgs=flake:nixpkgs -I "devenv4monorepo=$PWD" <leaf>/tests/unit/default.nix
devenv tasks run nix-unit:test   # every discovered suite + the main suite
test-devenv-unit
test-devenv-integration
build-act-image
```

Quote the `-I` argument: a path with a space breaks the unquoted form. To run
one suite without entering a devenv shell (which rewrites the shared hook
shims), use `nix shell` with the pinned nixpkgs revision and pass the nixpkgs
source path and `$PWD` as `-I` arguments.

`nix-unit:test` writes JUnit XML under `junit/` (gitignored). The contributing
guide also names `test-devenv`, `test-devenv-unit`, `test-devenv-integration`
and `bats -r --jobs 1 tests`.

`tests/tag-hook.bats` hangs with `tag.gpgsign = true`: run it with
`GIT_CONFIG_GLOBAL=/dev/null bats tests/tag-hook.bats`. See
`../devenv-troubleshooting/references/known-issues.md`.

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

The framework lints prose harder than a consumer does: harper with
`.harper-dictionary.txt` (append the new term in order), vale, proselint,
lychee and typos. Documentation prose is written as long single lines. A new
technical term can need a dictionary line.

A fresh worktree may report `.github/workflows/test.yml` and
`.github/workflows/advisories.yml` as stale; do not regenerate them in a change
that did not touch the matrix or advisories (see
`../devenv-troubleshooting/references/known-issues.md`).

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

## Related skills

`devenv-authoring` (entities + tests), `devenv-ci` (workflows),
`devenv-non-nix-catalog` (catalog pins), `devenv-troubleshooting`.
