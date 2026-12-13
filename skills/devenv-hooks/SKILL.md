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
`yamlfmt`, `typos`, `vale`, `harper`, `actionlint`, `taplo`, `commitlint`,
`gitleaks`, `proselint`, `lychee`, `check-json`, `check-toml`, `taplo-lint`,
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

There is one `treefmt` git hook for every treefmt-backed check, plus the
residual prek hooks. "Why did linter X not run" for `typos`, `statix`,
`deadnix`, `nixfmt`, `nixf-diagnose`, `yamlfmt`, `shfmt`, `shellcheck`,
`actionlint` or `rustfmt` is a treefmt question, not a missing hook. Details
and the starter hook inventory: `references/hooks-in-practice.md`.

Two open formatter issues at the pin: treefmt's rustfmt can be an older
nixpkgs build than the shell's (format with `cargo fmt`, or set
`treefmt.config.programs.rustfmt.package`), and yamlfmt rewrites Copier's
`.copier-answers.yml` (exclude it in `treefmt.config.settings.global.excludes`).
Both are in `../devenv-troubleshooting/references/known-issues.md`.

## Before you trust a rewritten file

A formatter hook can rewrite a file in place and then fail because it changed
it. `typos` is the dangerous one: it runs in write mode, so a valid identifier
it takes for a misspelling is silently replaced. After a hook rewrites
anything, read the diff before staging. Never "stage what the formatter
changed and commit again" blindly.

```sh
git diff                 # what did the hook change?
git status -sb           # hooks and shell entries leave files behind
```

The full rule, including `typos.toml`, is in
`references/hooks-in-practice.md`. Known framework issues that need a
workaround live in `../devenv-troubleshooting/references/known-issues.md`.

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

## Bundled resources

- `references/hooks-in-practice.md` - generated config and prek shims, the
  starter hook inventory, typos/proselint traps, commitlint and debtmap
  commands, what hooks ignore, signed commits.

## Related skills

`devenv-ci` (remote checks), `devenv-policy-waivers` (which obligations these
hooks provide), `devenv-authoring` (add a catalog linter upstream),
`devenv-maintainer` (import guard and repo rules), `devenv-troubleshooting`
(known issues and their workarounds).
