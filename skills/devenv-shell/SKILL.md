---
name: devenv-shell
description: Work in a devenv-stdlib project's shell day to day - entering it, reading the banner, running commands with the right PATH and timeouts, overriding options and inputs, refreshing generated files, the managed .gitignore block, moving the pin, skills declarations and the build-cache preset. Use when a command must run in the project shell, when output is buried under the banner, when an option or input override is needed, or when generated files are reported stale.
---

# Working in a devenv-stdlib project shell

The project shell owns the toolchain. Run every tool command through it, from
the repository root, and keep the command's exit status:

```sh
devenv shell -- <command> 2>&1 | tail -n 40; echo "exit: $?"
```

## Rules

- On a host where `devenv` is installed for login shells only (a Nix profile),
  wrap the call: `bash -lc 'devenv shell -- <command>'`.
- Shell entry prints a long banner before your output. It is status, not the
  result: filter it (`tail -n 40`) and read the exit marker, not the first
  lines.
- The first entry after a configuration change takes minutes; later ones tens
  of seconds. Use long timeouts.
- Never call `cargo`, `rustc`, `prek`, `treefmt` or `nix-unit` bare: a host
  toolchain leaks in outside the shell, and `prek` is on PATH only inside it.
- Quote every path. Check `git status` after every hook run and after every
  shell entry with an input override.
- Nix evaluates only git-known files: `git add -N <path>` makes a new preset,
  tool or skills declaration visible.

## References

- `references/shell.md` - banner contents, timing, option types, input
  overrides and the `devenv.lock` side effect, generated files and their
  tasks, the managed `.gitignore` block, moving the pin, skills declarations,
  the opt-in build-cache preset.

## Related skills

`devenv-setup` (bootstrap the pin and the first shell), `devenv-hooks`
(formatters, git hooks), `devenv-languages` (toolchains), `devenv-ci`
(generated workflows), `devenv-troubleshooting` (known issues).
