---
name: devenv-migrate
description: Move a hand-rolled devenv.nix, a devenv 1.x setup, or a non-devenv toolchain onto devenv-stdlib with parity - inventory, map each construct to the stdlib entity, apply, test, and remove the old config. Use when asked to "migrate to devenv-stdlib", "convert my devenv", or "replace this Makefile/nix shell with devenv".
---

# Migrate onto devenv-stdlib

The goal is parity first, cleanup second. Do not lose a working toolchain in
the move.

## Phase 0 - inventory the old setup

Read everything:

- `devenv.nix`, `devenv.yaml`, `devenv.local.nix`
- `shell.nix`, `default.nix`, `flake.nix`
- `Makefile`, `docker-compose.yml`, `.tool-versions`, `.python-version`,
  `.nvmrc`, `rust-toolchain.toml`, `go.mod`
- `.envrc`, `.env`, CI workflows
- `scripts/`, `bin/`, `tools/`

Write a table: every package, language, version, service, env var, script,
task, hook. This is the acceptance checklist.

## Phase 1 - map constructs

| Old | New |
| --- | --- |
| `packages = [ pkgs.foo ]` | Keep in `packages`, or find a shipped tool/preset |
| `languages.python.enable` etc. | Same options via devenv-stdlib |
| language version pins | `languages.<id>.version` + `supported.<id>.min/max` |
| `pre-commit.hooks.<x>` | `linters.<x>.enable` or `git-hooks.hooks.<x>` |
| `scripts.foo` | `scripts.foo` (unchanged) |
| `processes.*` | `processes.*` (unchanged) |
| `services.*` | `services.*` (unchanged) |
| `env.*` | `env.*`; move secrets to SOPS/agenix/dotenv |
| ad-hoc module under `modules/` | A tool or preset under `tools/` / `presets/` (see `devenv-authoring`) |
| `mkShell { buildInputs = ...; }` | `packages = [ ... ]` |
| `shellHook = ''...''` | `enterShell = ''...''` |
| CI install steps | Language matrix preset + generated workflow |

If a tool has no stdlib equivalent, keep it as `packages` first. Port it to a
custom tool only after parity is green.

## Phase 2 - plan

Present the mapping table with three sections:

```markdown
## Kept as-is
## Mapped to stdlib
## Not yet mapped (and why)
```

Ask before dropping anything.

## Phase 3 - apply

1. Pin devenv-stdlib (`devenv-setup`).
2. Add the `lib.devenv.load` import.
3. Move options in small groups, running `devenv shell -- true` after each:
   languages -> linters/presets -> services/processes -> scripts/tasks ->
   hooks -> CI.
4. Keep the old file in place (`devenv.nix.bak` or a branch) until parity.
5. For custom entities, write them under `tools/` and `presets/` with tests.

## Phase 4 - parity

```sh
devenv shell -- true
# run the old and new shells side by side
nix-shell --run 'which python && python --version'
devenv shell -- bash -c 'which python && python --version'
```

Compare:

- every binary from the inventory is on PATH with the expected version;
- env vars exist (names, not secret values);
- scripts/tasks run;
- services start;
- hooks run on a test commit;
- CI passes.

## Phase 5 - remove the old layer

Only after parity:

- delete `shell.nix` / old `default.nix` if no longer used;
- remove duplicated packages now provided by presets;
- delete dead modules;
- update README with the new commands;
- commit with `feat(devenv): migrate to devenv-stdlib`.

## Known traps

- **1.x list form is rejected.** `devenv-stdlib.presets = [ ... ]` must
  become `lib.devenv.load { presets = [...]; }`.
- **A tool file written as a devenv module is rejected** with a conversion
  hint. Return a declaration (`name`, `category`, `install`, ...).
- **No compat shims.** Old `modules/hooks/*.nix`, `modules/ides/*`,
  `modules/languages/serena.nix` paths are not re-exported. Use the new
  preset paths.
- **Do not import the pin under `imports:` with `flake: false`** - that pulls
  the publisher's own `devenv.nix`.
- **Languages stay off in the publisher repo.** Do not migrate your language
  enables into devenv-stdlib's own `devenv.nix`.
- **Secrets copied from `.env` into Nix** end up in the store. Move them to
  `secretEnv` / SOPS / agenix.
- **Two package managers for one tool** (e.g. mise + nixpkgs) - keep one
  source of truth.

## Done

- Parity checklist signed off.
- `devenv shell -- true` and `devenv test` pass.
- Old files removed or explicitly retained with a reason.
- README updated.
- The user knows how to update the pin.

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

`devenv-setup`, `devenv-languages`, `devenv-hooks`, `devenv-ci`,
`devenv-authoring`, `devenv-troubleshooting`.
