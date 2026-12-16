---
name: devenv-hooks
description: Configure git hooks, formatters, linters, secrets scanning and commit checks in a devenv-stdlib repo - the linters.* catalog, treefmt, prek, custom pre-commit hooks, commitlint, tag guards and SOPS/agenix/dotenv secrets. Use when asked to "add a formatter/linter", "set up pre-commit", "scan for secrets", or when hooks do not run.
---

# Hooks, formatters, linters, secrets

Two backends, one switch surface:

| Backend | Runs through | Examples |
| --- | --- | --- |
| `treefmt` | devenv's treefmt integration | nixfmt, statix, deadnix, shellcheck, shfmt, yamlfmt, typos, actionlint, taplo |
| `prek` | git-hooks / prek residual hooks | commitlint, gitleaks, proselint, lychee, check-json/toml, hygiene fixers |

Language formatters (ruff, rustfmt, prettier, gofmt) come from language tool
leaves, not this catalog, and also land on treefmt when the language is on.

## The linter catalog

```nix
linters.nixfmt.enable = true;
linters.statix.enable = true;
linters.deadnix.enable = true;
linters.shellcheck.enable = true;
linters.shfmt.enable = true;
linters.gitleaks.enable = true;
linters.commitlint.enable = true;
```

Catalog names at the 2.4.0 pin:

`nixfmt`, `statix`, `deadnix`, `nixf-diagnose`, `shellcheck`, `shfmt`,
`yamlfmt`, `typos`, `actionlint`, `taplo`, `commitlint`, `gitleaks`,
`proselint`, `lychee`, `check-json`, `check-toml`, `taplo-lint`,
`trim-trailing-whitespace`, `end-of-file-fixer`, `check-added-large-files`,
`check-case-conflicts`, `check-merge-conflicts`.

Enable the ones that provide the obligations you need - see
`devenv-policy-waivers`. The starter quality composition is
`examples/starter-presets/starter/quality.nix`.

Off by default and worth knowing: `shfmt` (shell formatting), `lychee` (link
check, needs network), and language-gated `biome` / `tsc` presets.

## treefmt and prek

```sh
treefmt                     # format / fix
treefmt --ci --verbose      # check mode: fail on change
prek run --all-files        # treefmt + residual hooks
prek run --files foo.py     # one set of files
```

- devenv generates `.pre-commit-config.yaml`; **do not hand-edit it**.
- Hooks install on `devenv shell` entry.
- `git commit` runs pre-commit + commitlint; `git tag` is guarded by
  `hooks/reference-transaction` (installed on shell entry).
- `DEVENV_SKIP_TAG_TESTS=1 git tag ...` bypasses the tag guard. Use sparingly.

## Custom hook

```nix
{
  git-hooks.hooks.my-check = {
    enable = true;
    name = "my-check";
    entry = "${pkgs.my-tool}/bin/my-tool check";
    files = "\\.(py|ts)$";
    excludes = [ "^vendor/" ];
    # stages = [ "pre-commit" ];   # default
    # pass_filenames = true;       # default
  };
}
```

Prefer a `linters.*` catalog entry (upstream) for a cross-cutting check.
Use a custom hook for repo-specific rules.

## Secrets

- Scan: `linters.gitleaks.enable = true;` (staged diff).
- Inject: devenv `env` with `secretEnv` names, never literal values:

```nix
{
  env.SECRET_ENV_NAMES = [ "DATABASE_URL" ];  # shape depends on the module
  # or read from a file outside the store:
  # env.DATABASE_URL = config.env.DATABASE_URL or "";
}
```

- SOPS: `sops.secrets.<name>.sopsFile = ./secrets.yaml;`
- agenix: `age.secrets.<name>.file = ./secret.age;`
- dotenv: `dotenv.enable = true;` with a gitignored `.env`.
- Never put a secret value in Nix. It lands in the world-readable Nix store.

Check `.gitignore` covers `.env`, `*.age`, decrypted files, and
`devenv.local.nix` when personal.

## Commit conventions

- `linters.commitlint.enable = true;` enforces Conventional Commits.
- Subjects: `feat:`, `fix:`, `docs:`, `ci:`, `test:`, `chore:`.
- A `!` before the colon or a `BREAKING CHANGE:` footer marks a breaking
  change (semantic-release majors on it in the publisher repo).

## Hygiene hooks

```nix
linters.trim-trailing-whitespace.enable = true;
linters.end-of-file-fixer.enable = true;
linters.check-added-large-files.enable = true;
linters.check-case-conflicts.enable = true;
linters.check-merge-conflicts.enable = true;
```

They cover the `hygiene.*` obligations.

## Testing hooks

Shell hooks deserve BATS (see the testing reference bundled with `devenv-authoring`):

```bash
#!/usr/bin/env bats
bats_require_minimum_version 1.5.0

setup() {
  REPO_DIR="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
  # shellcheck disable=SC1091
  source "$REPO_DIR/includes/shell/example.sh"
}

@test "example_env sets the default" {
  example_env
  [ "$EXAMPLE_ENV" = "default" ]
}
```

```sh
bats tests/shell/example.bats
bats -r --jobs "$(nproc)" tests
test-devenv-unit
```

Nix hooks can be tested with nix-unit by evaluating the module and inspecting
`config.git-hooks.hooks` (see `devenv-authoring`).

## Debugging

```sh
prek run --all-files --verbose
treefmt --ci --verbose
git commit --no-verify        # last resort, not a habit
devenv shell -- true          # re-install hooks
ls .git/hooks/
```

- Hook not running: re-enter the shell; check `.git/hooks` and
  `git-hooks.hooks.<name>.enable`.
- Formatter changes files in CI: run `treefmt` locally and commit.
- Secret flagged: rotate it, remove from history, then re-run.
- Tag blocked: the suite failed at tag time; fix the suite or use the
  documented bypass.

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

`devenv-ci` (remote checks), `devenv-policy-waivers` (which obligations these
hooks provide), `devenv-authoring` (add a catalog linter upstream),
`devenv-maintainer` (import guard and repo rules).
