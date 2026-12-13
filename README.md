# devenv-skills

Agent skills for [devenv-stdlib](https://github.com/devenv-stdlib/devenv-stdlib): a
[devenv](https://devenv.sh/) toolchain that pins compilers, hooks, frameworks,
presets and tools to one flake revision so a monorepo stops drifting between
laptops.

These skills teach an agent to **customize a development environment for its
user** - interview them, plan the change, edit `devenv.nix` / `devenv.local.nix`
/ `presets/` / `tools/`, and validate the result - and to **extend
devenv-stdlib itself** with new tools, presets, categories, policies and
obligations, tests included.

## Skills

| Skill | Use it when |
| --- | --- |
| `devenv-interview` | The user wants their dev environment set up, reshaped or personalized and has not spelled out every option. Interviews first, then edits. |
| `devenv-setup` | A repo needs the devenv-stdlib pin and the `lib.devenv.load` call wired in from scratch. |
| `devenv-shell` | Day-to-day work inside a project shell: the banner, timings, option and input overrides, generated files, the managed `.gitignore`, moving the pin. |
| `devenv-languages` | Enabling or tuning a language toolchain (Python, Rust, Go, JS/TS, ...), its linters, type checkers and version policy. |
| `devenv-authoring` | Writing a custom tool, preset, category overlay, policy, obligation provider or linter catalog entry - and testing it with nix-unit / BATS. |
| `devenv-policy-waivers` | An obligation is open, or a project needs `providedBy` / `waiver` / category policy modes. |
| `devenv-ci` | Wiring GitHub Actions presets, the language matrix, anti-slop, Aletheore, PR metrics or advisories. |
| `devenv-hooks` | Git hooks, formatters, linters, secrets scanning, commitlint, tag guards, treefmt / prek. |
| `devenv-non-nix-catalog` | Adding a tool that is not in nixpkgs to `catalog.toml` / `catalog.local.toml`. |
| `devenv-troubleshooting` | Evaluation fails, a category cardinality is violated, an overlay collides, or a tool silently stays inert. |
| `devenv-migrate` | Moving a hand-rolled `devenv.nix` / devenv 1.x setup onto devenv-stdlib with parity. |
| `devenv-maintainer` | Changing the devenv-stdlib package itself: modules, docs, tests, releases. |

## Install

Skills follow the `skills/<name>/SKILL.md` layout, so any skills CLI that
understands that convention can install them:

```sh
npx skills add devenv-stdlib/devenv-skills --skill devenv-interview -a opencode
# or a whole set
npx skills add devenv-stdlib/devenv-skills --skill '*' -a claude-code
```

For a local checkout, pass the path instead of `owner/repo`:

```sh
npx skills add /path/to/devenv-skills --skill devenv-authoring -a codex
```

Each skill folder is self-contained. `references/` and `scripts/` next to a
`SKILL.md` are copied together with it.

## Ground truth

These skills target the devenv-stdlib public surface:

- `inputs.devenv-stdlib.lib.devenv.load { presets = [...]; tools = [...]; categories = ...; }`
- `inputs.devenv-stdlib.lib.mkTool`
- `inputs.devenv-stdlib.lib.version` / `apiVersion`

The pin ships with `devenvModules` from devenv v2.4.0 (`stdlib/devenv-supported.nix`).
Hosts are Ubuntu 24.04 / 26.04 LTS on x86_64 or aarch64.

When the pin moves, check `docs/content/stdlib.md` in devenv-stdlib for the
current field tables before trusting a reference file here.

## Validate this repo

```sh
python3 scripts/check-skills.py
```

It checks every `SKILL.md` frontmatter, the folder layout, and that local
references resolve.

## License

MIT - see [LICENSE](LICENSE).
