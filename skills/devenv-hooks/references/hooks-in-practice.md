# Hooks in practice

What the generated hook set actually contains, how to run it by hand, and the
traps that are not visible in the option names. Facts marked as observed were
seen at framework commit `d463871` (devenv 2.4.0); the ones read from the
framework source say where.

## Generated config and shims

`prek` installs the hooks. `.git/hooks/{pre-commit,commit-msg,pre-push}` are
shims that call `prek hook-impl ... --config=<absolute path>/.pre-commit-config.yaml`.

The generated `.pre-commit-config.yaml` is JSON behind a two-line `#` header:
parse it with a YAML loader, not a JSON loader.

## The starter hook inventory

With the template's starter composition (quality + languages + CI) the
generated configuration has these hooks (observed at `d463871`):

| Hook | Notes |
| --- | --- |
| `treefmt` | `--ci --verbose`, all files. One hook for every treefmt formatter. |
| `check-added-large-files`, `check-case-conflicts`, `check-json`, `check-merge-conflicts`, `check-toml` | hygiene and data checks |
| `clippy` | Rust only |
| `commitlint` | stage `commit-msg` |
| `debtmap` | when a language debtmap preset is on |
| `end-of-file-fixer`, `trim-trailing-whitespace` | skip `devenv.lock` |
| `gitleaks` | `gitleaks protect --staged --redact` |
| `lychee` | Markdown and HTML, through the retry wrapper |
| `proselint` | `md`, `rst`, `txt` |
| `taplo-lint` | TOML |

There is **no separate hook** for `typos`, `statix`, `deadnix`, `nixfmt`,
`nixf-diagnose`, `yamlfmt`, `shfmt`, `shellcheck`, `actionlint` or `rustfmt`:
they run as treefmt formatters. When one of them misbehaves, inspect the
treefmt configuration, not the prek hook list.

## treefmt writes, then fails

The treefmt hook runs in check mode, but treefmt formats files in place and
`--fail-on-change` only turns the change into an error. A hook run can
therefore leave a modified working tree.

`typos` is the dangerous formatter: it runs in write mode
(`typos --force-exclude --write-changes` over every file), and a project may
ship no typos configuration. A valid identifier that typos takes for a
misspelling is rewritten in place - a crate name inside a Markdown document
became an English word in eight places, code spans included. The hook then
fails because files changed, and "stage what the formatter changed and commit
again" would commit the corruption.

Rule:

1. After a hook rewrites a file, read the diff before staging anything.
2. If typos changed a valid word, restore the file and list the word in
   `typos.toml` at the repository root:

   ```toml
   [default.extend-words]
   myword = "myword"
   ```

   typos discovers that file by itself.
3. Check new vocabulary ahead of time with typos in report mode (the same
   command without `--write-changes`).
4. Commit `typos.toml` before the first file that needs it.

## Running hooks by hand

From the repository root, inside the project shell (`prek` is on PATH only
there):

```sh
devenv shell -- prek run --files <paths>          # works on untracked files
devenv shell -- prek run --from-ref <base> --to-ref HEAD   # a commit range
devenv shell -- prek run --all-files              # everything
```

Keep a copy or a checksum of an uncommitted document before a hook run and
compare it afterwards.

To rehearse planned commits, use a throwaway clone: clone, copy the new files
in, enter the clone's own project shell, run `prek run --files`, commit, and
compare checksums. Hook rejections and rewrites show up before they touch the
real checkout.

## proselint

The rule `misc.phrasal_adjectives.ly` rejects a word ending in `ly` followed
by a hyphen. A hyphenated toolchain name such as `nightly-<date>` trips it, and
backticks do not exempt it. Reword it ("the nightly build of <date>").

The rule `typography.diacritical_marks` rejects the English word "resume" in
any role (noun or verb, capitalized or not) and asks for the accented noun; a
heading such as "Resume protocol" fails the commit. Words that pass: continue,
continuation, restart, pick up, resumption.

The template's `.proselintrc.json` turns off only the curly-quotes and
ellipsis typography checks.

## lychee

lychee fetches every external link of a committed Markdown or HTML file at
commit time, through a retry wrapper. Few external links mean few
network-dependent commits.

## commitlint

Commitlint uses `@commitlint/config-conventional` through
`commitlint.config.mjs`. Write the message to a file and commit with
`git commit -F <file>`.

The hook's own commitlint binary (its store path is in the generated hook
configuration) runs standalone from the repository root:

```sh
commitlint --edit <file>                        # silent, exit 0 when valid
commitlint --from <base> --to <tip> --verbose   # check a range
```

## clippy

The clippy hook runs `cargo clippy` without `-D warnings` and without file
names. Lint levels that must stop a commit belong in `Cargo.toml` `[lints]`
and `clippy.toml`.

## debtmap

debtmap reads the generated `.debtmap.toml` (written from `debtmap.*`
options - edit the options, not the file). Defaults at `d463871`:

| Setting | Value |
| --- | --- |
| complexity threshold | 10 |
| duplication threshold | 50 |
| max file length | 500 |
| max function length | 50 |
| god object | per language: Rust 15 fields / 25 methods, Python 20/20, JavaScript 15/10, Go 20/15 |

Ignore patterns include `tests/**/*`, `**/fixtures/**`, `**/mocks/**`,
`benches/**`, `target/**`, `**/test_*.rs`, `**/*_test.rs` and
`**/*_tests.rs`. The hook entry is `debtmap analyze . --no-tui --quiet` on
Rust changes. An inline `#[cfg(test)]` module counts toward its file's
length; a sibling `<module>_tests.rs` does not.

## yamlfmt and the Copier answers file

treefmt's yamlfmt rewrites `.copier-answers.yml`, which Copier owns. Consumer
workaround:

```nix
treefmt.config.settings.global.excludes = [ ".copier-answers.yml" ];
```

treefmt 2.6.0 globs are root-relative: a bare name matches the root file only;
`**/.copier-answers*.yml` also matches nested answers files (reported). This is
a known issue - see `../../devenv-troubleshooting/references/known-issues.md`.

## What hooks ignore

The framework's global excludes and `git-hooks.excludes` cover installed
skills (`.agents/skills/`, `.cursor/skills/`), agent integration and Spec Kit
scaffold directories, and `stdlib/gitignore/templates/`, so installed skills
are not linted. The end-of-file and trailing-whitespace hooks exclude
`devenv.lock`.

To keep hooks off a directory of verbatim source material, set both layers -
`git-hooks.excludes` is a list of regular expressions, treefmt takes globs:

```nix
git-hooks.excludes = [ "^docs/source/" ];
treefmt.config.settings.global.excludes = [ "docs/source/*" ];
```

With both, a verbatim file under that directory goes through hooks and commits
byte-identical.

## Signed commits

Signed commits (`commit.gpgsign = true`) work with the hooks unchanged.

## nixfmt list style

nixfmt writes a list with more than one element one element per line. Write it
that way from the start and the treefmt hook will not rewrite the file.
