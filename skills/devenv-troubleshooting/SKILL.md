---
name: devenv-troubleshooting
description: Diagnose failing devenv-stdlib evaluations - open obligations, category cardinality violations, overlay collisions, unknown fields or categories, inert presets, version gates, import-guard errors, flake and cache problems. Use when `devenv shell` or `nix eval` fails, when a tool silently does nothing, or when asked "why is this preset not applying".
---

# Troubleshooting devenv-stdlib

## Triage

1. **Read the first error, not the whole trace.** Nix throws from the deepest
   assertion; later lines are usually fallout.
2. **Classify** it with the tables below.
3. **Reproduce minimally**:
   ```sh
   devenv shell -- true
   devenv eval 'presets.<path>.enable'      # if supported by the CLI
   nix eval --show-trace ...                # for a raw expression
   ```
4. **Bisect** by disabling half the presets/tools, or `git stash` your local
   changes and re-enable in small groups.
5. Fix the cause, re-run, and only then touch formatting.

Keep `devenv.local.nix` experiments out of the final diff.

## Obligations

| Message | Cause | Fix |
| --- | --- | --- |
| `devenv-stdlib: N obligations are open.` | Applicable ids have no provider, providedBy or waiver. | Enable a suggested leaf, or `providedBy` / `waiver` - see `devenv-policy-waivers`. |
| `provides names unknown obligation(s): ...` | A leaf lists an id that is not in `stdlib/obligations.nix`. | Use an id from the pin; do not invent one. |
| `obligation` stays open although a preset is enabled | The preset is inert (requirements failed, policy off) or does not list the id. | Check `presets.<path>.result.applied`; check the preset's `provides`. |
| Obligation opens only in CI | CI enables a language the local shell does not. | Align `devenv.local.nix` / CI options or waive in the right scope. |

## Categories

| Message | Cause | Fix |
| --- | --- | --- |
| `stdlib.categories: category shell.prompt: zero-or-one node allows at most one enabled tool (got 2: oh-my-posh, starship)` | Two tools on an exclusive node. | Disable one, or overlay the node to `any-of` if both are truly wanted. |
| `stdlib.categories: no node '<path>'` | A tool/preset names a category that does not exist. | Fix the path, or add it with a category overlay. |
| `stdlib.categories: bad cardinality <x>` | Overlay invented a cardinality. | Use `exactly-one`, `any-of`, `zero-or-one`, `bundle`. |
| `stdlib.categories: tool name registered twice: ...` | Duplicate name in the tree or specs. | Rename the tool. |
| `stdlib.categories.mustPick.languages: unknown language id(s): ...` | Must-pick names an unsupported id. | Use a devenv id from the pin. |
| `... is exactly-one but selects ...` (preset) | A preset selects two tools on an exclusive node. | Split the preset or pick one. |
| Unused-category warning | Language available but nothing enabled under it. | Enable a tool/preset, disable the language, or `stdlib.categories.warnings.enable = false`. |
| Warning becomes failure | `warnings.strict = true`. | Fix usage or turn strict off. |
| `category policy <id>: tool ... participates via categoryPolicy but its category ... looks unrelated` | A leaf binds a policy outside its tree. | Move it, or silence with `...unrelatedParticipation.warn = false` (stays a warning under strict). |

## Overlays

| Message | Cause | Fix |
| --- | --- | --- |
| `categories overlay collision: path <p> is a pin category; an overlay may only add child paths under it` | Overlay ended at a pin node or set a pin field. | Add a child instead; never redefine `harness`, `lang.python`, etc. |
| `categories overlay collision: policy id <id> is a pin policy` | Overlay reused a pin policy id. | Pick a new dotted-free id. |
| `unknown categoryPolicy` | Node names a policy that does not exist. | Define it in `policies` (Form B) or use a pin id. |
| `policies.<id>` not built by `mkOverlayPolicy` | Hand-written attrset. | `stdlib.categories.policy.mkOverlayPolicy { ... }`. |
| Form A root named `tree` or `policies` | Ambiguous overlay. | Write Form B `{ tree, policies }`. |

## Tools and presets

| Message | Cause | Fix |
| --- | --- | --- |
| `mkTool: name is required` / `category is required` / `install is required` / `upgrade is required` | Missing field. | Add it. |
| `mkTool <n>: install.kind <k> is not one of ...` | Bad kind. | `nix`, `catalog`, `vscode-extension`, `docker-image`, `binary`, `project`. |
| `mkTool <n>: upgrade <u> is not one of ...` | Bad upgrade. | `flake`, `catalog`, `self`, `none`. |
| `mkTool <n>: unknown category <c>` | Category not in the tree. | Correct it or overlay it. |
| `mkTool <n>: path ... must end with the tool leaf name` | `path` mismatch. | Make the last segment equal `name`. |
| `mkTool: duplicate tool attrpaths: ...` | Two tools resolve to one path. | Rename one. |
| `unknown field <f>` / `did you mean <x>?` | Typo or invented field. | Use a documented field. |
| `preset <n> requirements failed:` | `requires` or registry cardinality failed. | Read each bullet; fix the cause. |
| `preset <n> is inert: ...` | Soft strict mode. | Same, but it did not throw - warnings only. |
| `preset tools: use attrpath refs ... not string literals` | `tools = [ "ruff" ]`. | `tools = [ tools.python.lint.ruff ]`. |
| `preset path: use a segment list ...` | Dotted string path. | `path = [ "python" "lint" "ruff" ];`. |
| Preset include cycle / not loaded | `includes` points at a missing or recursive preset. | Fix the ref; pass the category root that contains it. |
| Tool enabled but nothing happens | `project` empty, preset inert, or wrong enable path. | Check `tools.<name>.enable`, `result.applied`, and the project payload. |

## Loading and wiring

| Message | Cause | Fix |
| --- | --- | --- |
| `load rejects the framework's own presets/tools` | Passed the pin's directories. | Pass only your repo's `./presets`, `./tools`. |
| 1.x list form rejected | Old `devenv-stdlib.presets = [ ... ]`. | Use `lib.devenv.load { presets = [...]; }`. |
| Missing presets path fails | `presets = [ ./presets ]` but no directory. | Create it or drop the argument. |
| `flake ... does not provide attribute 'lib'` | Wrong input or revision. | Pin a revision that exports `lib`; check `devenv.yaml`. |
| `cannot find flake input 'devenv-stdlib'` | Input missing/renamed. | Add it in `devenv.yaml`; run `devenv update`. |
| `require_version` failure | devenv CLI vs modules mismatch. | Align `devenv.latestVersion` and the `devenv` input; see `devenv-setup`. |
| Import guard failure | A leaf names `stdlib/` by relative path. | Take the `stdlib` argument instead. Tests beside a leaf are exempt. |

## Nix and environment

| Message | Cause | Fix |
| --- | --- | --- |
| `infinite recursion` | `project` reads an option it also sets; overlay cycle. | Break the cycle with `config` vs `mkDefault`, or remove the self-reference. |
| `undefined variable 'stdlib'` | Leaf signature omitted it. | `{ stdlib, ... }:` |
| `attribute 'x' missing` | Fixture/module lacks the option your payload reads. | Guard with `options ? x` or add the fixture option. |
| `cannot coerce a function to a string` | Forgot to apply a module function. | Inspect with `lib.isFunction`. |
| `experimental Nix feature ... disabled` | Missing `nix.settings.experimental-features`. | Enable flakes / nix-command. |
| Hash mismatch | Stale `hash` / `sha256`. | Update it from the error's `got:` value, or run `update`. |
| Unfree package | nixpkgs policy. | `allowUnfree = true` only if the license is acceptable. |
| `devenv: command not found` | Not installed / not on PATH. | `./setup.sh` or devenv install docs. |
| direnv does not load | `.envrc` not allowed or nix-direnv missing. | `direnv allow`; install nix-direnv. |
| Disk full / store errors | Build cache. | `nix store gc`, `devenv gc`, remove old `result*`. |
| act fails locally | Docker socket / image. | Check `DOCKER_HOST`, `build-act-image`, disk. |

## Version gates

A language or tool version outside `supported.<lang>.min/max/unsupported`
fails with a gate message. Fix the version pin or the policy - do not silence
the gate. In the publisher repo, bumping `devenv` also means checking
`require_version` and the CLI install pin.

## Useful commands

```sh
devenv info
devenv update
devenv gc
nix flake metadata
nix eval --show-trace ...
nix log /nix/store/<drv>
rg 'presets\.|tools\.|linters\.' devenv.nix devenv.local.nix
rg 'stdlib\.policy\.' --glob '*.nix'
find tools presets -name '*.nix' -not -path '*/tests/*' | sort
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

`devenv-policy-waivers` (obligations), `devenv-authoring` (entity schemas),
`devenv-setup` (wiring), `devenv-hooks` (hooks), `devenv-ci` (CI failures),
`devenv-migrate` (old-config leftovers).
