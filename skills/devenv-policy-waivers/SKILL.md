---
name: devenv-policy-waivers
description: Resolve devenv-stdlib obligation failures - cover a capability with a provider, declare external coverage with providedBy, waive with a reason, or tune category policy modes. Use when evaluation fails with "N obligations are open", when asked to waive a check, or when auditing which obligations a repo actually meets.
---

# Obligations, providers, waivers

devenv-stdlib is fail-closed: an applicable obligation must be met, covered
outside devenv, or waived with a reason. Nothing auto-enables.

## The model

An obligation is `<family>.<capability>` (for example `python.types`,
`shell.format`, `docs.link-check`). `stdlib/obligations.nix` holds the table
and an `applies` rule per id.

It holds when **any** of these is true:

1. A loaded leaf that lists it under `provides` is on:
   a preset applied, a tool enabled, a catalog linter enabled.
2. `stdlib.policy.<family>.<capability>.providedBy = [ "<what and where>" ];`
3. `stdlib.policy.<family>.<capability>.waiver = "<non-empty reason>";`

Otherwise load fails with one message listing every open id and the loaded
leaves that could cover it.

## Reading the failure

```text
devenv-stdlib: 3 obligations are open.
Enable a provider for each from a preset of your own, or waive it.

  docs.link-check                 linters.lychee
  python.types                    presets.python.type.pyright
  shell.format                    linters.shfmt

Covered outside devenv:  stdlib.policy.<family>.<capability>.providedBy = [ "<what and where>" ];
Does not apply here:     stdlib.policy.<family>.<capability>.waiver = "<reason>";
```

The right column is the suggestion list - every loaded leaf that can provide
the id, whether or not it is on. Prefer turning one on over waiving.

## Ids at the 2.4.0 pin

Always applicable:

`ci.pipeline`, `ci.tests`, `nix.format`, `nix.lint`, `commit.message`,
`secrets.scan`, `shell.lint`, `shell.format`, `data.yaml`, `data.toml`,
`data.json`, `actions.lint`, `text.typos`, `text.prose`,
`hygiene.trailing-whitespace`, `hygiene.eof-newline`, `hygiene.large-files`,
`hygiene.case-conflicts`, `hygiene.merge-conflicts`, `docs.link-check`.

When a language is on:

| Language | Ids |
| --- | --- |
| Python | `python.format`, `python.import-sort`, `python.upgrade`, `python.best-practices`, `python.types` |
| Rust | `rust.format`, `rust.lint` |
| Go | `go.format`, `go.lint` |
| JavaScript | `javascript.format`, `javascript.lint` |
| TypeScript | `typescript.format`, `typescript.lint`, `typescript.types` |
| Any of the five | `supply.advisories` |

Ids come from the pin; never invent one. An unknown id in `provides` or a
policy path fails with `provides names unknown obligation(s)`.

## Framework providers

| Obligations | Framework leaf |
| --- | --- |
| `shell.format` | `linters.shfmt` |
| `docs.link-check` | `linters.lychee` |
| `javascript.lint`, `typescript.lint` | `presets.javascript.lint.biome` |
| `typescript.types` | `presets.typescript.type.tsc` |
| `supply.advisories` | `presets.ci.github_actions.advisories` |
| Python style | `presets.python.lint.ruff` |
| Python types | `presets.python.type.pyright` |
| Rust | `presets.rust.lint.rustfmt`, `presets.rust.lint.clippy` |
| Go | `presets.go.lint.gofmt`, `presets.go.lint.golangci-lint` |

The full starter composition:

```sh
cp -r examples/starter-presets/starter presets/starter
```

```nix
presets.starter.baseline.enable = true;
```

It meets all obligations when every language family is on; fewer apply when
languages stay off.

## Choosing between provider, providedBy and waiver

| Situation | Use |
| --- | --- |
| A tool in the shell does the job | **provider** - enable the leaf |
| Another system does it (CI job, external service, host hook) | **providedBy** |
| It genuinely does not apply | **waiver** |
| Temporarily blocked | **waiver** with a date and an issue link |

### providedBy

```nix
stdlib.policy.docs.link-check.providedBy = [
  "link check job in .github/workflows/docs.yml"
];
```

Write what, where, and how a reader can verify it. Not "CI".

### waiver

```nix
stdlib.policy.docs.link-check.waiver =
  "no docs site yet (repo has no docs/); revisit when the site lands - issue #42";
```

A good waiver has: the concrete reason, the scope, and when/how it ends.
A bad waiver is `"not needed"` or `"TODO"` - it hides a real gap.

Every waiver is a promise. List them in the PR description and in the final
report.

## Category policy modes (different from obligations)

```nix
stdlib.categories.policies.python.mode = "off";  # force unavailable
stdlib.categories.policies.python.mode = "on";   # force available
stdlib.categories.policies.python.mode = "auto"; # default
```

This controls preset/tool availability, not obligation coverage. Use it in CI
or when the devenv language module is not loaded. It does not silence an open
obligation.

## Other policy knobs

- `stdlib.categories.mustPick.languages` / `.fixtures` - require a choice on
  `exactly-one` nodes you added.
- `stdlib.categories.categoryRegistry = { autofill = true; requireCensus = true; }`
- `stdlib.categories.warnings.enable` / `.strict` - unused-category warnings.

Soft knobs (family `mode`, `graceUntil`, global strict) may exist in newer
pins. Check the pin's `docs/content/stdlib.md` before using them; do not invent
option paths.

## Audit

```sh
# all waivers / providedBy in the tree
rg 'stdlib\.policy\.' --glob '*.nix'

# what is enabled
rg 'presets\.|tools\.|linters\.' devenv.nix devenv.local.nix
```

Report:

```markdown
| Obligation | Status | Evidence |
|---|---|---|
| python.types | met | presets.python.type.pyright |
| docs.link-check | waived | no docs site; issue #42 |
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

`devenv-languages` (providers per language), `devenv-interview` (decide with
the user), `devenv-troubleshooting` (message not matching an obligation),
`devenv-authoring` (write a provider).
