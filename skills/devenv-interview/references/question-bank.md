# Question bank

Ask only what the repo and earlier answers did not already settle. Each
question lists options and the default to recommend.

## Round A - shape

**A1. What is this repo?**
- Single app / service
- Monorepo with several devenv roots
- Library / package
- Infra or ops repo
- Default: infer from directory layout (`apps/`, `services/`, `packages/`,
  `flake.nix`, `devenv.nix`). State your guess and ask for a correction.

**A2. Which languages are actually developed here?**
Offer the ones found by manifest files first, then the rest of the supported
list. Multiple allowed. Default: only languages with source files present.
- Python, Rust, Go, JavaScript, TypeScript, Shell, Nix, C/C++, Java, Kotlin,
  Ruby, PHP, Elixir, Haskell, OCaml, Zig, Swift, Dart, Scala, Lua, R, Julia,
  ...
- All devenv ids are supported: `stdlib/devenv-supported.nix` lists the full
  set (58 languages, 42 services at pin time).

**A3. Which local services does development need?**
Postgres, Redis, MySQL, MongoDB, Kafka, RabbitMQ, MinIO, Mailpit, Keycloak,
Temporal, Vault, Wiremock, ...
- Default: none. Only suggest a service when a compose file, `.env`, config
  or README mentions it.

**A4. Is this a shared team setup or your personal one?**
- Team baseline (commit it)
- Personal (untracked `devenv.local.nix`)
- Both: team baseline committed, personal overrides local
- Default: both.

## Round B - quality

**B1. Formatting?**
- Format everything on commit (treefmt via prek) - recommended
- Format only changed files manually
- No formatter
Default: on commit.

**B2. Which linters for each language?**
- Python: ruff (format + lint + import sort + upgrade) - recommended
- Python type checker: pyright (default) or ty
- Rust: rustfmt + clippy - recommended
- Go: gofmt + golangci-lint - recommended
- JS/TS: prettier (format) + biome (lint) + tsc (types) - recommended
- Shell: shellcheck + shfmt
- Nix: nixfmt + statix + deadnix + nixf-diagnose
Default: the framework preset for each enabled language.

**B3. Tests?**
- Language test runner only (pytest, cargo test, go test, vitest, ...)
- BATS for shell scripts
- nix-unit for Nix library code
- All applicable
Default: language runner + BATS if the repo has shell scripts.

**B4. Commit hygiene?**
- commitlint (Conventional Commits) - recommended
- Secrets scan (gitleaks) - recommended
- Hygiene hooks (trailing whitespace, EOF newline, large files, case
  conflicts, merge conflicts) - recommended
- Tag guard
Default: all recommended ones.

**B5. CI?**
- GitHub Actions language matrix - recommended for monorepos
- Anti-slop PR quality workflow
- Aletheore PR review
- PR metrics
- Dependency advisories (osv-scanner)
Default: language matrix + advisories; the others are opt-in.

## Round C - shell experience

**C1. Shell prompt?** zero-or-one node `shell.prompt`.
- starship - recommended
- oh-my-posh
- keep my own
Default: keep the user's own unless they ask.

**C2. Shell history / navigation?**
- atuin (history)
- zoxide (smart cd)
- fzf
Default: none unless asked.

**C3. Terminal and multiplexer?** `terminal` is exactly-one.
- terminal provider: alacritty, ghostty, kitty, wezterm, ...
- multiplexer: tmux, zellij
Default: infer from `$TERM` / existing dotfiles; do not install a terminal
unasked.

**C4. Editor / IDE?**
- VS Code / Cursor extensions
- devcontainer
- JetBrains? (not managed here)
Default: devcontainer only if the repo has `.devcontainer/`.

**C5. AI harness?** `harness` is exactly-one.
- opencode
- claude-code
- codex
Default: infer from existing config dirs (`.opencode/`, `.claude/`,
`.codex/`); otherwise ask.

**C6. Local AI gateway?** `ai-gateways` zero-or-one (both leaves shelved).
- 9router
- litellm
- none
Default: none.

## Round D - extras

**D1. Profilers / debuggers?**
- CPU: samply, py-spy, cargo-flamegraph, pprof
- Memory: valgrind, cargo-valgrind
Default: none.

**D2. Database / HTTP clients?**
- psql, redis-cli, mongosh, kcat, httpie / curl / grpcurl
Default: only for enabled services.

**D3. Docs tooling?**
- docs site preset, lychee link checker, prose lint
Default: only if `docs/` exists.

**D4. Release tooling?**
- git-cliff or cocogitto (changelog), semantic-release
Default: none for consumers; the devenv-stdlib publisher uses
semantic-release.

**D5. Tools that are not in nixpkgs?**
- catalog entry (shipped) or `catalog.local.toml` (team)
Default: none.

**D6. Anything to waive?**
- `docs.link-check` when there is no docs site / network is flaky
- Language obligations for a language you enable but do not lint yet
Default: nothing; prefer enabling a provider over a waiver.

## Round E - constraints

- Host: Ubuntu 24.04 or 26.04, x86_64 or aarch64 (supported). Warn otherwise.
- direnv available? `.envrc` committed?
- Air-gapped / offline? Then avoid presets that fetch at runtime.
- Version pins for languages (`supported.<lang>.min/max/unsupported`)?
- Disk budget (build caches)?
- Anything that must NOT change?

## Tone

- One round at a time. Stop and wait for answers.
- If the user says "just pick", pick the recommended options and move on.
- Summarize answers back before planning: "So: Python + Postgres, ruff +
  pyright, GitHub Actions matrix, starship, opencode. Right?"
