# Perception & path queries (`/Verse.org/Perception`, `/Verse.org/Navigation`) — experimental

Creator-attachable Scene Graph senses (sight cones, hearing, touch, custom spatial senses) and navmesh path queries. **Everything here is `@experimental` in 44.10** (every Perception type; the Navigation module as a whole): usable in UEFN sessions, but it blocks publishing (warning 2304; `../uefn/island-and-publishing.md`). The shippable Fortnite NPC system — built-in NPC senses (`npc_awareness_component`) and movement (`npc_actions_component.NavigateTo`) — is `ai.md`.

> **Digest = source of truth.** Both modules live in `Verse.digest.verse`; `grep` it. See `../uefn/toolchain.md`. Verified against build 44.10.

## The model (vs `/Fortnite.com/AI`)

- Unlike the `epic_internal` NPC components, these are ordinary public `class<final_super>(component)`s: **you add them** — in the editor or `sight_detector_component{Entity := E, HalfAngle := 0.6, Range := 3000.0}` + `E.AddComponents(...)` — to any entity (turret, camera, creature, pressure plate). One per type per entity (`<final_super>` group; `scene-graph.md`), so several cones need child entities.
- **Detector** on the perceiver, **emitter** on whatever can be perceived — nothing without an emitter is perceived. The digest doesn't link these to `npc_awareness_component` or say whether characters carry emitters by default; attach emitters yourself.
- **No `listenable`s.** `Detector.Subscribe(Receiver:entity, Filter)<transacts>:cancelable` delivers each event that passes `Filter` as a **scene event** via `Receiver.SendDown` → `OnReceive` on the receiver's components, then its children unless one returns `true` (`scene-graph.md` → Scene events). Cast with `sight_detection_event[SceneEvent]`; `Cancel()` the `cancelable` in `OnEndSimulation`.
- Filters are function values — `sight_filter`/`hearing_filter`/`touch_filter` = `type{_(:X_detection_event)<decides><reads>:void}`; pass a method such as `Accept(E:sight_detection_event)<decides><reads>:void`.

## Event shape

- `sense_detection_event := class(scene_event)`: `DetectedEntity:entity_handle` (the *represented* entity; `GetEntity[]` fails if it isn't accessible to you) and `DetectionState:sense_detection_state` (`enum<open>`: `Active` = continuous detection begins, `Inactive` = it ends, `Instant` = one-shot, no pairing).
- Each sense's event adds `Emitter:component_handle(X_emitter_component)` (`.GetComponent[]`), `Detector:X_detector_handle`, and an `X_data` snapshot taken at event time. For live values during an `Active` detection: `Detector.GetCurrentSightData[Emitter]` / `GetCurrentHearingData[...]` / `GetCurrentTouchData[...]` (`<transacts><decides>`; fail unless currently detecting/in contact).
- Every emitter has `GetRepresentedEntity()<transacts>:entity_handle` (default: its own entity) — subclass the emitter and override it to attribute detections elsewhere (a held weapon → its wielder).

## Sight

- **`sight_detector_component`**: a cone along the entity's **Forward** axis. `@editable var HalfAngle` (**radians**, clamped [0, π]) and `var Range` (cm) have no defaults; `HysteresisAngle` (rad) / `HysteresisRange` (cm) = extra margin before `Active` turns `Inactive` (anti-flicker); `NearClipRadius` (cm) = emitters closer than this aren't perceived. `Subscribe(Receiver, Filter:sight_filter)`.
- **`sight_emitter_component`**: `var VisibilityPoints:[]origin` — perceived while **any** point is visible *and* the entity's transform is inside the cone; empty = one point at the entity's transform (e.g. `entity_origin{Entity := HeadMarker}` per point). `var PassiveEmissionEnabled:logic` (`false` = unseeable, e.g. stealth). `GetSightData(DetectorPosition)<transacts>:sight_data`.
- `sight_data`: `Clarity` (0.0 invisible … 1.0 fully clear), `Position` (represented entity), `DetectorPosition` — both global, at delivery.

```verse
using { /Verse.org/Perception }
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation }

# Same entity as a sight_detector_component. OnSpotted/OnLost are your handlers.
watcher_component := class<final_super>(component):
    var<private> Sub:?cancelable = false

    OnBeginSimulation<override>():void =
        (super:)OnBeginSimulation()
        if (Eye := Entity.GetComponent[sight_detector_component]):
            set Sub = option{Eye.Subscribe(Entity, IsAccessible)}

    OnEndSimulation<override>():void =
        if (S := Sub?) { S.Cancel() }
        (super:)OnEndSimulation()

    OnSpotted(Seen:entity, Clarity:float):void = {}
    OnLost(Seen:entity):void = {}

    IsAccessible(E:sight_detection_event)<decides><reads>:void =   # the sight_filter
        E.DetectedEntity.GetEntity[]

    OnReceive<override>(SceneEvent:scene_event):logic =
        if (E := sight_detection_event[SceneEvent], Seen := E.DetectedEntity.GetEntity[]):
            case (E.DetectionState):
                sense_detection_state.Active => OnSpotted(Seen, E.SightData.Clarity)
                sense_detection_state.Inactive => OnLost(Seen)
                _ => {}
            true
        else:
            false
```

## Hearing

- **`hearing_emitter_component`**: passive channel — `var PassiveEmissionEnabled:logic`, `@editable var PassiveEmissionLoudness:float` (dB at the source; no default), `PassiveEmissionSoundTags:[]tag` → `Active`/`Inactive` while overlapping; `GetPassiveHearingData()<transacts>`. **`Emit(SenseData:hearing_data):void`** (no_rollback) fires a one-shot `Instant` event to currently overlapping detectors, even with passive emission off — footsteps, gunshots.
- **`hearing_detector_component`**: `Subscribe(Receiver, Filter:hearing_filter)`; filter on `HearingData.Loudness`/`SoundTags` there.
- `hearing_data{Loudness := 90.0}` — `Loudness` (dB) required; `Position` (where the sound came from) and `SoundTags:[]tag` have defaults.
- **Range = volume overlap, not loudness.** Emitters and detectors are points at their entity's transform unless that entity has a `mesh_component`, which defines the volume; detection happens when an emitter is inside a detector's volume or vice versa — so give one side a mesh (e.g. a sphere as the audible radius). The digest says nothing about distance attenuation.

## Touch

- **`touch_detector_component`**: fed by collision events of `Meshes:[]mesh_component` (`@editable`, private-write; empty = the `mesh_component` on its own entity at simulation start; `AddMeshComponents`/`RemoveMeshComponents<transacts>` rewire live). Hooks the meshes only while it has ≥ 1 subscriber.
- **`touch_emitter_component`**: a collision walks **up** the hierarchy from the colliding entity to the nearest ancestor with one — so one emitter on a root covers all child parts; no emitter in the ancestry = no event.
- Events: `Active` on the first mesh-part contact with an emitter, `Inactive` when the last separates; never `Instant`. `TouchData.Hit:collision_hit` (`ContactPoints`, the two `mesh_part_handle`s) is fixed at the transition; `GetCurrentTouchData` refreshes on every continuing collision.

## Custom senses — `spatial_sense_emitter` / `spatial_sense_detector`

Interfaces to implement on your own components (scent, radio, aura; hearing is built on them). The detector sets `EmitterType<override>:castable_subtype(spatial_sense_emitter) = my_scent_emitter` and overrides `OnSpatialChange<override>(Emitter:spatial_sense_emitter, State:sense_detection_state)<transacts>:void` (fires on overlap changes; same point/mesh-volume rule as hearing). Both enroll via `RegisterEmitter[]`/`RegisterDetector[]` (`<transacts><decides>:cancelable`; fail if the implementer isn't a `component` or is already enrolled; cancel to unenroll), e.g. in `OnBeginSimulation`. Routing results to others is up to you (`SendDown` your own `scene_event`).

## `/Verse.org/Navigation` — path queries

- **`(Instigator:entity).FindPath(StartPosition:vector3, DestinationPosition:vector3)<transacts>:result(navigation_path, navigation_path_error)`** — synchronous; world positions in cm (`/Verse.org/SpatialMath`). It moves nothing: walk Fortnite NPCs with `npc_actions_component.NavigateTo` (`ai.md`); use `FindPath` for reachability checks, path previews/markers, path length, or stepping non-NPC entities along the segments.
- **`navigation_path`** (immutable; a new instance per call): `CanReachDestination:logic` (`false` = partial, ends at the reachable point closest to the destination); `Segments:[]navigation_path_segment` — contiguous, each `Start`/`End:navigation_point` (`.Position`); one segment when start = destination; `StaleEvent:listenable(tuple())` fires **once** when the world along the path changes (e.g. a wall built across it) — an `Await`/`Subscribe` started after that gets nothing, so check `IsStale[]` (`<transacts><decides>`) before awaiting a stored path.
- **Errors** — `navigation_path_error` (abstract, castable; cast to tell apart): `navigation_path_invalid_instigator_error` (instigator gone / not in the scene), `navigation_path_start_non_navigable_error`, `navigation_path_destination_non_navigable_error` (no navigable point there *currently*).
- A Scene Graph mesh's collision only feeds navigation while `mesh_component.CanAffectNavigation` is `true` (`scene-graph.md`).

```verse
using { /Verse.org/Navigation }
using { /Verse.org/SceneGraph }
using { /Verse.org/SpatialMath }

# Succeeds with the walking distance (cm) when Npc can fully reach Goal.
PathLength(Npc:entity, Goal:vector3)<transacts><decides>:float =
    Path := Npc.FindPath(Npc.GetGlobalTransform().Translation, Goal).GetSuccess[]
    Path.CanReachDestination?
    var Total:float = 0.0
    for (Seg : Path.Segments):
        set Total += Distance(Seg.Start.Position, Seg.End.Position)
    Total
```
