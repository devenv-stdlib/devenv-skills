---
name: devenv-ci
description: Set up GitHub Actions for a devenv-stdlib repo - the language matrix workflow, anti-slop PR quality, Aletheore review, PR metrics, dependency advisories, act/actionlint local replay and generated-workflow updates. Use when asked to "add CI", "generate the test workflow", "set up the language matrix", or debug a failing GitHub Actions job in a devenv repo.
---

# CI with devenv-stdlib

CI is composed from presets, then **generated** into committed workflow
files. Enable a preset, run its update task, commit the YAML.

## Presets

| Preset | Workflow | Purpose |
| --- | --- | --- |
| `presets.ci.github_actions.language-matrix` | `test.yml` | One job per language/OS cell from the version catalog |
| `presets.ci.github_actions.anti-slop` | `pr-quality.yml` | Opt-in PR quality / AI-slop checks |
| `presets.ci.github_actions.aletheore` | `aletheore.yml` | Opt-in evidence-grounded PR review (paid product) |
| `presets.ci.github_actions.pr-metrics` | `pr-metrics.yml` | PR size / metrics |
| `presets.ci.github_actions.advisories` | advisory scan | osv-scanner against lockfiles, scheduled + local script |

```nix
presets.ci.github_actions.language-matrix.enable = true;
presets.ci.github_actions.advisories.enable = true;
# presets.ci.github_actions.anti-slop.enable = true;
# presets.ci.github_actions.aletheore.enable = true;
# presets.ci.github_actions.pr-metrics.enable = true;
```

Marketplace Actions stay opt-in. The advisories preset also adds
`tools.scanners.osv-scanner` and a `scan-advisories` script.

## Generate and commit

> When `devenv-tasks-mcp` is running (`devenv up` starts it), call the MCP tool
> for a task instead of `devenv tasks run` - the tool name is the task name
> sanitized (`ci:update-language-matrix` -> `ci_update-language-matrix`). Each
> tool takes an optional `mode` (`before`, `single`, `after`, `all`; default
> `before`). The CLI commands below remain the fallback when the server is not
> running.

```sh
devenv tasks run ci:update-language-matrix
devenv tasks run ci:update-anti-slop
devenv tasks run ci:update-pr-metrics
devenv tasks run ci:update-aletheore

# or all generated files at once
devenv tasks run stdlib:update-generated
```

Commit the generated YAML. Do not hand-edit it - the next generation
overwrites your edit. Dry-run on shell entry reports stale files.

## The language matrix

`test.yml` comes from:

- `modules/languages/catalog.json` - cycle -> latest patch and EOL, refreshed
  with `refresh-toolchain-latest` (endoflife.date).
- `supported.<lang>.min/max/unsupported/channels` in the repo config.
- `stdlib.ci.matrix` - `expand`, `plan`, `forProfile`, `report`,
  `profilesForArches`, fixture/process catalogs, `pr`/`schedule`/`push`
  expansion profiles.
- `stdlib.ci.backends.github_actions.render` - YAML rendering.
- `stdlib.ci.attachments` - optional step slots (empty plan is a no-op).

Cell rules live in the preset; change them there, not in generated YAML.

## Local replay

```sh
build-act-image                    # devenv-act:24.04
act workflow_call                 # replay the generated workflow
act -j <job>                      # one job
actionlint .github/workflows/*.yml
test-devenv-integration            # nixosTest + actionlint + act
```

`.actrc` maps `ubuntu-24.04` and `ubuntu-26.04` to the act image. act uses the
rootless Docker socket (`DOCKER_HOST`). In CI, `DOCKER_HOST` stays unset.

Nested act is skipped when `ACT` is set. `.github/actionlint.yaml` lists
`ubuntu-26.04` until actionlint knows it.

## Consumer vs publisher

- **Consumer repo**: enable presets, generate workflows, commit them. The pin
  provides the preset and matrix logic.
- **devenv-stdlib publisher**: the root checkout dogfoods the same presets;
  semantic-release tags releases, and CI publishes them.

## Secrets and permissions

- `GITHUB_TOKEN` for the workflows; grant least privilege.
- Aletheore / marketplace actions may need their own tokens.
- Never echo secrets; never put them in Nix (see `devenv-hooks`).

## Debugging a red job

1. Read the failing step, not the whole log.
2. Reproduce locally with `act -j <job>` or run the underlying command.
3. If the matrix is wrong, fix `supported.*` or the catalog - then
   regenerate.
4. If the workflow is stale, regenerate and commit.
5. If act itself fails, check `DOCKER_HOST`, disk space, and the act image.

```sh
devenv info
docker info
nix store gc --dry-run
```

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

`devenv-hooks` (local checks), `devenv-languages` (version policy),
`devenv-maintainer` (publisher release flow), `devenv-troubleshooting`.
