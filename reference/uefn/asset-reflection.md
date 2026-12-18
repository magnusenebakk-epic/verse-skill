# Asset Reflection — how UEFN assets become Verse API

Every UEFN project generates an `Assets.digest.verse` reflecting Content Browser assets into Verse classes and constants. This is how you reference materials, meshes, particle systems, prefabs, WBP widgets, textures, sounds and animations from code — and the digest is the only reliable way to learn the generated names and shapes.

> **Digest = source of truth.** Open your project's `Assets.digest.verse` (see `toolchain.md`; the folder and file are `Digests\<name>-Assets\<name>-Assets.digest.verse`, where `<name>` is the project name or a GUID); it regenerates per build, and a published island keeps a separate `<Project>-Published-Assets` snapshot digest alongside the working one.

## Overall shape

- **Content Browser folders are modules**, mirrored as nested `module:` blocks; assets at the content root land at digest file-root. This is why an asset folder named `UI` or `Towers` collides with any code identifier of the same name (`../gotchas.md` → Mutability & bindings).
- **Everything is `<scoped {/youraccount@fortnite.com/Project}>`** — package-private, usable from your Verse code but never publishable in a public API signature. A project with no Verse domain assigned reflects under the placeholder `/InvalidDomain/<Project>`, in the `# Verse path:` line, the module import paths and the scope (`<scoped {/InvalidDomain/<Project>}>`); importing by that path: `toolchain.md` → Project & module layout.
- Two artifact kinds per asset, often **paired**: a plain constant `X_asset:some_type = external {}` (pass to APIs taking the asset *value* type) and/or a generated `X := class(...)` (instantiate/configure in code). `external {}` means "value provided by the engine".
- **`@import_as("/Project/Path/BP_X.BP_X_C")`** binds a generated class to its Blueprint class — informational; you use the Verse name.
- **Auto-qualified names**: when reflection would collide with a sibling (e.g. a material named `MatID_1` next to mesh slots also named `MatID_1`), the digest declares it qualified — `var (/Project/Assets/Pickaxe/SomeMesh:)MatID_1<public>:material`. Copy the qualified form at *every* use, exactly as printed (same rule as `../gotchas.md` qualification).

## Reflection shapes by asset kind

| Asset | Generates | Members |
|---|---|---|
| **Material** | `M_X := class<scoped{...}>(material)` | each overridable parameter → `var Param<public>:t = external {}`; scalar→`float` and vector→`color` (both `@editable`), texture→`texture` (no attribute). Parameterless materials get an empty body. |
| **Material instance** | `MI_X := class<scoped{...}>(M_X)`, a subclass of its parent material's class, when the parent is a project material in the instance's folder or a folder above it, or a material from outside the project (the digest then generates the parent's class in a top-level `ExternalParent_<Plugin>` module and adds a `using` for it); with a project parent in another branch of the folder tree, `MI_X := class<scoped{...}>(material)` | subclass form: the parameters the instance overrides → `var Param<override>:t = external {}`, the others inherited. `class(material)` form: its parameters declared afresh as `var Param<public>:t`, and no subtype relation to the parent's class. |
| **Static mesh** | `SM_X_asset:mesh = external {}` **and** `SM_X := class<final>(mesh_component)` | material slots → `@editable var SlotName<public>:material` (often auto-qualified, see above) |
| **Skeletal mesh** | `SK_X_asset:mesh = external {}` **and** `SK_X := class<final>(mesh_component)`, in a project with skeletal meshes enabled as Scene Graph components (Project Settings → Experimental Access → **Use Skeletal Meshes as Mesh Components**) | material slots, as for a static mesh. The class is the same with Scene Graph Animation on or off. |
| **Niagara system** | `NS_X_asset:particle_system = external {}` **and** `NS_X := class<scoped{...}>(particle_system_component)` | each exposed `User.` Niagara parameter → `@editable var Param<public>:t` (runtime-settable; types under *Particles* below) |
| **Entity prefab** | `EP_X := class<concrete>(entity)` (empty body; a prefab derived from another prefab or template names that class instead of `entity`) **and** `EP_X_asset:entity_prefab = external {}` | none — instantiate `EP_X{}` and `Parent.AddEntities(array{...})` |
| **Widget Blueprint (WBP/UMG)** | `UW_X := class(widget)` | exposed Blueprint variables → `var X<public>:t` (Text→`message`, bool→`logic`, LinearColor→`color`, float/texture/material as-is). Blueprint functions and BP events don't reflect. For interactivity, add an `event`-typed Verse field (see *Widget Blueprint Verse fields* below) or read state back via `logic` vars (`WasClicked`-style). |
| **Sound (audio asset setup)** | `X := class<final><public>(sound_component)` | `@editable var PitchBase/PitchRandomSpread:float`, `var Sounds:[]sound_wave` |
| **Texture** | `T_X:texture = external {}` constant | — |
| **Animation sequence** | `A_X:animation_sequence = external {}` constant. With the Scene Graph Animation project setting on (`island-and-publishing.md` → Project Settings that Verse depends on): `A_X := class<final><concrete>(skeletal_animation)` **and** the constant, renamed `A_X_asset:animation_sequence = external {}` | class form: `IsLooping<public>:logic = external {}`, set in the archetype (`A_X{IsLooping := true}`) |

## Using reflected assets

- **Materials**: instantiate the generated class with an archetype and mutate params with `set` — `Mat := M_Highlight{}` … `set Mat.ValidColor = NamedColors.Green` — then apply: on a Scene Graph mesh, assign the reflected slot var (`set MyMesh.MatID_1 = Mat`, or bind at construction); on a `creative_prop`, `Prop.SetMaterial(Mat, ?Index)`. The base `material`/`particle_system`/`animation_sequence` classes are `<epic_internal>` — only reflected subclasses/constants give you values.
- **Meshes**: the `_asset:mesh` constant feeds `creative_prop.SetMesh` and `mesh`-typed `@editable`s; the `mesh_component` subclass is what you `AddComponents` to an entity.
  - The built-in `/UnrealEngine.com/BasicShapes` components (`cube`, `sphere`, `plane`, `cone`, `cylinder`) have empty bodies: no material slot, so no custom material (a tint, a translucent ghost).
  - For a shape that takes a material, use a static mesh asset: imported, or generated in the editor with Geometry Script from Python (`unreal.GeometryScript_Primitives.append_box`/`append_cylinder`/`append_cone` into an `unreal.DynamicMesh`, then `unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh`). A mesh made that way reflects with a `Material_0` slot (seen in the 44.10 editor; running Python: `editor-mcp.md`).
- **Particles**: `SpawnParticleSystem(NS_X_asset, Position, ...)` (`/UnrealEngine.com/Assets`) for fire-and-forget; add the `particle_system_component` subclass to an entity for a configured, controllable emitter (`Play`/`Stop`). Its `User.` parameter vars are public and **creators can set them at runtime** (`set MyNS.Param = V`) — the generated setter pushes the value to Niagara; there is no creator-callable `SetVariable*` API, so the reflected var is the only route. Reflected types: `logic`, `int`, `float`, `vector2`, `vector3`, `color`, `?material`, `?texture`, and arrays of the non-asset ones.
- **WBP widgets**: construct via archetype (set the exposed vars) and add like any widget (`player_ui.AddWidget`, container slots — `../apis/ui.md`).
- **Textures**: `texture_block.SetImage(T_X)`, `has_icon`, `@editable` texture fields. **Animations**: `animation_sequence` constants feed `play_animation_controller.Play`/`PlayAndAwait` (`/Fortnite.com/Animation/PlayAnimation`, `../apis/characters-combat.md`) and `fort_ability_animation_element_span.AnimationSequence`. The experimental `entity.PlaySkeletalAnimation` takes an instance of the reflected `skeletal_animation` class (`A_X{}`), **not** the `animation_sequence` constant, so it needs the Scene Graph Animation setting (`../apis/scene-graph.md` → Skeletal animation).

## Widget Blueprint Verse fields

**Verse fields** are declared on the widget blueprint and bound there to widget properties, e.g. a text's `Text` or an image's `RenderOpacity`. Verse sets the field, and the binding drives the widget. Adding fields, binding them and building the widget: `widget-authoring.md`.

- **Field types** (as listed on 42.30): `bool` (→ `logic`), `int`, `float`, `string`, `message`, `color`, `color_alpha`, `texture`, `material`, `event`. An `event` field takes at most one parameter, of type `bool`, `int` or `float`.
- **Generated shape** (44.10 digest):

```verse
WBP_Hud<scoped {/youraccount@fortnite.com/Project}> := class((/UnrealEngine.com/Temporary/UI:)widget):
    var ScoreLabel<public>:message = external {}       # field with a default
    var Count<public>:int = external {}
    var BarOpacity<public>:float                       # field declared without a default
    var BarFill<public>:material
    OnPlayClicked<public>:event(tuple()) = external {} # event field without a parameter
```

- Value fields are `var`s, settable from another module of the same project; a field given public write access reflects as `var<public>` (measured on 42.30).
- **A field without a default is required**: every archetype must give it (`WBP_Hud{BarOpacity := 0.0, BarFill := MI_Bar{}}`; 3600 otherwise, `../language/classes.md`). A `float` or `material` field added with an empty default reflects that way; a field given a default (an `int` with `0`) reflects with `= external {}`. `message` and `event` fields always reflect with `= external {}`.
- **`_entity` form:** when every field has a default, the digest also declares `WBP_Hud_entity := class<final>(entity)` with the same public fields. Otherwise it is left out, with the comment "Entity reflection for WBP_Hud was skipped: one or more variables have no default value, but entity subclasses must be <concrete>". A blueprint with `event` fields got that comment although all its fields showed `= external {}`.
- **Event fields do reflect** (unlike Blueprint event dispatchers), as a plain `event(tuple(...))` field: `event(tuple())` without a parameter, `event(tuple(int))` with an `int` one (that form measured on 42.30). Awaiting it, `N := Hud.OnPicked.Await()`, returns the tuple, so index it (`N(0)`); interpolating `"{N}"` is 3509. Subscribing: `../apis/ui.md` → Widget blueprints.
- **Module:** the class lives in the module of its Content folder (the same module as Verse files in that folder) and is `<scoped>` to the project.
- **Create → set fields → add** (seen in the 44.10 editor):

```verse
using { /Verse.org/Simulation }
using { /UnrealEngine.com/Temporary/UI }

MsgScore<localizes>(Score:int):message = "Score: {Score}"

ShowScore(Player:player, Score:int):void =
    if (PlayerUI := GetPlayerUI[Player]):
        Hud := WBP_Hud{BarOpacity := 0.5, BarFill := MI_Bar{}}    # the fields without a default
        set Hud.ScoreLabel = MsgScore(Score)
        PlayerUI.AddWidget(Hud)
```

## Gotchas

- **Invalid identifiers are silently skipped.** A parameter/property whose name isn't a valid Verse identifier does not reflect; the digest records it in an embedded comment: `<#> MI_Arch contain properties that were not reflected. Some parameters ... were skipped due to being an invalid identifier: 'NormalMap Strength'`. Spaces and auto-generated GUID-suffixed material slots (`'Mesh-<guid>-material_0'`) are the usual culprits. Fix: rename the parameter/slot in the editor to a plain identifier, rebuild, re-check the digest.
- **A new asset reflects only after it is saved.** Until then the build warns "'…/SM_X' has unsaved changes; Verse code that references its assets may not build until it is saved" and its reflected class does not exist yet. Save the asset or its folder, then rebuild. The same holds for a new prefab that Verse refers to. Field changes on a widget blueprint that already reflects are different: they reach the next build unsaved (`widget-authoring.md` → Verse fields).
- **Widget Verse fields don't reflect until the widget editor has been opened once** (measured on 42.30; confirmed on 44.10 for a blueprint created through the editor tools). Compiling, saving and `BuildAll` leave the class empty in the digest, and Verse fails with "Unknown member `ScoreLabel` in `WBP_Hud`". Open the blueprint in the widget editor, then compile, save and rebuild (the tool sequence: `widget-authoring.md` → Verse fields).
- **A "missing" param usually means a stale digest or a skipped identifier** — check the `<#>` comments before assuming the API doesn't exist, and regenerate digests after any asset change (`toolchain.md`).
- **Reflected classes are code-constructible but editor-authored** — you can't add fields or override members; treat the generated class as a value type you configure.
- **`@editable` on reflected vars cuts both ways**: a reflected component subclass placed via the editor exposes those params in the details panel, so a designer can override what your code assumes.
