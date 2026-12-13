# Known issues at the 2.4.0 pin

Framework issues seen at commit `d463871` (devenv-stdlib, devenv 2.4.0), with
the workaround and a way to tell they are fixed. Template issues are marked
with the template commit (`f4df0e1`). Keep this list short: delete an entry
once its "fixed when" check passes.

## A commit ran another worktree's hooks

- **Symptom:** a commit in one worktree fails on hooks, or reformats files,
  according to a configuration from a different worktree.
- **Cause:** the hooks directory is shared by all worktrees, and the prek
  shims carry an absolute `--config` path to whichever worktree entered its
  devenv shell last.
- **Workaround:** commit from inside your own worktree's shell:
  `devenv shell -- git commit -F <file>`. Prove it with
  `devenv shell -- prek run --from-ref origin/main --to-ref HEAD`.
- **Observed at:** `d463871`.
- **Fixed when:** `.git/hooks/pre-commit` no longer contains an absolute path
  into a single worktree (or prek resolves the configuration per worktree),
  and a commit from a second worktree runs its own hooks.

## treefmt's rustfmt is not the shell's rustfmt

- **Symptom:** rustfmt in the treefmt hook formats with an older edition or
  version than `rustfmt` / `cargo fmt` in the shell.
- **Cause:** the rustfmt tool enables `treefmt.config.programs.rustfmt` but
  never sets its `package`, so treefmt-nix's default `pkgs.rustfmt` applies
  even when rust-overlay selects a newer toolchain.
- **Workaround:** set
  `treefmt.config.programs.rustfmt.package = config.languages.rust.toolchain.rustfmt;`
  for a rust-overlay toolchain, or format with `cargo fmt` before committing.
- **Observed at:** `d463871`.
- **Fixed when:** in a shell with a rust-overlay toolchain,
  `rustfmt --version` and the binary named in the generated treefmt
  configuration report the same version.

## Enabling Rust makes the C category available

- **Symptom:** with only Rust on, the banner lists
  `Unused available categories: lang.c, lang.c.linters`, the C gitignore
  template appears, and `stdlib.categories.warnings.strict = true` turns both
  into failed assertions.
- **Cause:** devenv's Rust module enables C tooling with `lib.mkDefault`
  (same pattern from Ruby, Crystal, Clojure, Scala and Gleam), and the
  availability predicate counts any final `languages.<id>.enable = true`.
- **Workaround:** `stdlib.gitignore.languages.c = false;`, and do not turn on
  strict warnings while a language is implied. Keep C on if you actually use
  it.
- **Observed at:** `d463871`.
- **Fixed when:** a Rust-only project no longer lists `lang.c` in the unused
  categories (the planned fix separates a selected language from one another
  language's module enabled).

## The toolchain catalog lacks Rust 1.99 and 1.100

- **Symptom:** `supported.rust.min = "1.99"` or `"1.100.1"` is rejected as an
  unknown version.
- **Cause:** `modules/languages/catalog.json` at this commit stops at 1.98.
- **Workaround:** refresh with `refresh-toolchain-latest` (publisher) or use a
  catalogued version. After a refresh 1.98 is end-of-life, so a patch-less
  `supported.rust.min = "1.98"` is rejected too, and the template default
  `rust_min = "1.98.0"` has to move.
- **Observed at:** `d463871`.
- **Fixed when:** `modules/languages/catalog.json` lists 1.99 and 1.100.

## A fresh worktree reports generated workflows as stale

- **Symptom:** `devenv shell` on a fresh worktree of the main branch reports
  `.github/workflows/test.yml` and `.github/workflows/advisories.yml` as
  stale, with no local change that caused it.
- **Workaround:** do not regenerate them in passing. A change that did not
  touch the matrix or advisories leaves them alone, and mixing them into your
  commit hides the real diff.
- **Observed at:** `d463871`.
- **Fixed when:** a fresh worktree with no local changes prints
  `Generated files: up to date`.

## yamlfmt rewrites the Copier answers file

- **Symptom:** the treefmt hook changes `.copier-answers.yml`, which Copier
  owns, so a fresh render cannot reach a clean `git status`.
- **Cause:** the framework's treefmt global excludes do not list it.
- **Workaround:** `treefmt.config.settings.global.excludes = [ ".copier-answers.yml" ];`
  (`**/.copier-answers*.yml` for nested files; treefmt globs are
  root-relative).
- **Observed at:** `d463871`.
- **Fixed when:** `.copier-answers.yml` is in the framework's global excludes
  and `treefmt --ci` leaves a rendered answers file untouched.

## The template ships without typos configuration

- **Symptom:** a hook run rewrites a valid identifier in a rendered project.
- **Cause:** the template ships no `typos.toml` while treefmt runs typos in
  write mode.
- **Workaround:** see the typos rule in
  `../../devenv-hooks/references/hooks-in-practice.md`: read the diff, restore
  the file, add the word under `[default.extend-words]`, commit `typos.toml`
  first.
- **Observed at:** template `f4df0e1`.
- **Fixed when:** a fresh render passes `prek run --all-files` without
  rewriting identifiers.

## The first hook run flags template files

- **Symptom:** the scaffold commit predates hook installation (hooks arrive
  with the first shell entry), and the template does not render a
  formatter-clean project, so the first hook run fails on template files.
- **Workaround:** treat the first hook run as a formatting commit of its own,
  and review what it changed before committing it.
- **Observed at:** template `f4df0e1`.
- **Fixed when:** a fresh render passes `prek run --all-files` unchanged.

## The template's AGENTS.md describes an old skills flow

- **Symptom:** its "Agent skills" paragraph tells the reader to install skills
  with an external skills CLI.
- **Cause:** the framework now has its own skills entity: declarations in
  `skills/`, a pin in `skills.lock.json`, and the `skills:install` /
  `skills:update` tasks.
- **Workaround:** read `docs/content/skills.md` in the pin instead.
- **Observed at:** template `f4df0e1`.
- **Fixed when:** the paragraph names the framework's skills declarations and
  lock.

## `forge` is not a Rust compiler

- **Symptom:** `supported.rust.compilers = [ "forge" ]` installs a Solidity
  toolkit, or `forge --version` does not look like a Rust tool.
- **Cause:** at this commit `tools/lang/rust/forge.nix` installs nixpkgs
  `foundry`; nixpkgs `forge` is an unrelated package. The preset only applies
  when the list contains `forge`, so it stays inert with the default
  `[ "cargo" ]`.
- **Workaround:** use `cargo` for Rust builds; read a tool leaf's `install`
  and `description` before trusting what its name suggests.
- **Observed at:** `d463871`.
- **Fixed when:** the `forge` tool installs a Rust codegen backend and
  `forge --version` reports a Rust toolchain.
