# Preset declarations

A preset is a thin declaration under a `presets/` root:

```nix
# presets/python/lint/ruff.nix
{ tools, ... }:
{
  path = [ "python" "lint" "ruff" ];
  description = "Ruff lint/format hooks and Python editor settings.";
  tools = [ tools.python.lint.ruff ];
}
```

Identity is the nested attrpath from the file location:
`presets/python/lint/ruff.nix` -> `presets.python.lint.ruff`. A `path` field
must match the location. Enable with `presets.python.lint.ruff.enable = true;`.

The file may be an attrset or a function of `lib`, `tools`, `presets`,
`stdlib`.

## Fields

| Field | Meaning |
| --- | --- |
| `path` | Attrpath segments. Optional; must match the file location when set. |
| `description` | Text for the enable option. |
| `when` | Bool or `cfg -> bool`. Default true. Category policy availability is appended automatically. |
| `requires` | List of `{ assertion, message }`; assertion bool or `cfg -> bool`. |
| `tools` | Tool refs: `[ tools.python.lint.pyright ]`. Never string literals. |
| `includes` | Preset refs: `[ presets.python.lint.ruff ]`. Cycles and missing presets fail load. |
| `provides` | Obligation ids covered while the preset applies. |
| `project` | devenv config applied while applied. |
| `module` | A devenv module to import. |
| `exportTasks` | Export the tasks of the tools it selects. |
| `workflows` | CI workflow contribution. |
| `defaultEnable` | Bool, default false. |
| `categoryPolicy` | Override the inherited policy id. `false` unbinds. |
| `extraOptions` | Additional module options. |

Unknown fields are errors with a near-miss hint.

## Semantics

- A preset is **applied** when `enable` and `when` hold and its requirements
  pass. Applied presets enable their tools and include their presets.
- `requires` failing is strict by default: load throws with
  `preset <name> requirements failed:`. Under a soft strict flag it becomes
  inert with a warning. Do not rely on softness unless the consumer asked.
- A consumer can turn off an included preset with
  `presets.<attrpath>.enable = false`.
- An include of a preset that is not loaded fails when presets load.
- `includes` and `tools` take refs, not strings. Prefer explicit
  `tools.<attrpath>` over `with tools;` (shadowing).

## Recipes

### Thin tool preset (default shape)

```nix
{ tools, ... }:
{
  path = [ "python" "lint" "ruff" ];
  description = "Ruff lint/format hooks.";
  tools = [ tools.python.lint.ruff ];
}
```

### Bundle (only when tools must ship together)

```nix
{ tools, ... }:
{
  path = [ "cache" "mr-boxington" ];
  description = "Cargo build cache and its cleaner.";
  tools = [
    tools.cache.mr-boxington
    tools.cache.build-cleaner
  ];
}
```

### Composition (consumer repo, not the framework)

```nix
{ presets, ... }:
{
  description = "Starter composition.";
  categoryPolicy = false;
  includes = [
    presets.starter.quality
    presets.starter.languages
    presets.starter.ci
  ];
}
```

### Project-only preset

```nix
# presets/quality/hygiene.nix
_: {
  description = "Trailing whitespace / EOF hygiene.";
  project = {
    linters.trim-trailing-whitespace.enable = true;
    linters.end-of-file-fixer.enable = true;
  };
}
```

### Preset with requirements

```nix
{ tools, ... }:
{
  path = [ "typescript" "type" "tsc" ];
  description = "Type-check TypeScript.";
  requires = [
    {
      assertion = cfg: cfg.languages.typescript.enable or false;
      message = "typescript must be enabled";
    }
  ];
  tools = [ tools.lang.typescript.linters.tsc ];
}
```

### Preset with a `when` predicate

```nix
{ tools, ... }:
{
  path = [ "docs" "lychee" ];
  description = "Link checking for docs.";
  when = cfg: cfg.linters ? lychee;
  tools = [ ];
  project = {
    linters.lychee.enable = true;
  };
}
```

### Providing an obligation

```nix
{ tools, ... }:
{
  path = [ "python" "lint" "ruff" ];
  description = "Ruff covers Python style obligations.";
  tools = [ tools.python.lint.ruff ];
  provides = [
    "python.format"
    "python.import-sort"
    "python.upgrade"
    "python.best-practices"
  ];
}
```

Only list ids the preset truly covers. An unknown id fails load.

## Do

- One preset per tool unless the tools are inseparable.
- Leave `when` off for language leaves; the category policy supplies it.
- Set `categoryPolicy = false` for cross-cutting presets (starter, quality,
  CI) that are not tied to one language.
- Test that it applies, includes the intended tools, stays inert when the
  policy is off, and provides only known ids.
