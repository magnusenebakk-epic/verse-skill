# Scene Graph (entity / component model)

The modern UEFN object model, in `/Verse.org/SceneGraph` (+ `/Verse.org/Simulation`). Replaces the older `creative_device`-centric style with **entities** that hold **components**. Lifecycle hooks have the default effects (`transacts|no_rollback`); signalling and spawn/branch are no_rollback too (see `../language/effects.md`).

## Entities & prefabs

`entity` (`/Verse.org/SceneGraph`) is the base world object: `class<concrete><unique><transacts><castable>(has_tags, origin)` — hierarchical, identity-comparable, castable, carries **tags**, and is itself an `origin` (its `GetTransform()` returns its global transform). A class that derives from `entity` is a **prefab** — usually authored in the editor and surfaced in `Assets.digest.verse`, but you can also subclass in code (e.g. marker bases `marker_base := class<castable>(entity){}`).

> Convention: keep logic in **components**, not in the entity subclass. Prefabs should be thin; behavior is composed from components so you can restructure prefabs without refactoring class hierarchies.

Client streaming enums exist (`entity_streaming_policy`: `Spatial`/`NonSpatial`/`Persistent`; `children_streaming_policy`: `Atomic`/`Discrete`) — no Verse API consumes them (editor-side config).

Entity methods:

```verse
Entity.GetParent[]                         # <reads><decides>:entity
Entity.RemoveFromParent()                  # detach (runs children's OnEnd/OnRemoving)
Parent.AddEntities(array{Child1, Child2})  # attach children (re-parents if needed)
Entity.GetEntities()                       # <reads>:[]entity  (direct children only)
Entity.GetComponent[some_component]        # <reads><decides>:some_component
Entity.GetComponents()                     # <reads>:[]component
Entity.AddComponents(array{Comp1, Comp2})  # add components
Entity.IsInScene[]                         # <decides><reads>; fails once it or an ancestor is removed — check a kept reference before use
Entity.GetGlobalTransform() / SetGlobalTransform(T)   # Get falls back to first parent transform; server Set auto-creates a transform_component (see client-prediction.md for client writes)
Entity.GetLocalTransform()  / SetLocalTransform(T)    # GetLocal: identity if no transform_component
Entity.GetOrigin[] / SetOrigin(O) / ResetOrigin()      # alternate origin (default = parent): pass another entity directly, or entity_origin{Entity := E}
Entity.GetSimulationEntity[]               # root entity of the experience (<transacts><decides>; fails if not in the scene)
Entity.SetPresentableToPlayers(?[]player)  # per-player visibility; false = everyone, array{} = no one
Entity.GetPresentableToPlayers()           # <transacts>:?[]player
# tags (has_tags; the old tag API tag_view/tag_search_criteria is deprecated):
Entity.AddTag(SomeTag) -> tag_key          Entity.RemoveTag[Key]   Entity.RemoveAllTags[tag_type]
Entity.RemoveAllTagsExcept[tag_type or tag_types]
Entity.ContainsTag[tag_type]   Entity.ContainsAnyTag[tag_types]   Entity.ContainsAllTags[tag_types]
```

**Mutators with no effect specifier are `no_rollback`**: `AddEntities`, `AddComponents`, `RemoveFromParent`, `RemoveFromEntity`, `SendUp`/`SendDown`, `SetPresentableToPlayers`, `Enable`/`Disable` on built-in components, keyframed `SetKeyframes`/`Play`/`Pause`/`Stop`. Call them from default-effect code (hooks, `OnSimulate`, event handlers), never from `<transacts>`/`<decides>` bodies or failure contexts (3512).

**`<predicts>`** on a Scene Graph signature means client-predicted code may call it, and ordinary callers are unaffected: the list of marked APIs is in `../language/effects.md` → `<predicts>`, and running your own code on clients is in `client-prediction.md`.

**Handles** — `entity_handle` (`GetEntity[]`) and `component_handle(t)` (subclass; `GetComponent[]:t`) refer to an entity/component *without granting access*; both getters are `<decides><reads>` and fail if the target isn't accessible. You get them from APIs (hit results' `mesh_part_handle`s below, `/Verse.org/Perception` detection events (experimental)); `MakeEntityHandle(Target)` (experimental) builds one.

`GetComponent` is `<decides><reads>` (fails if absent) — use it in a failure context: `if (M := Entity.GetComponent[mesh_component]):`. **No phase gating** (despite the digest comment): it returns any present sibling, whatever phase that sibling is in. Phases are entity-wide and lockstep — in `OnAddedToScene` all siblings are Initialized but only *earlier* siblings have run `OnAddedToScene`; in `OnBeginSimulation` all siblings have finished `OnAddedToScene` and earlier siblings are already simulating. So state a sibling needs in its `OnBeginSimulation` belongs in your `OnAddedToScene`.

## Component

```verse
my_component<public> := class<final_super>(component):
    @editable var Speed:float = 100.0

    OnBeginSimulation<override>():void =
        (super:)OnBeginSimulation()
        # subscribe to events, set up state
```

- Subclass with **`<final_super>`** (required to be addable to an entity — guarantees it derives directly from `component`). Further subclassing of *your* component is fine without `<final_super>`.
- **Presets by subclass.** A subclass of your component can give inherited `@editable` fields new defaults with `<override>`, object-valued fields included: `my_tower_rules_component := class(my_rules_component)` with `Profile<override>:my_profile = my_profile{Rules := array{my_cost_rule{}}}`. Added in the editor, the subclass shows those defaults as its own instanced objects (seen in the 44.10 editor). Rule: `../language/classes.md` → Inheritance and `<override>`.
- **Interfaces.** A component can implement your own interfaces: `my_sensor_component := class<final_super>(component, my_sensor)`. Declared as `my_sensor := interface<castable>(p_interface)`, it is found by interface with the `GetDescendantComponentsWithInterface` helper (Hierarchy queries below; `../patterns.md` §10).
- **`@editable` object fields are per instance.** A class-typed field with a default object (`@editable Wallet:my_wallet = my_wallet{}`) gets its own object on every placed instance of a prefab and on every `Prefab{}` spawn. Nothing is shared through the prefab, so mutable state inside it is per entity (measured on a 44.10 Launch Session).
- **One component per subclass-group per entity.** Only one `light_component` (any subtype) on an entity; use multiple entities for multiple lights. `AddComponents` with a duplicate group member skips it with only a log warning — no failure, no error.
- `component` is `<abstract><unique><castable>`. From inside, `Entity` is the parent entity (always present after construction). **Constructing a component in code requires supplying it** (`my_comp{ Entity := E, ... }` then `E.AddComponents(array{...})` on that same entity) — components cannot move between entities, and a removed component can only be re-added to its original entity.

### Lifecycle (override; always call `(super:)`)

```
OnAddedToScene            # in the scene; component queries are valid now
  OnBeginSimulation       # set up TickEvents/subscriptions that must complete synchronously
    OnSimulate <suspends> # async update logic (loops); cancelled before OnEndSimulation
  OnEndSimulation         # cancel cached cancelables here
OnRemovingFromScene       # final teardown
```

All are `<native_callable>` with the default effects (`transacts|no_rollback`): they may read/write fields, allocate and call `<transacts>` code, but can't be called from `<transacts>`/`<computes>` code or failure contexts; `OnSimulate` adds `<suspends>`. `OnSimulate` is where the component's behavior over time lives: await events and let structured concurrency (`race`/`sync`/sequencing) play the gameplay out — **not** a polling tick loop (see `../patterns.md` §1). **Always call `(super:)`** — first in begin hooks (`OnAddedToScene`/`OnBeginSimulation`), last in end hooks (`OnEndSimulation`/`OnRemovingFromScene`). Skipping it is functionally harmless when deriving from `component` directly but logs a "Super method chain is broken" warning (no compiler diagnostic); when deriving from an intermediate class with its own lifecycle logic the super call is load-bearing. `RemoveFromEntity()` removes a component (flows `OnEndSimulation`→`OnRemovingFromScene`). Predicates `IsInScene[]`, `IsSimulating[]` (`<reads><decides>`).

Typical subscription lifecycle for an entity with a mesh:

```verse
using { /Verse.org/SceneGraph }

overlap_listener := class<final_super>(component):
    var Subs<private>:[]cancelable = array{}

    OnBeginSimulation<override>():void =
        (super:)OnBeginSimulation()
        if (Mesh := Entity.GetComponent[mesh_component]):
            set Subs += array{Mesh.EntityEnteredEvent.Subscribe(OnEntered)}

    OnEntered(Who:entity):void = {}

    OnEndSimulation<override>():void =
        for (Handle : Subs) { Handle.Cancel() }
        set Subs = array{}
        (super:)OnEndSimulation()
```

## Runtime facts (server, rounds, spawning)

- **Creator code runs on the server.** Lifecycle hooks, `OnSimulate` and class-body init run only there; a creator `OnReceive` override never runs on clients. The exception is `<predicts>` code: a `<predicts>` handler subscribed to an input event or a tick event also runs on clients (`client-prediction.md`).
- **Edit session → game → rounds:**
  - Placed entities simulate during the edit session, so their lifecycle (incl. `OnBeginSimulation`) runs then. At Start Game the **same instance continues** — the lifecycle does **not** rerun (measured on a 42.30 Launch Session).
  - At round end level components get `OnEndSimulation` (measured on a 42.30 Launch Session), and the next round has a **fresh component**: `OnBeginSimulation` and `OnSimulate` run again, fields are back to defaults and the old one's tasks have stopped (confirmed on a 44.10 Launch Session). Runtime-spawned entities are removed at round end.
  - So: reset/derive state in `OnBeginSimulation`, gate gameplay on round start, and don't expect component fields to survive rounds (cross-round state: `../patterns.md` §4).
- **`AddComponents`/`AddEntities` are synchronous**: Initialize→AddedToScene→BeginSimulation run phase-locked across the batch, and each `OnSimulate` runs to its first suspend before the call returns. A reentrant call from a hook only reaches the current phase; under a parent that isn't in the scene only Initialize runs.
- **Reparenting**: `AddEntities` on an already-parented entity moves it (removes and re-adds the same instances, so end then begin hooks run again). The **first add keeps the entity's LOCAL transform**; reparenting an entity that has already been in a scene **keeps its GLOBAL transform**.
- **Spawning a prefab at a position**: give the prefab's root a `transform_component` in the editor, and call `SetGlobalTransform` before `AddEntities` and again after it (the first add keeps the local transform, above). Prefabs created with the editor MCP's `CreatePrefab` have no `transform_component` on their root; an instance placed in a level gains one. Spawned without one and transformed only after the add, such prefabs showed at the world origin for the player; with both changes they appeared in place (measured on a 44.10 Launch Session).
- **Server tick ≈ 30 Hz** (`../uefn/debugging.md` → Networking expectations).

## Hierarchy queries — return **generators**

On any `entity` (and there are component/tag variants):

```verse
Entity.FindDescendantEntities(entity_type)            # generator(entity_type)
Entity.FindDescendantComponents(component_type)        # generator(component_type)
Entity.FindDescendantEntitiesWithComponent(comp_type)  # generator(entity)
Entity.FindDescendantEntitiesWithTag(tag_type)         # generator(entity)
Entity.FindAncestorEntities(entity_type)               # generator(entity_type)
Entity.FindAncestorComponents(component_type)          # generator(component_type)
Entity.FindAncestorEntitiesWithComponent(comp_type)    # generator(entity)
Entity.FindAncestorEntitiesWithTag(tag_type)           # generator(entity)
```

`FindDescendant*` **include** the starting entity (exception: `FindDescendantEntitiesWithTag` from the simulation entity excludes the simulation entity itself); `FindAncestor*` **exclude** it. Result order is unspecified. They return **`generator(t)`** (lazy, single-iteration). To take one: `first{ X : Gen }`. To materialize: `for (X : Gen) { X }`.

**Cost:** a descendant query visits everything below its start, so one from the simulation entity walks the whole scene, which is thousands of entities in a large level. Never run one per tick or per step of a loop: query once and cache the result, or link the objects (a small component on the child that points back at its owner).

```verse
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation/Tags }

my_manager_tag := class(tag){}
my_manager := class<final_super>(component){}

(InEntity:entity).GetMyManager()<transacts><decides>:my_manager =
    Sim := InEntity.GetSimulationEntity[]
    MgrEntity := first{ E : Sim.FindDescendantEntitiesWithTag(my_manager_tag) }
    MgrEntity.GetComponent[my_manager]
```

> **Convenience helpers are usually utils-file extensions, not engine APIs.** Calls like `entity.GetFirstDescendantComponent[type]` and `entity.GetDescendantComponentsWithInterface(some_iface)` are thin extension methods written on top of the engine's `Find*` generators. Typical definitions:
> ```verse
> (E:entity).GetFirstDescendantComponent(ct:castable_subtype(component))<transacts><decides>:ct =
>     first{ C : E.FindDescendantComponents(ct) }
> p_interface := interface{}   # empty marker base so interfaces can be a castable_subtype
> (E:entity).GetDescendantComponentsWithInterface(iface:castable_subtype(p_interface))<transacts>:[]iface =
>     for (C : E.FindDescendantComponents(component), IF := iface[C]) { IF }
> ```
> See `../patterns.md` for the full set of these idiomatic helpers.

## Scene events

A lightweight message bus distinct from `listenable` events:

```verse
using { /Verse.org/SceneGraph }

my_event<public> := class(scene_event):
    Payload<public>:int

receiver_component := class<final_super>(component):
    Send():void =
        Entity.SendUp(my_event{Payload := 5})

    OnReceive<override>(SceneEvent:scene_event):logic =
        if (Received := my_event[SceneEvent]):
            Print("Payload {Received.Payload}")
            true
        else:
            false
```

`Entity.SendUp` visits this entity's components then its ancestors. `Entity.SendDown` visits this entity's components then its descendants. `Component.SendDown` calls only that component's `OnReceive`. Each returns whether the event was consumed.

`OnReceive` returns `logic` — return `true` to **consume** and halt propagation. For a broadcast that several components should react to, handle the event and return `false`: after a `true`, the remaining receivers never get it. (Itemization uses scene events like `find_inventory_event`/`add_item_query_event` to choose/veto inventories.)

## Per-frame ticks

```verse
var<private> TickEvents<protected>:tick_events   # on every component
# TickEvents.PrePhysics / .PostPhysics are execution_listenable (payload = DeltaTime:float)
Cancelable := TickEvents.PrePhysics.Subscribe(OnPrePhysics)   # <transacts>:cancelable; OnPrePhysics(DeltaTime:float):void
DT := TickEvents.PostPhysics.Await()                          # <suspends>:float — await a single tick
```

Only `PrePhysics`/`PostPhysics` are creator-visible. **Tick subscriptions are NOT auto-cancelled** when the component or entity is removed or ends simulation — store the `cancelable` and `Cancel()` it in `OnEndSimulation`. An `Await()` inside `OnSimulate` ends with `OnSimulate`.

A tick handler marked `<predicts>` also runs on each client, at that client's frame rate. That is the way to move an entity smoothly from Verse and to react without a round trip: `client-prediction.md`.

Use ticks only for frame-coupled work that must run before/after physics. Everything else should be event-reactive in `OnSimulate` (await, don't poll); reserve `Sleep`-cadence loops for effects that are genuinely periodic.

## Transforms & the TWO SpatialMath namespaces

There are **two** `vector3`/`rotation`/`transform` types. Mixing them is a type error.

| Namespace | `vector3` axes | Handedness | Used by |
|---|---|---|---|
| `/Verse.org/SpatialMath` (current) | **Forward / Left / Up** | right-handed | Scene Graph `entity` transforms, `creative_prop` physics, most new APIs |
| `/UnrealEngine.com/Temporary/SpatialMath` (older; not marked `@deprecated`) | **X / Y / Z** | left-handed | `fort_character.GetTransform()`/`GetViewRotation()`/`GetViewLocation()`, many older device APIs, `vector2`/`vector2i` |

Convert with the bridge functions in `/UnrealEngine.com/Temporary/SpatialMath`:
`FromTransform`, `FromRotation`, `FromVector3` (translation), `FromScalarVector3` (scale/magnitude), and the reverse overloads. Often no conversion is needed: `fort_character`, props and devices also have `GetGlobalTransform()`, and `fort_character.GetGlobalViewTransform()` covers the view pair. Both return `/Verse.org` types.

```verse
using { /Fortnite.com/Characters }
using { /Verse.org/SceneGraph }
using { /Verse.org/SpatialMath }

PlaceAhead(Char:fort_character, New:entity)<transacts>:void =
    CharXform := Char.GetGlobalTransform()
    Forward := CharXform.Rotation.GetForwardAxis()
    SpawnPos := CharXform.Translation + Forward * 200.0
    New.SetGlobalTransform(transform{Translation := SpawnPos, Rotation := IdentityRotation(),
                                    Scale := vector3{Forward := 1.0, Left := 1.0, Up := 1.0}})
```

When one file needs both modules:

- With both `using` lines, every bare `vector3`, `rotation` and `transform` is 3588 (ambiguous). Qualify each use, in expressions and in signatures: `(/Verse.org/SpatialMath:)vector3`, or `(LUF:)vector3` through a module alias `LUF := import(/Verse.org/SpatialMath)`.
- A qualifier picks among imported names and imports nothing. In a file that imports only one of the modules, `(/UnrealEngine.com/Temporary/SpatialMath:)FromVector3(V)` and a `(LUF:)vector3` result type are 3506 "Unknown identifier" (`../language/modules-access.md` → Paths and qualifiers).
- To keep every file on one module, convert in a helper file that imports only the Temporary module and returns plain floats; the caller builds its own `vector3` from them (seen in the 44.10 editor):

```verse
using { /UnrealEngine.com/Temporary/SpatialMath }    # no other file needs this import

ToForwardLeftUp<public>(V:vector3)<reads>:tuple(float, float, float) =
    P := FromVector3(V)          # a /Verse.org vector3; this file never names the type
    (P.Forward, P.Left, P.Up)
```

`/Verse.org/SpatialMath` essentials: `vector3{Forward:=, Left:=, Up:=}`, `rotation` (`MakeRotationFromYawPitchRollDegrees`, `IdentityRotation`, `Slerp`, `MakeShortestRotationBetween`, `GetForward/Left/UpAxis`, `Invert`), `transform{Translation:=, Rotation:=, Scale:=}`, `DotProduct`, `CrossProduct`, `Distance`, `(V).Length()`, `(V).MakeUnitVector()`, `Lerp`, `v * rotation`, `v * transform`.

- **Negative scale mirrors.** An entity with a scale of −1 on one axis renders and collides as the mirrored shape (seen in the 44.10 editor).
- **Imported character meshes face the entity's Right.** A skeletal mesh imported from FBX faces Unreal +Y, which is the entity's Right (−Left), not its Forward. Where code aims an entity by pointing Forward at a target, put the mesh on a child entity yawed −90°, or add −90° of yaw to the rotation (seen in the 44.10 editor).

## Collision / spatial queries

On `entity`:

```verse
Entity.FindOverlapHits()                                   # generator(overlap_hit)
Entity.FindOverlapHits(GlobalTransform)                    # as if placed at GlobalTransform
Entity.FindOverlapHits(GlobalTransform, Volume)            # custom pose + volume (entity = scene context only)
Entity.FindSweepHits(Displacement)                         # generator(sweep_hit)
Entity.FindSweepHits(Displacement, StartGlobalTransform)
Entity.FindSweepHits(Displacement, StartGlobalTransform, Volume)
```

- **Sweep semantics:** returns the first `Block` hit plus every `Overlap` hit encountered *before* it, sorted by distance — **the blocking hit is last**.
- `collision_volume` shapes: `collision_sphere{Radius}`/`collision_capsule{Radius, Length}` (Z-aligned)/`collision_box{Extents}`/`collision_point` (each a `collision_element` with a `CollisionProfile`; base `collision_volume` has `var Collidable`/`var Queryable` and `Get/SetLocalTransform`). `collision_box` `Extents` are **half-size** and must be passed (`collision_box{}` is 3600); its default profile is `StationaryBlockAll`.
- `collision_profile` = a `Channel:collision_channel` (`CollisionChannels.stationary/dynamic/avatar/visibility/camera/physics` — closed set) + `GetChannelInteraction:collision_channel_to_interaction` (a `<computes>` function mapping channel→`collision_interaction` `Ignore`/`Overlap`/`Block`); a pair's effective interaction is the **Min** of the two directions. Use the presets in `CollisionProfiles`: `Stationary/Dynamic` × `IgnoreAll/OverlapAll/BlockAll`, `StationaryBlockVisible`, `VisibilityOverlapAll`. `MakeCollisionProfile` (named in the digest's doc comment) is not creator-callable, so stick to the presets.
- `sweep_hit` fields: `ContactPosition`, `ContactNormal`, `ContactFaceNormal` (most-opposing face normal at edges/vertices), `SourceHitDistance`, `SourceHitTranslation`, `TargetComponent` (→ `.Entity`)/`TargetVolume`, `SourceComponent:?component`/`SourceVolume`/`SourceStartGlobalTransform`. `overlap_hit`: `SourceComponent`/`SourceVolume`/`SourceGlobalTransform`/`TargetComponent`/`TargetVolume`. Both also carry `SourceMeshHandle`/`TargetMeshHandle:mesh_part_handle` (a `component_handle(mesh_component)` for the mesh and optional mesh part at that end).
- `collision_hit` (experimental): a physics collision — `ContactPoints:[]contact_point` (`ContactPosition`/`ContactNormal`/`ContactImpulse`/`ContactDepth`) + the two mesh handles. Its doc points at a `has_collision` interface that isn't in the digest; the only creator route is `/Verse.org/Perception` touch detection (`touch_data.Hit`, also experimental).

```verse
using { /Verse.org/SceneGraph }
using { /Verse.org/SpatialMath }

FirstVisibleHit(Sim:entity, Delta:vector3, StartTransform:transform)<transacts><decides>:sweep_hit =
    Probe := collision_sphere{Radius := 5.0, CollisionProfile := CollisionProfiles.VisibilityOverlapAll}
    Hits := Sim.FindSweepHits(Delta, StartTransform, Probe)
    first{Hit : Hits}
```

`mesh_component` exposes overlap **events**: `EntityEnteredEvent`/`EntityExitedEvent : listenable(entity)`.
- **Payload for a player is the pawn's root entity** (= `fort_character.GetEntity[]`), a plain `entity` — `agent[E]` fails. Match it against the character's current `GetEntity[]` (the pawn entity changes on respawn).
- Evaluated once per frame, only while `Queryable` is true **and** at least one listener is subscribed; `Entered` fires per entity on the not-overlapping→overlapping change.
- Entities already inside when you first subscribe are pre-seeded and **don't** fire `Entered` (`[42.30]` they did fire).

## Built-in components (catalog)

All are `class<final_super>(component, ...)` you attach to entities (several bases — such as `mesh_component`, `light_component`, `sound_component`, `particle_system_component`, `interactable_component`, `stackable_component` — are `<epic_internal>` or abstract, so construct their concrete subclasses or reflected asset classes rather than the base directly).

- **`transform_component`** (`<final>`) — `var GlobalTransform`, `var LocalTransform`, `var Origin:?origin` (alternate reference frame; an entity, or `entity_origin{Entity := E}`, makes transforms relative to another entity — see also `entity.Set/Get/ResetOrigin`). (Or use the `entity.Get/Set*Transform` extension methods; the setters auto-create one.)
- **`mesh_component`** — render a mesh; `var Collidable/Queryable/Visible:logic`, `EntityEntered/ExitedEvent`, `enableable`. `Collidable` = physics, `Queryable` = queries (overlaps, sweeps, Entered/Exited). Pawn movement is query-based: `Collidable := false` alone **still blocks players**; `Queryable := false` lets them through and stops Entered/Exited (measured on a 42.30 Launch Session). `Disable()` removes the render proxy **and** takes the body out of physics, so collision, queries and overlap events stop (`Enable()` restores them; the digest comment says rendering only) — for an invisible blocker use `Visible := false`. `var CanAffectNavigation:logic` lets the mesh's collision feed AI navigation (still needs pawn-blocking collision; NPCs won't route around meshes without it); server-only, not replicated. Subclasses in `/UnrealEngine.com/BasicShapes`: `cube`, `sphere`, `plane`, `cone`, `cylinder`, each 100 cm across with its pivot at the center and no material slot (no custom material: `../uefn/asset-reflection.md`).
- **`light_component`** family — base has `var CastShadows`, `var ColorFilter:color`, `var SpecularScale`/`DiffuseScale`, `enableable`. `directional_light_component{Illuminance}` (Lux, parallel sun shadows, `SourceAngleDegrees`); the local lights `sphere_/spot_/rect_/capsule_light_component` use `var Intensity` (Candela) + `var AttenuationRadius:?float` + shape dims (`SourceRadius`/`SourceLength`/`SourceWidth`+`SourceHeight`+barn doors/`Inner/OuterConeAngleDegrees`). A `sphere_light_component` does not reproduce a Point Light actor from the same numbers: with equal intensity, attenuation radius, source radius and the linear-converted color it rendered redder and darker (seen in the 44.10 editor). Tune `ColorFilter` against a capture: an actor color of (255, 140, 56) needed about (1.0, 0.40, 0.10).
- **`camera_component`** family — `perspective_/orthographic_/physical_camera_component`, `camera_director_component`, modifier stacks; no longer experimental in `/Verse.org/SceneGraph`. Full contract, incl. the `/Fortnite.com/SceneGraphCameras` modifiers: `cameras.md`.
- **`sound_component`** / **`particle_system_component`** — `Play()`/`Stop()`, `AutoPlay`/`Enabled` (`@editable` start-up settings, read-only from Verse; use `Enable()`/`Disable()`/`IsEnabled[]` at runtime), `enableable`.
- **Skeletal animation** (experimental) — `(entity).PlaySkeletalAnimation(Animation:skeletal_animation, ?EaseInWindow, ?EaseOutWindow:easing_window)<transacts><decides>:play_skeletal_animation_result` (an `Easeable:easeable` handle, which is a `cancelable`).
  - Needs the Scene Graph Animation project setting (`../uefn/island-and-publishing.md` → Project Settings that Verse depends on). With it on, each animation sequence reflects as a `skeletal_animation` class (`../uefn/asset-reflection.md`).
  - Call it on the entity that holds the skeletal mesh, with an instance of that class: `if (Played := Entity.PlaySkeletalAnimation[A_Clip{IsLooping := true}, ?EaseInWindow := easing_window{Duration := 0.0}]):`. Keep `Played.Easeable`: `Cancel()` stops the clip, `EaseOut()` or `EaseOut(Window)` blends it out.
  - The mesh shows its reference pose until a clip plays. A non-looping clip holds its last pose when it ends (measured on a 44.10 Launch Session).
  - No pause and no seek: the reflected class has one field, `IsLooping`, so a clip cannot be held on a chosen frame or started midway.
  - Without the setting, no Verse API animates a Scene Graph skeletal mesh: sequences reflect only as `animation_sequence` constants, which `play_animation_controller` plays on characters. Animate props with separate static meshes on `keyframed_movement_component` instead.
- **`keyframed_movement_component`** (`KeyframedMovement`) — `SetKeyframes([]keyframed_movement_delta, keyframed_movement_playback_mode)`, `Play`/`Pause`/`Stop()`/`Stop(BlendOutTime)`; events `PlayedEvent`/`PausedEvent`/`StoppedEvent`/`FinishedEvent` (finite animations only)/`KeyframeReachedEvent:listenable(tuple(int, logic))` (index, IsReversed); predicates `IsPlaying[]`/`IsPaused[]`/`HasValidAnimation[]`; `Duration:?float` (false when looping). Plays back in the **Pre-Physics** tick phase; with a parent constraint, animation is relative to the parent. Great for projectiles/movers. `keyframed_movement_delta{Transform:=, Duration:=, Easing:=}` with easing functions (`linear_/ease_*`); playback `oneshot_/loop_/pingpong_*`. **The client-smooth mover for motion the server commands.** The other route is `SetGlobalTransform` from a `<predicts>` tick handler, which runs on the client every frame (`client-prediction.md`); predicted code can neither read nor move an entity that has a simulating `keyframed_movement_component` (Epic docs). Semantics: deltas are ADDITIVE — `SetKeyframes` prepends the entity's current **local** transform as post 0 and folds deltas into absolute posts (Translation/Scale add — the default delta `Scale` is (0,0,0) and `Scale := vector3{}` means "no change" (pass `1.0` and the scale grows by 1, it doesn't stay put); Rotation composes `Prev * Delta`, i.e. the delta lives in the **previous post's local frame** — push a world arc `W` as `Cur * W * Cur.Invert()`). All posts are parent-relative: unrotate world translation deltas by the parent's rotation. `Play()` replicates ONE command; clients evaluate the whole curve locally against server time (slerp between posts) — motion is framerate-smooth *while one command plays*, but every re-command has a latency window where the old OneShot clamps at its end (freeze → skip-ahead jump = chop). **Continuously-steered motion (boids, homing, follow-cam): push MULTI-keyframe commands covering the next N substeps plus a predicted TAIL, re-command exactly where the tail begins** — the tail glides through the replacement window and both curves agree on the trajectory, so seams vanish. Start each command's first delta from the entity's *actual* pose (self-correcting). A finished OneShot clamps and freezes. **`Stop()` halts in place** (the digest comment's "reset transform" is wrong) and resets playback time to 0, so the **next `Play()` restarts from keyframe 0** (the pose captured at `SetKeyframes`) — the prop jumps back on `Play`, not on `Stop`; `Stop(BlendOutTime>0)` slows to a halt. `Pause()`+`Play()` resumes instead.
- **`interactable_component`** / **`basic_interactable_component`** — player interaction prompts. `StartedEvent`/`SucceededEvent`/`CanceledEvent : listenable(agent)`; override `CanInteract` (`<decides><reads>`)/`OnStarted`/`InteractMessage`; drive programmatically with `Start[Agent]`, and on the basic variant `Succeed[Agent]`/`Cancel[Agent]`, `InteractingAgents:[]agent`, `GetRemainingCooldownDurationAffectingAgent(Agent)` (no effect specifier → `no_rollback`). Config objects (`?`-fields on the basic variant): `interactable_cooldown{Duration, RemainingDuration, ExpiredEvent}` / `interactable_cooldown_per_agent{Duration, ExpiredEvent:listenable(agent)}` with `GetRemainingDurationForAgent(Agent)<transacts>:float` (0.0 if none) / `SetRemainingDurationForAgent(Agent, Seconds)` (starting a cooldown cancels that agent's in-progress interaction; the old `RemainingDuration:[agent]float` map is deprecated) / `interactable_duration{InteractDuration, MaxSimultaneousInteractors:?int}` with `GetRemainingInteractDurationForAgent[Agent]:float` (`<decides><reads>`) and `SetRemainingInteractDurationForAgent(Agent, Seconds)` / `interactable_success_limit{MaxSuccessfulInteractions:?int, SuccessfulInteractionCount, ClearSuccessfulInteractionCount()}`. `var CanInteractMessage`/`CannotInteractMessage`. Foundation for pickups, craft buttons, slots.
- **`stackable_component`** / **`basic_stackable_component`** — `StackSize:int`/`MaxStackSize:?int` (both read-only, `var<private>`; write with `SetStackSize(NewStackSize)`/`SetMaxStackSize(NewMaxStackSize, ?ClampStackSize)`), `Split[Amount]:entity`, `CanMergeInto[Target]`, `MergeInto[Target, ?TargetAmount:?int]` (double-optional: pass `?TargetAmount := option{N}` to merge a partial count; check mergeability **both directions**; self-merge always fails), `ChangeStackSizeEvent`/`ChangeMaxStackSizeEvent`. The basic variant adds `split_prefab_type:castable_concrete_subtype(entity)`. Pairs with `has_merge_rules` (`AllowMergeInto[]`/`OnMergeInto`).
- **`possessable_component`** (`Agent:?agent`, read-only; query with `(agent).GetPossessedEntities():[]possessable_component` (the components, not entities; `.Entity` gives the entity) / `(agent).IsEntityPossessed[Comp]`), **`icon_component`** (`var Icon:texture`), **`description_component`** (`/Verse.org/Presentation` — implements `has_description`: `var Name`/`Description`/`ShortDescription:message`), **`rarity_component`** (`var Rarity:rarity`; `rarity` subclasses `common_…legendary_rarity` each carry a `Color`).
- **`occupancy_component`** — `class<final_super>(possessable_component, enableable)`: the entity holds at most one occupant entity and is possessed by that occupant's agent. `Occupy[NewOccupant]` (`<transacts><decides>`; fails if disabled or occupied), `CanOccupy[NewOccupant]` (`<decides><reads>`), `Vacate()` (no-op when empty), `Occupant:?entity` (read-only), `OccupiedEvent`/`VacatedEvent : listenable(tuple(occupancy_component, entity))` (payload = this component, the (former) occupant). `Disable()` blocks new occupants but leaves the current one.
- **Itemization** (`/UnrealEngine.com/Itemization`): **`inventory_component`** (`AddItem`/`AddItemDistribute`/`RemoveItem` → `result`, `GetItems`/`FindItems`/`GetInventories`, `AddItemEvent`/`RemoveItemEvent`/`EquipItemEvent`/`UnequipItemEvent`), **`item_component`** (`GetParentInventory[]`, `IsEquipped[]`, `Equip`/`Unequip` → `result`, `Drop`/`PickUp`, `ChangeInventoryEvent`/`ChangeEquippedEvent`, `Categories`). Fortnite specializations in `/Fortnite.com/Itemization` (`fort_inventory_component`, weapon/build/resource/ammo hotbars). See `itemization.md`.

`enableable` interface (`Enable()`/`Disable()`/`IsEnabled[]`) is implemented by light/mesh/sound/particle/interactable/occupancy components and by only about 20 of the devices (for example `teleporter_device`, `conversation_device`). Most devices declare their own `Enable()`/`Disable()` without the interface, so they have no `IsEnabled[]` and do not cast to `enableable`.

## Agents, players, session

`/Verse.org/Simulation`: `agent` is `class(entity)`; `player` is `class(agent)` (and a `weak_map` key); `session` (per-round, `weak_map` key, `GetSession()`); `team`. `agent`/`player` carry the gameplay extension methods (`GetFortCharacter[]`, …) — see `characters-combat.md`.

- **Attaching to a player.** You currently **cannot attach entities/components directly to an `agent`/`player`** — hanging them off a player uses the state-entity proxy workaround; plain per-player data has several normal homes (`../patterns.md` §4). One exception is verified: a sub-inventory under the player's root inventory (`itemization.md` → `/Fortnite.com/Itemization`).
- **Attaching to an NPC.** An entity added under an NPC's character entity (`fort_character.GetEntity[]`) moves with the NPC; that entity's origin is at the NPC's feet. To keep the child in the world after the NPC is eliminated, move it in the handler of the spawner's `EliminatedEvent`: read its `GetGlobalTransform()`, `RemoveFromParent()`, `AddEntities` it to a level entity, then `SetGlobalTransform` it back (measured on a 44.10 Launch Session).
