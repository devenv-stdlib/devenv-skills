# Tool declarations

A tool file lives anywhere under a `tools/` root and returns a declaration:
an attrset, or a function of `lib` and `stdlib` returning one.

```nix
# tools/profilers/cpu/samply.nix
{
  name = "samply";
  category = "profilers.cpu";
  install = {
    kind = "nix";
    attr = "samply";
  };
}
```

The leaf's public path comes from its category plus name:
`lang.python.linters` + `ruff` -> `python.lint.ruff`;
`cache` + `mr-boxington` -> `cache.mr-boxington`;
`profilers.cpu` + `samply` -> `profilers.cpu.samply`.

Enable with `tools.<name>.enable = true;` (the option is flat on the leaf
name, not the path). Presets refer to it as `tools.<path>`.

## Fields

| Field | Required | Meaning |
| --- | --- | --- |
| `name` | yes | Leaf name. Must equal the last path segment. |
| `category` | yes | Dotted category path; must resolve in the category tree. |
| `install` | yes | How it is provided. `install.kind` required. |
| `upgrade` | yes* | `flake`, `catalog`, `self`, `none`. *Defaults from `install.kind` for `nix` -> `flake`, `binary` -> `self`, `project` -> `none`; write it for `catalog`, `vscode-extension`, `docker-image`. |
| `description` | no | Text appended to the enable option description. |
| `project` | no | devenv config applied when enabled: attrset or function of `{ pkgs, config, options, lib, stdlib }`. Replaces the kind default. |
| `tasks` | no | devenv tasks, registered as `<name>:<task>` while enabled. Attrset or function of module args. |
| `dependsOn` | no | Tool names enabled together with this one. |
| `provides` | no | Obligation ids covered while enabled. Must be known ids. |
| `defaultEnable` | no | Bool, default `false`. Rarely right. |
| `categoryPolicy` | no | Override the policy id inherited from the category. `false` unbinds. |
| `options` | no | Extra module options the tool declares. |
| `imports` | no | Module imports for its project payload. |

Any other field is an error with a near-miss hint.

## install.kind

| kind | Required install fields | Default upgrade | Default project |
| --- | --- | --- | --- |
| `nix` | `attr` (nixpkgs attribute) | `flake` | `packages = [ pkgs.<attr> ];` |
| `catalog` | `name` (catalog tool name) | `catalog` (write it) | installs the catalog pin |
| `vscode-extension` | `publisher`, `extension` | `catalog` (write it) | editor extension |
| `docker-image` | `image` | `catalog` (write it) | image pin |
| `binary` | `package` (a `pkgs -> derivation` function) | `self` | `packages = [ (install.package pkgs) ];` |
| `project` | - | `none` | nothing; use `project` |

Binaries not in nixpkgs use `install.kind = "binary"` with
`install.package`. Use the shared fetchers `stdlib.binary.fromGithubRelease`
and `stdlib.binary.fromZipRelease`; the tool file owns version and hash.

```nix
# tools/observability/otel-cli.nix
{
  name = "otel-cli";
  category = "observability";
  install = {
    kind = "binary";
    package =
      pkgs:
      stdlib.binary.fromGithubRelease {
        inherit pkgs;
        owner = "equinix";
        repo = "otel-cli";
        version = "0.4.2";
        hash = "sha256-...";
        asset = "otel-cli_0.4.2_linux_amd64.tar.gz";
      };
  };
  upgrade = "self";
}
```

(That example names `stdlib` in the function signature:
`{ stdlib, lib }: { ... }`.)

## project payload

```nix
# tools/lang/python/linters/ruff.nix (shape, simplified)
{
  name = "ruff";
  category = "lang.python.linters";
  install = { kind = "nix"; attr = "ruff"; };
  project =
    { pkgs, lib, ... }:
    {
      packages = [ pkgs.ruff ];
      git-hooks.hooks.ruff = {
        enable = true;
        name = "ruff";
        entry = "${pkgs.ruff}/bin/ruff check --fix";
        files = "\\.py$";
      };
    };
}
```

- `project` must be a devenv module: options that exist in the consumer.
- Prefer `pkgs.<attr>` and `config` reads over hard-coded paths.
- `tasks` lower to `<tool name>:<task name>`; a preset can export them with
  `exportTasks`.

## dependsOn and provides

```nix
{
  name = "pyright";
  category = "lang.python.linters";
  install = { kind = "nix"; attr = "pyright"; };
  dependsOn = [ "ruff" ];          # enabled together
  provides = [ "python.types" ];   # clears that obligation while on
}
```

`dependsOn` names are leaf names, not paths. A dependency that does not exist
fails when the tool loads. `provides` ids come from `stdlib/obligations.nix`;
an unknown id fails with `provides names unknown obligation(s)`.

## Tool with options

```nix
{
  name = "samply";
  category = "profilers.cpu";
  install = { kind = "nix"; attr = "samply"; };
  options.tools.samply.rate = lib.mkOption {
    type = lib.types.int;
    default = 1000;
  };
  project =
    { config, ... }:
    {
      env.SAMPLY_RATE = toString config.tools.samply.rate;
    };
}
```

Declare options under `tools.<name>.*` so they read naturally.

## Do

- Keep it one concern per file, named after the tool.
- Comment the first line: what it does.
- Reuse a category before adding one.
- Add `cheats/<leaf>.cheat` for a CLI.
- Add a sibling `tests/unit/` suite (see `testing.md`).

## Don't

- Don't write a full devenv module in the 1.x shape; it is rejected with a
  conversion hint.
- Don't add a one-off package recipe under `stdlib/`; the tool owns it.
- Don't enable a language (`languages.x.enable`) from a tool's `project`;
  language leaves are gated by the consumer.
- Don't duplicate a package already provided by another tool.
