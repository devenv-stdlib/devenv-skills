---
name: devenv-non-nix-catalog
description: Add, remove or update non-Nix tools in devenv-stdlib's TOML catalog (modules/non-nix/catalog.toml and catalog.local.toml) so mise installs them, or promote them to Nix when available. Use when a CLI is not in nixpkgs, when asked to "add a tool to the catalog", or when a catalog pin needs refreshing.
---

# Non-Nix tool catalog

Some tools are not (yet) in nixpkgs. devenv-stdlib pins them in TOML, installs
via [mise](https://mise.jdx.dev/) when needed, and promotes to Nix when the
attribute exists and matches the pin.

## Files

| File | Owner | Committed |
| --- | --- | --- |
| `modules/non-nix/catalog.toml` | devenv-stdlib package | yes - do not edit pins by hand |
| `modules/non-nix/catalog.local.toml` | the repo/team | yes (monorepos) |
| generated `mise.toml` | modules/mise | no (gitignored) |

Each `[[tool]]` starts with a one-line comment: what it does + docs URL.

```toml
# Project scanner for secrets and vulnerabilities. Docs: https://github.com/Aletheore/Aletheore
[[tool]]
name = "aletheore"
kind = "cli"
scope = "project"
pin = "0.9.22"
mise = "pipx:aletheore"

# devenv VS Code/Cursor extension (Marketplace).
[[tool]]
name = "devenv-vscode"
kind = "vscode-extension"
scope = "user"
pin = "0.7.0"
publisher = "datakurre"
extension = "devenv"
```

## Entry shape

| Field | Meaning |
| --- | --- |
| `name` | Unique across both catalogs. |
| `kind` | `cli`, `docker-image`, `vscode-extension`. |
| `scope` | `project` (installed in the shell) or `user` (pin only). |
| `pin` | Version / tag. |
| `mise` | CLI install source: `ubi:owner/repo`, `npm:pkg`, `pipx:pkg`, `github:owner/repo`, ... |
| `nixAttr` | nixpkgs attribute path segments for promotion. |
| `homepageContains` | Homepage identity substring used to confirm the Nix package is the same tool. |
| `image` | Docker image (docker-image kind). |
| `publisher`, `extension` | VS Code Marketplace (vscode-extension kind). |
| `registry` | `marketplace` (default) or `open-vsx`; open-vsx needs `sha256`. |
| `bin` | Binary name override (cli). |

At eval time a CLI entry promotes to a Nix package when the attr exists,
`lib.versionAtLeast` meets the pin, and `homepage`/`pname` matches
`homepageContains`. Otherwise mise installs it.

Duplicate names across the two files fail evaluation.

## Add / remove

Flag-first tasks (they create `catalog.local.toml` from the root example when
missing):

> When `devenv-tasks-mcp` is running (`devenv up` starts it), call the MCP tool
> for a task instead of `devenv tasks run` - the tool name is the task name
> sanitized (`non-nix:add-local` -> `non-nix_add-local`). Each tool takes an
> optional `mode` (`before`, `single`, `after`, `all`; default `before`). The
> CLI commands below remain the fallback when the server is not running.

```sh
# Team / monorepo tools (catalog.local.toml)
devenv tasks run non-nix:add-local -- \
  --name example-cli --kind cli --scope project \
  --pin 1.0.0 --mise ubi:owner/example-cli \
  --docs 'Example CLI. Docs: https://example.com'
devenv tasks run non-nix:remove-local -- --name example-cli

# Package authors only (catalog.toml; refuses without includes/update/)
devenv tasks run non-nix:add -- \
  --name example-cli --kind cli --scope project \
  --pin 1.0.0 --mise ubi:owner/example-cli \
  --docs 'Example CLI. Docs: https://example.com'
devenv tasks run non-nix:remove -- --name example-cli
```

Add `--dry-run` to preview. `--help` has copy-pasteable examples.

For a vscode extension:

```sh
devenv tasks run non-nix:add-local -- \
  --name my-ext --kind vscode-extension --pin 1.2.3 \
  --publisher publisher --extension extension \
  --docs 'My extension. Docs: https://marketplace.visualstudio.com/...'
```

## Install flow

- Project-scope CLIs -> generated `mise.toml` -> `mise:install` after
  `devenv:files`.
- Docker images -> activation / `docker pull`.
- VS Code extensions -> version pin only; devenv does not install the
  extension.
- Languages stay on devenv; the generated TOML disables mise's
  python/node/rust/go and sets `pipx.uvx = true` so `pipx:` entries use
  `uv tool install`.

## Updating pins

```sh
update          # publisher: rewrite in-tree pins + hashes
                # consumer: devenv update, then refresh catalog.local.toml
```

`includes/update/non-nix.sh` does the catalog work. Do not hand-edit a pin to
"upgrade" - the next `update` reverts it.

## Testing

- `tests/toolchain-latest.bats` checks catalog alignment without network.
- `tests/update.bats` covers publisher vs consumer refresh with stubs.
- After adding an entry: `devenv shell -- true`, then `command -v <name>` and
  `<name> --version` inside the shell.
- `devenv tasks run non-nix:add-local -- ... --dry-run` for a parse check.

## Common mistakes

- Reusing a name from the shipped catalog -> duplicate-name failure.
- Missing the one-line `#` comment -> author rule complains.
- `kind = "cli"` without `mise` -> the entry cannot install.
- `scope = "user"` for a tool the shell needs.
- Editing `catalog.toml` from a consumer repo - use `catalog.local.toml`.
- Forgetting `mise:install` / re-entering the shell after adding.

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

`devenv-authoring` (wrap the CLI in a tool leaf), `devenv-hooks`
(secrets), `devenv-maintainer` (publisher update flow).
