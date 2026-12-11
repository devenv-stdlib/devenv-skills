# Categories, policies and obligations

## The category tree

`stdlib/categories.nix` is a tree. Each node has exactly one cardinality:

| Cardinality | Rule |
| --- | --- |
| `exactly-one` | At most one enabled tool on the exact node; zero allowed unless must-pick. |
| `zero-or-one` | Same, for optional choices. |
| `any-of` | Any number. |
| `bundle` | Any number; a grouping node. |

Resolve a node by dotted path: `lang.python.linters`, `profilers.cpu`,
`harness`, `services.postgres`. Children count for the child, not the parent.

A node carries `cardinality`, `description`, `tools` (registered names, may be
empty), `children`, and optionally `categoryPolicy`, `multiCardinality`,
`shelved`.

`lang.<id>` and `services.<id>` nodes exist for every devenv id in
`stdlib/devenv-supported.nix` (58 languages / 42 services at the 2.4.0 pin).
A loader given `devenvModules` also picks up new ids from that devenv tree.

A name in `tools` is a registration, not a module. Do not promise that
`tools.<name>` exists just because the tree lists it.

## Category policy

`stdlib/category-policy.nix` declares availability once per language/service:

- `<lang>` is available when `languages.<lang>.enable` is true **or**
  `stdlib.categories.policies.<lang>.available = true`.
- `services.<id>` is available when `services.<id>.enable` is true **or**
  `stdlib.categories.policies."services.<id>".available = true`.
- Descendants inherit. Leaf-specific `requires` stay on the leaf.
- `stdlib.categories.policies.<id>.mode` is `"auto"` (default), `"on"` or
  `"off"`.

Presets under a language omit `when` and inherit availability. Tools under
`lang.<id>.*` get an assertion that the category is available when enabled.

`categoryPolicy = "javascript-or-typescript"` lets a shared JS/TS leaf inherit
when either language is on.

`stdlib.categories.policy.effectiveAvailable id auto cfg` applies the same
rule to your own predicate. `mkPolicy` builds a policy record.

## Overlays (Form A and Form B)

The pin tree is closed. A repo adds paths with the `categories` argument of
`lib.devenv.load`: a path to a `.nix` file (function receives `lib` and
`stdlib`) or an attrset.

**Form A** - a tree:

```nix
# categories.nix
{
  lang.python.spikes.lab.description = "Python spike tools.";
}
```

**Form B** - `{ tree, policies }` with overlay-local policy ids:

```nix
{ stdlib }:
{
  tree.rnd.lab.categoryPolicy = "rl-training";
  policies.rl-training = stdlib.categories.policy.mkOverlayPolicy {
    message = "RL training env required";
    available = cfg: cfg.myProject.rlLab.enable or false;
  };
}
```

Overlay node fields: `cardinality` (default `bundle`), `description`,
`categoryPolicy`, `tools` (default `[ ]`), any other attribute = child node.

Rules:

- An overlay may only **add children** under a pin node. Setting a field on
  a pin node (`harness.cardinality = "any-of"`) or a path ending at one
  (`lang.python = { }`) fails with a collision error.
- Overlay policy ids cannot contain a dot and cannot reuse a pin id.
- `policies` values must be built by `mkOverlayPolicy`.
- A Form A root named `tree` or `policies` must be written as Form B.
- A tool binds every `categoryPolicy` on its category path. Its own
  `categoryPolicy` wins; `false` unbinds.
- Overlay-only paths are not reported as unused categories.

## Must-pick

Zero enabled tools is valid by default. Must-pick makes zero fail on
`exactly-one` nodes under the languages/fixtures you name:

```nix
stdlib.categories.mustPick.languages = [ "python" ];  # or "all"
stdlib.categories.mustPick.fixtures = "all";           # devenv services.* ids
```

It only applies while the language/service is available. Unknown ids fail
load. The pin has no exactly-one nodes under `lang.*`, so must-pick acts on
nodes you add with an overlay.

## Category registry

`stdlib.categories.categoryRegistry`:

| Option | Effect |
| --- | --- |
| `autofill` | Add every loaded tool's name to its node, after hand-listed names. |
| `requireCensus` | Fail when a loaded tool is missing from its node. |

`stdlib.categories.categoryRegistry.nodes` is the effective read-only map.
Most catalog tools are not hand-listed, so turn on both together:

```nix
stdlib.categories.categoryRegistry = {
  autofill = true;
  requireCensus = true;
};
```

## Warnings

`stdlib.categories.warnings` warns when an available language/service is
unused (no enabled tool under it, no applied preset):

```nix
stdlib.categories.warnings.enable = false;   # opt out
stdlib.categories.warnings.strict = true;    # warn -> fail
```

Unrelated participation warns when a leaf sets `categoryPolicy` from outside
its usual paths. Silence one policy with
`stdlib.categories.policies.<id>.unrelatedParticipation.warn = false`, or all
with `stdlib.categories.warnings.unrelatedParticipation.enable = false`.
These stay warnings under `strict`.

## Obligations

An obligation is a capability a project must cover: `<family>.<capability>`.
`stdlib/obligations.nix` holds the table. Each entry has an `applies`
predicate over config (always, or when a language is on).

An obligation holds when any of these is true:

1. A leaf that lists it under `provides` is on (preset applied, tool or
   catalog linter enabled).
2. `stdlib.policy.<family>.<capability>.providedBy = [ "<what and where>" ];`
3. `stdlib.policy.<family>.<capability>.waiver = "<non-empty reason>";`

Otherwise load fails with one message naming every open id and the loaded
leaves that can cover it.

Families at the pin: `ci`, `nix`, `commit`, `secrets`, `shell`, `data`,
`actions`, `text`, `hygiene`, `docs`, `python`, `rust`, `go`, `javascript`,
`typescript`, `supply`.

Adding an obligation (upstream): add an `obligation` entry to `all` in
`stdlib/obligations.nix` with its `applies` rule and description, ensure at
least one framework leaf provides it, update
`tests/unit/stdlib/obligations.nix`, and document it in
`docs/content/stdlib.md`.

`stdlib.obligations.checkProvides { what, file } provided` throws on ids that
are not obligations.

## Linter catalog (upstream)

`stdlib/linters.nix` is the cross-cutting check catalog behind
`linters.<name>.enable`:

```nix
nixfmt = mkTreefmt "nixfmt" false "Format Nix." // covers [ "nix.format" ];
gitleaks = mkPrek false "Detect secrets." (covers [ "secrets.scan" ]);
```

- `backend = "treefmt"` -> wired through devenv's treefmt integration.
- `backend = "prek"` -> git-hooks / prek residual.
- `provides` lists obligation ids covered while enabled.

Language-specific formatters stay as `tools/lang/*/linters` leaves, not in
this catalog.

## Policy quick reference

```nix
# Force a language on/off regardless of languages.<id>.enable
stdlib.categories.policies.python.mode = "off";

# Declare external coverage / waive
stdlib.policy.docs.link-check.providedBy = [ "lychee job in ci.yml" ];
stdlib.policy.docs.link-check.waiver = "no docs site until Q3";

# Custom category + custom policy (Form B)
categories = {
  tree.rnd.lab.categoryPolicy = "rl-training";
  policies.rl-training = stdlib.categories.policy.mkOverlayPolicy {
    message = "RL lab required";
    available = cfg: cfg.myProject.rlLab.enable or false;
  };
};
```
