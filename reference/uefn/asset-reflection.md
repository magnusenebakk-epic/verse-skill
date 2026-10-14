# Asset Reflection — how UEFN assets become Verse API

Every UEFN project generates an `Assets.digest.verse` reflecting Content Browser assets into Verse classes and constants. This is how you reference materials, meshes, particle systems, prefabs, WBP widgets, textures, sounds and animations from code — and the digest is the only reliable way to learn the generated names and shapes.

> **Digest = source of truth.** Open your project's `Assets.digest.verse` (see `toolchain.md`); it regenerates per build, and a published island keeps a separate `<Project>-Published-Assets` snapshot digest alongside the working one.

## Overall shape

- **Content Browser folders are modules**, mirrored as nested `module:` blocks; assets at the content root land at digest file-root. This is why an asset folder named `UI` or `Towers` collides with any code identifier of the same name (`../gotchas.md` → Mutability & bindings).
- **Everything is `<scoped {/youraccount@fortnite.com/Project}>`** — package-private, usable from your Verse code but never publishable in a public API signature. Projects not claimed by an account/team show the placeholder `<scoped {/invaliddomain/Project}>`.
- Two artifact kinds per asset, often **paired**: a plain constant `X_asset:some_type = external {}` (pass to APIs taking the asset *value* type) and/or a generated `X := class(...)` (instantiate/configure in code). `external {}` means "value provided by the engine".
- **`@import_as("/Project/Path/BP_X.BP_X_C")`** binds a generated class to its Blueprint class — informational; you use the Verse name.
- **Auto-qualified names**: when reflection would collide with a sibling (e.g. a material named `MatID_1` next to mesh slots also named `MatID_1`), the digest declares it qualified — `var (/Project/Assets/Pickaxe/SomeMesh:)MatID_1<public>:material`. Copy the qualified form at *every* use, exactly as printed (same rule as `../gotchas.md` qualification).

## Reflection shapes by asset kind

| Asset | Generates | Members |
|---|---|---|
| **Material (instance or parent)** | `M_X := class<scoped{...}>(material)` | each overridable parameter → `@editable var Param<public>:t = external {}`; scalar→`float`, vector→`color`, texture→`texture`. Parameterless materials get an empty body. |
| **Static mesh** | `SM_X_asset:mesh = external {}` **and** `SM_X := class<final>(mesh_component)` | material slots → `@editable var SlotName<public>:material` (often auto-qualified, see above) |
| **Niagara system** | `NS_X_asset:particle_system = external {}` **and** `NS_X := class<public>(particle_system_component)` | each exposed `User.` Niagara parameter → `@editable var Param<public>:t` (runtime-settable; types under *Particles* below) |
| **Entity prefab** | `EP_X := class<final><concrete>(entity)` (empty body) **and** `EP_X_asset:entity_prefab = external {}` | none — instantiate `EP_X{}` and `Parent.AddEntities(array{...})` |
| **Widget Blueprint (WBP/UMG)** | `UW_X := class(widget)` | exposed Blueprint variables → `var X<public>:t` (Text→`message`, bool→`logic`, LinearColor→`color`, float/texture/material as-is). Blueprint functions and BP events don't reflect. For interactivity, add an `event`-typed Verse field (see *Widget Blueprint Verse fields* below) or read state back via `logic` vars (`WasClicked`-style). |
| **Sound (audio asset setup)** | `X := class<final><public>(sound_component)` | `@editable var PitchBase/PitchRandomSpread:float`, `var Sounds:[]sound_wave` |
| **Texture** | `T_X:texture = external {}` constant | — |
| **Animation sequence** | `X:animation_sequence = external {}` constant | — |

## Using reflected assets

- **Materials**: instantiate the generated class with an archetype and mutate params with `set` — `Mat := M_Highlight{}` … `set Mat.ValidColor = NamedColors.Green` — then apply: on a Scene Graph mesh, assign the reflected slot var (`set MyMesh.MatID_1 = Mat`, or bind at construction); on a `creative_prop`, `Prop.SetMaterial(Mat, ?Index)`. The base `material`/`particle_system`/`animation_sequence` classes are `<epic_internal>` — only reflected subclasses/constants give you values.
- **Meshes**: the `_asset:mesh` constant feeds `creative_prop.SetMesh` and `mesh`-typed `@editable`s; the `mesh_component` subclass is what you `AddComponents` to an entity.
- **Particles**: `SpawnParticleSystem(NS_X_asset, Position, ...)` (`/UnrealEngine.com/Assets`) for fire-and-forget; add the `particle_system_component` subclass to an entity for a configured, controllable emitter (`Play`/`Stop`). Its `User.` parameter vars are public and **creators can set them at runtime** (`set MyNS.Param = V`) — the generated setter pushes the value to Niagara; there is no creator-callable `SetVariable*` API, so the reflected var is the only route. Reflected types: `logic`, `int`, `float`, `vector2`, `vector3`, `color`, `?material`, `?texture`, and arrays of the non-asset ones.
- **WBP widgets**: construct via archetype (set the exposed vars) and add like any widget (`player_ui.AddWidget`, container slots — `../apis/ui.md`).
- **Textures**: `texture_block.SetImage(T_X)`, `has_icon`, `@editable` texture fields. **Animations**: feed `PlaySkeletalAnimation` / `PlayAnimation` (`../apis/scene-graph.md`, `../apis/characters-combat.md`).

## Widget Blueprint Verse fields

**Verse fields** are declared on the widget blueprint (in the widget editor; through the MCP, `VerseFieldsToolset`, see `editor-mcp.md`) and bound there to widget properties, e.g. a text's `Text` or an image's `RenderOpacity`. Verse sets the field, and the binding drives the widget.

- **Field types** (as listed on 42.30): `bool` (→ `logic`), `int`, `float`, `string`, `message`, `color`, `color_alpha`, `texture`, `material`, `event`. An `event` field takes at most one parameter, of type `bool`, `int` or `float`.
- **Generated shape** (measured on 42.30):

```verse
my_wbp<scoped {/youraccount@fortnite.com/Project}> := class(widget):
    var ScoreLabel<public>:message = external {}
    var BarOpacity<public>:float = external {}
    var<public> Count<public>:int = external {}
    OnClicked<public>:event(tuple(int)) = external {}
```

- Value fields are `var`s; a field given public write access reflects as `var<public>`. All of them were settable from another module of the same project.
- **Event fields do reflect** (unlike Blueprint event dispatchers), as a plain `event(tuple(...))` field. `N := Hud.OnClicked.Await()` returns the tuple, so index it (`N(0)`); interpolating `"{N}"` is 3509.
- **Module:** the class lives in the module of its Content folder (the same module as Verse files in that folder) and is `<scoped>` to the project.
- **Create → set fields → add** (the same calls compiled on 42.30; not run in a session):

```verse
MsgScore<localizes>(Score:int):message = "Score: {Score}"

ShowScore(Player:player, Score:int):void =
    if (PlayerUI := GetPlayerUI[Player]):
        Hud := my_wbp{}
        set Hud.ScoreLabel = MsgScore(Score)
        set Hud.BarOpacity = 0.5
        PlayerUI.AddWidget(Hud)
```

## Gotchas

- **Invalid identifiers are silently skipped.** A parameter/property whose name isn't a valid Verse identifier does not reflect; the digest records it in an embedded comment: `<#> MI_Arch contain properties that were not reflected. Some parameters ... were skipped due to being an invalid identifier: 'NormalMap Strength'`. Spaces and auto-generated GUID-suffixed material slots (`'Mesh-acb755bf-...-material_0'`) are the usual culprits. Fix: rename the parameter/slot in the editor to a plain identifier, rebuild, re-check the digest.
- **Widget Verse fields don't reflect until the widget editor has been opened once** (measured on 42.30). Two rounds of compile, save and `BuildAll` left the class empty in the digest, and Verse failed with "Unknown member `ScoreLabel` in `my_wbp`". Opening the blueprint in the widget editor, then compiling, saving and rebuilding, made the fields appear. Before reflection the digest showed only a `my_wbp_entity := class<final>(entity)` stub.
- **A "missing" param usually means a stale digest or a skipped identifier** — check the `<#>` comments before assuming the API doesn't exist, and regenerate digests after any asset change (`toolchain.md`).
- **Reflected classes are code-constructible but editor-authored** — you can't add fields or override members; treat the generated class as a value type you configure.
- **`@editable` on reflected vars cuts both ways**: a reflected component subclass placed via the editor exposes those params in the details panel, so a designer can override what your code assumes.
