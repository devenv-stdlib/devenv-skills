---
name: devenv-interview
description: Interview a user about the development environment they want, turn the answers into a devenv-stdlib plan, and apply it to devenv.nix, devenv.local.nix, presets and tools. Use when someone asks to set up, reshape, modernize or personalize their devenv shell without naming every option, or says things like "configure my dev environment", "make this repo nicer to work in", or "what should my devenv look like".
---

# Interview the user, then build their devenv

A devenv is personal. Two developers on the same repo want different prompts,
different profilers, different AI harnesses. This skill turns a vague wish into
a concrete, validated environment without dumping a hundred options on the user.

**Golden rule: inspect first, ask second, plan third, edit last.** Never modify
`devenv.nix` before the user has seen and approved the plan.

## When to use

- "Set up my dev environment."
- "What should I enable in this repo?"
- "Add the tools I need for Python + Postgres."
- "My devenv has grown messy - clean it up."
- Any request where the desired options are underspecified but the goal
  ("a comfortable shell") is clear.

If the user already named exact options, skip the interview and apply them
directly using `devenv-authoring` or `devenv-languages`.

## Ground rules

1. **Read the repo before asking anything.** Use
   `scripts/inspect-devenv.py` (or read the files yourself): `devenv.nix`,
   `devenv.yaml`, `devenv.local.nix`, `presets/`, `tools/`, `.envrc`, CI
   workflows, `README.md`, and the language manifest files that exist
   (`pyproject.toml`, `Cargo.toml`, `go.mod`, `package.json`, `flake.nix`).
2. **Ask in small rounds.** At most 3-4 questions per round, each with
   suggested answers and a recommendation. Use the harness's question tool when
   one exists; otherwise number the questions in chat.
3. **Recommend, do not interrogate.** Every question has a sensible default
   derived from the repo. The user can always answer "you decide".
4. **Separate shared from personal.** Committed config (team baseline) goes in
   `devenv.nix` or a committed `devenv.local.nix`; personal taste goes in an
   untracked `devenv.local.nix` (or a `*.local.nix` import). Ask which one the
   user wants.
5. **Never put secrets in Nix.** Use `secretEnv` names, SOPS/agenix/dotenv -
   see `devenv-hooks`.
6. **No Nix installed?** Still do the interview and write the files; end with
   the exact bootstrap commands (`setup.sh`, or install Nix + devenv) and say
   validation was deferred.

## Phase 0 - inspect

Copy this script beside the repo or run it directly:

```sh
python3 scripts/inspect-devenv.py --root .
```

It prints a Markdown inventory: devenv files, stdlib pin, enabled languages,
presets/tools directories, hooks, services, scripts/tasks, env variable names,
CI workflows. Read the output, then summarize back to the user in 3-5 lines:
"What I found: Python + Postgres, devenv-stdlib already pinned, no linters yet."

If the repo has no devenv at all, say so and ask whether to start fresh or
migrate an existing setup (then load `devenv-setup` or `devenv-migrate`).

## Phase 1 - interview

Run the rounds in `references/question-bank.md`. Short version:

**Round A - shape of the project**
- Monorepo or single project? How many devenv roots?
- Which languages are actually developed here (multiple allowed)?
- Which services does development need locally (Postgres, Redis, Kafka, ...)?
- Shared team config or personal setup?

**Round B - quality bar**
- Format on save / on commit? Which formatter per language?
- Lint, type-check, test runner?
- Commit message checks, secrets scanning, pre-commit hooks?
- CI on GitHub Actions - matrix, anti-slop, Aletheore, PR metrics, advisories?

**Round C - shell experience**
- Prompt, history, directory navigation, terminal, multiplexer?
- Editor / IDE integrations, devcontainer?
- AI coding harness (exactly one of opencode / claude-code / codex)?
- Local AI gateway?

**Round D - extras**
- Profilers, debuggers, database clients, docs tooling, release tooling?
- Tools that are not in nixpkgs (catalog.toml)?
- Anything to waive instead of satisfy (network-only docs check, ...)?

Then **Round E - confirm constraints**: host OS/arch (Ubuntu 24.04/26.04,
x86_64/aarch64), direnv or not, offline/air-gapped, pinned versions, disk budget.

Map every answer to an option with `references/option-map.md`. If an answer has
no mapping, say so instead of inventing an option.

## Phase 2 - plan

Present a short plan before touching files:

```markdown
## Plan

| # | File | Change | Why |
|---|------|--------|-----|
| 1 | devenv.yaml | pin devenv-stdlib at <tag/sha> | base toolchain |
| 2 | devenv.nix | add lib.devenv.load { presets = [ ./presets ]; tools = [ ./tools ]; } | wire the pin |
| 3 | devenv.local.nix | languages.python.enable = true; presets.python.lint.ruff.enable = true; | Python |
| 4 | devenv.local.nix | stdlib.policy.docs.link-check.waiver = "..." | no docs site |
| 5 | tools/observability/trace-viewer.nix | custom tool | internal tracer |

Validate with: `devenv shell -- true`, `devenv tasks run devenv:test-devenv-unit`
```

Rules for the plan:
- One row per file/change, not per option.
- Mark anything personal as "local (untracked)".
- Call out waivers explicitly - they are a promise, not a checkbox.
- Ask "Apply all, drop any row, or change something?" and wait for a yes.

## Phase 3 - apply

Edit in this order so evaluation stays coherent:

1. `devenv.yaml` - add/reuse the `devenv-stdlib` input and follows (see
   `devenv-setup`).
2. `devenv.nix` - the `lib.devenv.load` import, then shared options.
3. `devenv.local.nix` - personal/per-project enables.
4. `presets/` and `tools/` - only if the interview produced custom entities.
   Use `devenv-authoring` for those.
5. `categories.nix` overlay - only when a custom category or policy is needed.

Keep the diff minimal: do not reformat unrelated code, do not reorder imports,
do not remove options the user did not ask about. If a stale option is
obviously dead, mention it and ask.

## Phase 4 - validate

Run what the environment allows, in this order:

> When `devenv-tasks-mcp` is running (`devenv up` starts it), call the MCP tool
> for a task instead of `devenv tasks run` - the tool name is the task name
> sanitized (`devenv:test-devenv-unit` -> `devenv_test-devenv-unit`). Each tool
> takes an optional `mode` (`before`, `single`, `after`, `all`; default
> `before`). The CLI commands below remain the fallback when the server is not
> running.

```sh
devenv shell -- true                    # evaluates and enters the shell
devenv tasks run devenv:test-devenv-unit # nix-unit + BATS when stdlib provides it
devenv test                            # enterTest + BATS
treefmt --ci                           # formatting, if configured
devenv tasks run ci:update-language-matrix  # only if CI matrix changed
```

If a command fails:
- Read the first error, not the whole trace.
- Obligation errors -> `devenv-policy-waivers`.
- Category / overlay / cardinality errors -> `devenv-troubleshooting`.
- Unknown option -> check the pin's `docs/content/stdlib.md`; do not guess.
- Fix, re-run, and only then continue.

If validation is impossible (no Nix, no network), say exactly what was not run
and give the commands for the user.

## Phase 5 - report

Finish with:

```markdown
Done.
- Changed: <files>
- Enabled: <languages / presets / tools / hooks>
- Waived: <obligations + reason>
- Not validated: <commands + why>
- Next: <one or two suggestions, e.g. "commit devenv.local.nix", "run make bootstrap">
```

Offer to commit with a Conventional Commits subject (`feat(devenv): ...`).

## Bundled resources

- `references/question-bank.md` - every question, options and defaults.
- `references/option-map.md` - answer -> option path, with the file it belongs in.
- `scripts/inspect-devenv.py` - read-only repo inventory used in Phase 0.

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

- `devenv-setup` - wiring the pin from zero.
- `devenv-languages` - deep language configuration.
- `devenv-authoring` - custom tools, presets, categories, policies, tests.
- `devenv-policy-waivers` - obligation waivers.
- `devenv-ci` / `devenv-hooks` - CI and git hooks.
- `devenv-migrate` - moving an old setup here.
