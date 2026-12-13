# The Copier template

What `devenv-stdlib/devenv-stdlib-template` renders (commit `f4df0e1` here) and
which inputs it wires. Details behind `devenv-setup`; for work after the first
shell see `devenv-shell`.

The template writes `.copier-answers.yml`, `devenv.yaml`, `devenv.nix`,
`devenv.local.nix`, `flake.nix`, `.gitignore`, `.proselintrc.json`,
`commitlint.config.mjs`, `AGENTS.md`, `README.md`, `.github/workflows/ci.yml`
and the starter presets `presets/starter/{baseline,ci,languages,quality}.nix`,
plus `presets/README.md` and `tools/README.md`.

- The answer `stdlib_ref` should be a full commit SHA until release tags
  exist (the rendered `devenv.yaml` says so in a comment).
- `devenv.nix` is `{ inputs, ... }:` with `devenv.latestVersion`, then
  `imports = [ (inputs.devenv-stdlib.lib.devenv.load {
  presets = [ ./presets ]; tools = [ ./tools ]; }) ];` (add
  `skills = [ ./skills ];` once skills are declared).
- `devenv.yaml` pins `devenv-stdlib` by ref, sets
  `nixpkgs.follows: devenv-stdlib/nixpkgs`, the devenv modules at the release
  tag, and leaves `git-hooks`, `treefmt-nix`, `rust-overlay` (Rust only) and
  `nix-log` unpinned; `require_version: true`. `nix-log` is the private
  backend for `stdlib.log` - optional, never read it directly.
- The starter quality preset enables actionlint, check-added-large-files,
  check-case-conflicts, check-json, check-merge-conflicts, check-toml,
  commitlint, deadnix, end-of-file-fixer, gitleaks, lychee, nixf-diagnose,
  nixfmt, proselint, shellcheck, shfmt, statix, taplo, taplo-lint,
  trim-trailing-whitespace, typos and yamlfmt. The languages preset adds for
  Rust: `supported`, `debtmap`, `lint.rustfmt`, `lint.clippy`. The CI preset
  adds the language matrix and the advisories workflow.

Its `AGENTS.md` "Agent skills" paragraph is stale: template defects are
tracked in the template's own repository.
