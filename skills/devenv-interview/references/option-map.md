# Answer -> option map

Use this to translate interview answers into edits. **Verify a leaf exists in
the pin before promising it**: the category tree registers names that may not
have a shipped tool module yet (`stdlib/categories.nix` says "A name in the
tree is not a tool module"). Known shipped leaves at the 2.4.0 pin are listed
at the bottom.

## Where the edit goes

| Kind of preference | File |
| --- | --- |
| Team baseline every developer needs | `devenv.nix` |
| Per-project language / service enables (committed in consumers) | `devenv.local.nix` |
| Personal taste (prompt, profilers, extra packages) | untracked `devenv.local.nix` or a `*.local.nix` import |
| Custom tool / preset / category / policy | `tools/`, `presets/`, `categories.nix` (see `devenv-authoring`) |
| Pin and inputs | `devenv.yaml` |
| CI workflows | `presets/ci/...` + generated `.github/workflows/*.yml` |

## Wiring

| Answer | Edit |
| --- | --- |
| devenv-stdlib not pinned | `devenv.yaml`: `inputs.devenv-stdlib.url = "github:devenv-stdlib/devenv-stdlib/<tag-or-sha>";` plus `nixpkgs.follows = "devenv-stdlib/nixpkgs";` |
| Pin present, not loaded | `devenv.nix`: `imports = [ (inputs.devenv-stdlib.lib.devenv.load { presets = [ ./presets ]; tools = [ ./tools ]; }) ];` |
| Custom categories | add `categories = ./categories.nix;` (Form A tree or Form B `{ tree, policies }`) |
| More devenv language ids than the snapshot | add `devenvModules = inputs.devenv;` to the load call |
| Consumer needs the modules pin | `devenv.yaml`: `devenv: { url: "github:cachix/devenv/v2.4.0?dir=src/modules"; }` |

## Languages

| Answer | Edit |
| --- | --- |
| Language present | `languages.<id>.enable = true;` |
| Pin a version | `languages.<id>.version = "...";` plus `supported.<id>.min` / `.max` / `.unsupported` |
| Language has framework presets | enable the thin presets: `presets.<lang>.lint.<tool>.enable = true;` |
| Language catalog exists but policy is off | `stdlib.categories.policies.<id>.mode = "on";` (or `"off"` to force off) |
| Shared JS/TS tool | `presets.javascript.lint.*` inherits when either language is available (`javascript-or-typescript` policy) |
| Service needed | `services.<id>.enable = true;` |
| Process (app, worker, watcher) | `processes.<name>.exec = "...";` |

## Quality

| Answer | Edit |
| --- | --- |
| Nix formatting/linting | `linters.nixfmt.enable = true; linters.statix.enable = true; linters.deadnix.enable = true; linters.nixf-diagnose.enable = true;` |
| Shell format/lint | `linters.shellcheck.enable = true; linters.shfmt.enable = true;` |
| YAML / TOML / JSON | `linters.yamlfmt.enable = true; linters.taplo.enable = true; linters.check-json.enable = true; linters.check-toml.enable = true;` |
| Typos / prose | `linters.typos.enable = true; linters.proselint.enable = true;` |
| Actions lint | `linters.actionlint.enable = true;` |
| Commit messages | `linters.commitlint.enable = true;` |
| Secrets | `linters.gitleaks.enable = true;` |
| Link check | `linters.lychee.enable = true;` (needs network) |
| Hygiene | `linters.trim-trailing-whitespace.enable`, `end-of-file-fixer`, `check-added-large-files`, `check-case-conflicts`, `check-merge-conflicts` |
| One-shot full quality set | copy `examples/starter-presets/starter/` to `presets/starter/` and `presets.starter.quality.enable = true;` |
| Custom hook | `git-hooks.hooks.<name> = { enable = true; ... };` (see `devenv-hooks`) |

## Shell experience

| Answer | Edit |
| --- | --- |
| Prompt | `shell.prompt` is a zero-or-one category. Check for a shipped leaf first; otherwise manage the prompt in your dotfiles. |
| Terminal / multiplexer | `terminal` is exactly-one; only enable a shipped leaf. |
| AI harness | `harness` is exactly-one; product modules were not shipped at the 2.4.0 pin (opencode / claude-code / codex are tracked upstream). Do not promise `tools.<harness>.enable` without checking. |
| AI gateway | `ai-gateways` zero-or-one; 9router and litellm are shelved. |
| Profilers | `tools.profilers.cpu.samply.enable`, `py-spy`, `cargo-flamegraph`, `pprof`; `tools.profilers.memory.valgrind`, `cargo-valgrind` |
| Extra CLI | `packages = [ pkgs.<name> ];` or a catalog tool (see `devenv-non-nix-catalog`) |
| Env vars | `env.NAME = "...";` (never a secret value) |
| Shell startup | `enterShell = ''...'';` |
| Named script | `scripts.<name>.exec = ''...'';` |
| Devenv task | `tasks.<name> = { exec = "..."; ... };` |

## CI

| Answer | Edit |
| --- | --- |
| GitHub Actions matrix | `presets.ci.github_actions.language-matrix.enable = true;` then regenerate with `devenv tasks run ci:update-language-matrix` |
| Advisories | `presets.ci.github_actions.advisories.enable = true;` then `devenv tasks run stdlib:update-generated` |
| Anti-slop PR quality | `presets.ci.github_actions.anti-slop.enable = true;` |
| Aletheore review | `presets.ci.github_actions.aletheore.enable = true;` |
| PR metrics | `presets.ci.github_actions.pr-metrics.enable = true;` |

## Policies and obligations

| Answer | Edit |
| --- | --- |
| Obligation covered outside devenv | `stdlib.policy.<family>.<capability>.providedBy = [ "<what and where>" ];` |
| Obligation does not apply | `stdlib.policy.<family>.<capability>.waiver = "<specific reason>";` |
| Force a language policy on/off | `stdlib.categories.policies.<id>.mode = "on" \| "off" \| "auto";` |
| Allow two tools on an exactly-one node | do not - pick one, or switch the node to `any-of` in a category overlay |
| Require a choice on a new exactly-one node | `stdlib.categories.mustPick.languages = [ "python" ];` (after adding the node) |
| Registry completeness | `stdlib.categories.categoryRegistry = { autofill = true; requireCensus = true; };` |
| Silence unused-category warnings | `stdlib.categories.warnings.enable = false;` (prefer fixing usage) |

## Extras

| Answer | Edit |
| --- | --- |
| Devcontainer | `devcontainer.enable = true;` |
| direnv | commit `.envrc` with `use devenv`; `direnv allow` once |
| Non-nixpkgs CLI | `catalog.local.toml` entry or `non-nix:add-local` task |
| Docs site | `docs-dev` / `docs-build` scripts only if the repo has a docs app |
| Build cache | `presets.cache.mr-boxington.enable = true;` |
| Disk cleanup | `presets.cache.build-cleaner.enable = true;` |

## Known shipped tool leaves (2.4.0 pin)

`tools.cache.build-cleaner`, `tools.cache.mr-boxington`,
`tools.lang.go.linters.gofmt`, `tools.lang.go.linters.golangci-lint`,
`tools.lang.javascript.linters.biome`, `tools.lang.javascript.linters.prettier`,
`tools.lang.python.check-python`, `tools.lang.python.debug-statements`,
`tools.lang.python.linters.pyright`, `tools.lang.python.linters.ruff`,
`tools.lang.python.linters.ty`, `tools.lang.python.sort-requirements-txt`,
`tools.lang.rust.linters.clippy`, `tools.lang.rust.linters.rustfmt`,
`tools.lang.typescript.linters.tsc`, `tools.profilers.cpu.cargo-flamegraph`,
`tools.profilers.cpu.pprof`, `tools.profilers.cpu.py-spy`,
`tools.profilers.cpu.samply`, `tools.profilers.memory.cargo-valgrind`,
`tools.profilers.memory.valgrind`, `tools.scanners.aletheore`,
`tools.scanners.osv-scanner`.

When in doubt, list the pin's `tools/` and `presets/` trees before claiming a
leaf exists.
