---
name: devenv-languages
description: Enable and tune language toolchains in devenv-stdlib - Python, Rust, Go, JavaScript, TypeScript, Shell, Nix and the rest of the 58 supported languages - including formatters, linters, type checkers, version policies and services. Use when asked to "add Python/Rust/Go/... to my devenv", to fix a language tool that is inert, or to choose linters and versions.
---

# Language toolchains

A language is a devenv `languages.<id>` module plus a `lang.<id>` category
node. Enabling the language makes its category *available*; framework presets
under it then apply. Linters and formatters are thin tool presets.

## The model

```
languages.python.enable = true          # devenv installs the toolchain
  -> category lang.python available    # stdlib category policy
    -> presets.python.lint.ruff applies # thin preset enables tools.python.lint.ruff
      -> tool project payload          # hooks, formatter config, packages
```

- A preset under `<lang>.*` inherits availability; it does not copy a `when`.
- A tool under `lang.<lang>.*` asserts availability when enabled.
- `stdlib.categories.policies.<id>.mode = "on" | "off" | "auto"` overrides
  availability (useful in CI or when the devenv module is not loaded).
- `javascript` and `typescript` share the `javascript-or-typescript` policy
  for shared leaves.

## Enabling

```nix
# devenv.local.nix (or devenv.nix for a team baseline)
{
  languages.python = {
    enable = true;
    version = "3.12";
    venv.enable = true;
  };

  presets.python.lint.ruff.enable = true;
  presets.python.type.pyright.enable = true;
}
```

Only enable languages actually developed in the repo. Languages stay **off**
in the devenv-stdlib publisher checkout itself.

## Framework presets per language

Verify a preset exists before enabling it:

```sh
find presets/<lang> -name '*.nix' -not -path '*/tests/*'
```

Known at the 2.4.0 pin:

| Language | Presets |
| --- | --- |
| Python | `python.supported`, `python.debtmap`, `python.lint.ruff`, `python.type.pyright` (and `ty` tool) |
| Rust | `rust.supported`, `rust.debtmap`, `rust.lint.rustfmt`, `rust.lint.clippy` |
| Go | `go.supported`, `go.debtmap`, `go.lint.gofmt`, `go.lint.golangci-lint` |
| JavaScript | `javascript.supported`, `javascript.debtmap`, `javascript.lint.prettier`, `javascript.lint.biome` |
| TypeScript | `typescript.ci-matrix`, `typescript.debtmap`, `typescript.type.tsc` |

`supported` presets declare the version bounds and CI matrix data.
`debtmap` enables the technical-debt analyzer when that language is on.

A complete obligation-meeting composition is in
`examples/starter-presets/starter/` (copy to `presets/starter/`).

## Rust toolchain

```nix
languages.rust.enable = true;
languages.rust.channel = "stable";
languages.rust.version = "1.98.1";
supported.rust.min = "1.98.0";
supported.rust.edition = "2024";
```

- `supported.<lang>.min` is required once a language is enabled.
  `supported.rust.edition` must match `Cargo.toml`; 2024 needs rustc 1.85+.
- `devenv.yaml` needs the `rust-overlay` input for channels other than
  nixpkgs (the template adds it unpinned; the lock pins it).
- Inside the shell `cargo` and `rustc` resolve to the toolchain's own `bin`
  directory. `$DEVENV_PROFILE/bin/cargo` and `$DEVENV_PROFILE/bin/rustc` exist
  too and are a stable way to name the shell's real toolchain when another
  tool puts a `cargo` shim first on PATH (the build-cache preset does).
- Enabling Rust makes C count as available, because devenv's Rust module
  turns C tooling on. Symptoms: `Unused available categories: lang.c,
  lang.c.linters` in the banner and the C template in the managed
  `.gitignore`. Workaround: `stdlib.gitignore.languages.c = false;`. See
  `../devenv-troubleshooting/references/known-issues.md`.
- The toolchain catalog can lag upstream releases: a version newer than
  `modules/languages/catalog.json` is rejected by the version gate. See the
  same known-issues file.

### Rust compilers: cargo and forge

`supported.rust.compilers` is a unique list over `cargo` and `forge`, default
`[ "cargo" ]`, never empty. Put it in a Nix file: `devenv -O` has no
list-of-strings type, so it cannot be set from the command line.

`presets.rust.forge` applies only when the list contains `forge`; with the
default list it stays inert by design. **A name is not a contract:** at the
2.4.0 pin the tool behind `forge` installs nixpkgs `foundry`, the Solidity
toolkit (it also ships `cast`, `anvil` and `chisel`), not a Rust compiler
backend. Read a tool leaf's `install` and `description` before trusting what
its name suggests, and use `cargo` for Rust builds.

## Version policy

```nix
supported.python.min = "3.12";
supported.python.max = "3.13";
supported.python.unsupported = [ "3.13.1" ];
supported.rust.channels = [ "stable" "beta" ];
supported.go.min = "1.22.0";
```

- `languages.<id>.version` selects the toolchain.
- `supported.<id>.min/max/unsupported` is the policy the CI matrix and
  version checks use.
- `stdlib.versions { catalog = stdlib.toolchainCatalog; }` resolves a version
  policy against `modules/languages/catalog.json` (refreshed with
  `refresh-toolchain-latest`).
- A version outside the policy fails with a version-gate message; fix the pin
  or the policy, do not silence the gate.

## Type checkers

```nix
pythonTypeChecker = "ty";   # default is pyright
```

or enable the tool preset explicitly:
`presets.python.type.pyright.enable = true;`.

TypeScript type checking is `presets.typescript.type.tsc.enable = true;`
(a `tsc --noEmit` hook).

## Services and fixtures

Services are devenv modules, not languages:

```nix
services.postgres.enable = true;
services.redis.enable = true;
```

Each has a `services.<id>` category node and policy. `mustPick.fixtures`
refers to these ids. Client CLIs stay under `data/` or `tools/`; servers stay
devenv services.

## Adding a language the snapshot does not know

The pin snapshots devenv v2.4.0 ids. If the repo's devenv is newer:

```nix
imports = [
  (inputs.devenv-stdlib.lib.devenv.load {
    presets = [ ./presets ];
    tools = [ ./tools ];
    devenvModules = inputs.devenv;
  })
];
```

The loader unions the snapshot with ids found in that tree and scaffolds
their category nodes and policies. Keep the pin's snapshot ids.

Upstream, adding a language permanently means appending it to
`stdlib/devenv-supported.nix` and adding `tools/lang/<id>/` +
`presets/<id>/` README scaffolds (see `devenv-maintainer`).

## Common mistakes

- Enabling `languages.python.enable` but no linter preset: the language is
  available, obligations like `python.format` stay open. Enable the preset or
  waive with a reason.
- Enabling a language in the publisher repo: languages stay off there.
- Setting `languages.typescript.enable` without `typescript.bundler`: the
  devenv module requires a bundler (`vite | turbopack | rspack | tsup |
  tsdown`).
- Enabling both `javascript` and `typescript` and assuming one policy:
  shared leaves use `javascript-or-typescript`, language-only leaves stay
  language-bound.
- Pinning a version outside `supported.*`: the version gate fails.
- Expecting a framework preset for every language: only languages with
  shipped presets have them; a bare `lang.<id>` node still works for tools
  you write yourself.

## Verify

```sh
devenv shell -- true
devenv eval 'languages.python.enable'      # or: devenv info
treefmt --ci
devenv tasks run devenv:test-devenv-unit
```

## Related skills

`devenv-interview` (choose languages), `devenv-policy-waivers` (open
obligations), `devenv-authoring` (write a missing preset or tool),
`devenv-ci` (language matrix).
