# Cameras (Scene Graph)

Two layers: the **camera component family** in `/Verse.org/SceneGraph` (which camera renders, projection, blending, modifier stacks) and the **prebuilt Fortnite camera modifiers** in `/Fortnite.com/SceneGraphCameras` (attach / boom arm / collision / offset / framing building blocks you stack). Both are out of `@experimental` and shippable; the one experimental piece is `fort_field_of_view_camera_modifier`. The older device-based cameras (`gameplay_camera_fixed_point/first_person/fixed_angle/orbit_device`, per-agent camera stacks via `AddTo(Agent)`/`RemoveFrom(Agent)`) are in `devices.md` — that family is the non-Scene-Graph path.

> **Digest = source of truth.** Exact signatures live in your build's generated `Verse.digest.verse` / `Fortnite.digest.verse`; `grep` them. See `../uefn/toolchain.md`. Code written against the 42.x camera API won't compile: the monolithic `fort_fixed_angle_/fort_orbit_/fort_fixed_point_camera_modifier` (and their `*Centimeters` fields) are gone, `FieldOfViewDegrees` became `FieldOfView` (radians), `FarClippingPlaneDistance` and `has_camera_modifier` were removed, and `AddModifier` lost its `Position` argument.

## Camera components — `/Verse.org/SceneGraph`

Concrete cameras are `class<final_super>(camera_component)`; add to an entity, position via the entity's transform.

- **`camera_component`** (`<abstract>` base): `CameraModifiers:modifier_stack(camera_state)` (`@editable`, non-`var` — add at runtime with `AddModifier`), `var NearClippingPlaneDistance:?float` (cm; `false` = engine default). No far-plane override any more. **Transitions:** `GetExitTransition(DestinationCamera:camera_component)` / `GetEnterTransition(SourceCamera:camera_component)`, both `<transacts><decides>:camera_transition`, override in a subclass to control blends. On a switch the outgoing camera's `GetExitTransition` wins (default **fails**), else the incoming camera's `GetEnterTransition` is used (default succeeds with a quick linear blend); if that fails too, the switch is an instant cut.
- **`perspective_camera_component`** — `var FieldOfView:float`: *horizontal* FOV in **radians** (`DegreesToRadians` is in `/Verse.org/SpatialMath`), specified at 16:9 and scaled Hor+ for other aspect ratios (ultrawide sees more, never less).
- **`orthographic_camera_component`** — `var OrthographicProjectionWidth:float` (cm).
- **`physical_camera_component`** — `var Body:camera_body`, `var Lens:camera_lens` (cinematographic exposure/DoF).
- **`camera_director_component`** — selects the active camera and blends on change. `AddCamera(Camera:camera_component, Priority:rational)<transacts><decides>:cancelable` — **highest priority wins** (an `int` is a `rational`); hold the `cancelable` and `.Cancel()` to remove the camera (there is no `RemoveCamera`). **Fails if** `Camera` isn't on an entity, its entity isn't in the scene (`Entity.IsInScene[]`), or adding it would nest the director inside itself. A director is a camera, so directors nest.
  - **Layers**, in order: `PreCameraModifiers` (defaults shared by the whole camera system) → **Main** (the highest-priority camera, with its own `CameraModifiers`) → `PostCameraModifiers` (runs **once on the blended result** during a transition — collision, recoil; the "gameplay" camera state) → `PresentationCameraModifiers` (cosmetic only, e.g. shakes that mustn't affect aim or movement). All three are `@editable` `modifier_stack(camera_state)`. With nested directors each layer runs across all directors outermost-first; Main is the innermost director's active camera.
  - The director's *own* inherited `CameraModifiers` never run on its cameras. They only define what a **nested** director shows while it has no active camera (starting from the director entity's global transform). A non-nested director with no cameras hands control back to the game's own camera, so its `CameraModifiers` do nothing. Put modifiers that should affect every camera in Post/Presentation.
  - **Player view:** the digest mentions "a player's own director" (a non-nested one that returns control to the game camera when empty) but has **no accessor for it** — no API returns a player's director. Untested candidates: `agent` is a `class(entity)` in 44.10, so `Agent.GetComponent[camera_director_component]` type-checks; the pawn entity (`fort_character.GetEntity[]`) is the other place to look. If you reach it, add your camera at a priority above the player's other cameras and cancel the returned `cancelable` to give the view back. Known-working alternatives: put your own `camera_director_component` on a placed entity and show it to players with the editor's camera-volume component (`trigger_camera_volume_component`, not in the Verse digests), or use a device camera (`gameplay_camera_*_device.AddTo(Agent)`/`RemoveFrom(Agent)`, `devices.md`).

`camera_body` / `camera_lens` are `class<computes>` values with immutable fields (to change one, assign a whole new object: `set Cam.Body = ...`). Body = `SensorWidth/HeightMillimeters`, `SensorHorizontal/VerticalOffsetMillimeters`, `ISO`, `ShutterSpeed` (seconds the shutter is open per frame). `ISO`/`ShutterSpeed` only affect exposure while the state's `PhysicalCameraWeight` is above `0.5`. Lens = `FocalLengthMillimeters`, `FStop`, `SqueezeFactor`, `BladeCount:int`, `FocusDistance:?float` (cm; `false` = depth of field off). The `<constructor>`s `CloneCameraBody(B)`, `CloneCameraLens(L)` and `CloneCameraState(S)` return copies, for building "a copy with some values modified" (digest).

## The modifier pipeline — `camera_state` in, `camera_state` out

Each camera's output is a **`modifier_stack(camera_state)`** (see `../language/verse-org.md` → `modifier`/`modifier_stack`). `Evaluate` runs the modifiers in **stack order**. `AddModifier(Modifier)<transacts>:cancelable` appends to the end, so order is insertion order (the old `Position:rational` argument and the `GlobalModifierPosition`/`VisualModifierPosition` anchors are gone). `.Cancel()` removes the modifier. `CameraModifiers` lives directly on `camera_component` (the `has_camera_modifier` interface is gone).

- **`camera_modifier`** (`class(modifier(camera_state))`): subclass it and override `Evaluate<override>(InValue:camera_state)<reads>:camera_state` for custom behaviors. The Fortnite modifiers below are prebuilt ones.
- `Evaluate` is `<reads>` and not `<predicts>`: a creator modifier can read the incoming `camera_state` (`RenderLocation`, `RenderRotation`) and return a changed one, but it cannot `set` a field, move an entity or call any `<transacts>` API. It is not a client-side hook for reading the player's aim into gameplay (`../language/effects.md` → `<predicts>`).
- **`camera_modifier_stack`**: `class(modifier_stack(camera_state))`.
- **`camera_state`** (`class<final><computes>`, immutable fields): `RenderLocation:vector3` / `RenderRotation:rotation` (render pose only; moving these, e.g. for a shake, does *not* move any entity), `ProjectionMode:camera_projection_mode` (`Perspective`/`Orthographic`, open enum), `OrthographicProjectionWidth` (cm, orthographic only), `Body`, `Lens`, `PhysicalCameraWeight` (0.0–1.0, clamped), `NearClippingPlaneDistance:?float`. It is no longer `<epic_internal>`, so you can construct one with `camera_state{...}` (`RenderLocation`/`RenderRotation` have no defaults) or copy `InValue` with `CloneCameraState`. All spatial types are `/Verse.org/SpatialMath` (Forward/Left/Up).

## Transitions & blends

- **`camera_transition`** (`<concrete>`): `Blend:camera_mode_blend` + `Duration:float` (seconds), both `@editable`. Return one from an overridden `GetExitTransition`/`GetEnterTransition`.
- **`camera_mode_blend`** subclasses (all `<concrete>`): `camera_mode_blend_pop` (instant snap), `_linear`, `_smoothstep`, `_smootherstep`, `_orbit` (orbits around the camera's pivot point; `DrivingBlend:camera_mode_blend` sets the interpolation curve).
- **`camera_transition_initial_orientation`** (`enum<open>`): `PreviousYawPitch` (face the outgoing camera's direction) / `PreviousAbsoluteTarget` (aim at the outgoing camera's last target) / `PreviousRelativeTarget` (that target, offset by how far the camera's context has moved and turned since). No public field takes it yet.

## Fortnite camera modifiers — `/Fortnite.com/SceneGraphCameras`

Prebuilt `class<concrete>(camera_modifier)`s whose fields are `@editable`, except the framing modifiers' Verse-only `TargetEntities`. Configure them in the editor on a `CameraModifiers`/`Pre`/`Post` stack, or construct them in Verse and `AddModifier`. Distances are cm, angles radians, and vectors/rotations come from `/Verse.org/SpatialMath`. **Non-`var` fields can only be set at construction.** These are single-purpose pieces: stack them in order, each one transforming the previous output.

- **`fort_attach_to_entity_camera_modifier`**: `var TargetEntity:entity`, `var ShouldFollowTranslation:logic` / `var ShouldFollowOrientation:logic` (copy the target's location / rotation into the render pose).
- **`fort_boom_arm_camera_modifier`**: yaw/pitch from **player input**. `var BoomOffset:vector3` (rotation happens at the base, before the offset), `IsRotationAdditive:logic` (add to the incoming rotation instead of replacing it), `var MaxForward/BackwardInterpolationFactor` (cap on boom-length lag as a factor of the default length; `< 0.0` = no cap), `BoomLengthInterpolationSettings`, and `AutoRotateSettings:fort_auto_rotate_camera_modifier_settings`. The auto-rotate settings are `var IsEnabled`, `Direction:fort_camera_auto_rotate_direction` (`Facing`/`Movement`/`MovementOrFacing`/`GlobalForward`), `WaitTime` (seconds before re-aligning), `DisableThreshold` (radians of manual rotation that turn auto-rotation off), `ShouldAutoRotateYaw/Pitch`, and `InterpolationSettings`.
- **`fort_collision_push_camera_modifier`**: sphere-casts and pushes the camera out of world geometry. `var CollisionSphereRadius`, `var SafeLocationOffset:vector3` (global-space offset from the target to the trace end), `var IgnoreEntities` / `var IgnoreEntitiesAndDescendants:[]entity` (the second wins if an entity is in both), `PushInterpolationSettings` (moving out) / `PullInterpolationSettings` (moving back in toward the pivot). The digest suggests the director's Post layer for collision, so it runs once after blending.
- **`fort_offset_camera_modifier`**: `var TranslationOffset:vector3`, `var RotationOffset:rotation`, `OffsetSpace:fort_camera_offset_space` (`CameraSpace`/`PivotSpace`/`GlobalSpace`).
- **`fort_set_translation_camera_modifier`** (`var Translation`) / **`fort_set_rotation_camera_modifier`** (`var Rotation`): *replace* the incoming location / rotation (global space) instead of offsetting it.
- **`fort_field_of_view_camera_modifier`** (experimental): `var FieldOfView` in radians, horizontal at 16:9 like `perspective_camera_component`, clamped to 1°–179°. It works by changing the lens focal length to match the sensor; orthographic cameras are unchanged.
- **Framing**: `fort_base_framing_camera_modifier` (`<abstract>`) keeps target(s) at a screen position. Concrete subclasses: **`fort_panning_framing_camera_modifier`** rotates in place (`CanYaw`, `CanPitch`), and **`fort_dolly_framing_camera_modifier`** slides along a sideways rail relative to the camera, optionally up/down too (`CanMoveHorizontally`, `CanMoveVertically`). Shared fields:
  - `var TargetEntities:[entity]float` maps each target to its weight in the framing calculation. The editor-side form is `WeightedTargets:[]fort_weighted_target_entity` (`<protected>`; a struct with `Entity`, `Weight`).
  - Ideal position: `var IdealFramingLocationScreenSpaceLeft/Up`.
  - **Dead zone** (`var DeadZoneScreenSpaceLeft/Right/Top/Bottom`): its size, in screen percentages *around the ideal framing location*. The target moves freely inside it.
  - **Soft zone** (`var SoftZoneScreenSpaceLeft/Right/Top/Bottom`): margins in screen percentages from the screen edges. Reframing engages inside it. A target outside is **forced back to its edge immediately**, so the soft zone is also the hard/safe zone.
  - Damping: `var ReframeDampingFactor`; `var LowReframeDampingFactor:?float` (when set, damping interpolates from Low at the ideal point to `ReframeDampingFactor` at the soft-zone edge); `var ReengageTimeSeconds` (ramp-up after the target leaves the dead zone; `<= 0.0` = restart instantly); `var DisengageTimeSeconds` (ramp-down after it enters; `<= 0.0` = stop instantly).
  - `ShouldInitializeWithIdealFraming:logic` (frame ideally on the first frame instead of easing in), `var TargetMovementAnticipationTimeSeconds` (look-ahead time for moving targets).
- **Interpolation settings** (`fort_camera_value_interpolation_settings`, `<concrete>` base) control how a modifier eases a value to its target. Subclasses are named `fort_<kind>_camera_value_interpolation_settings`, with `<kind>` = `pop_value` (instant), `acceleration_deceleration` (`Acceleration`, `Deceleration`, `MaxSpeed`), `critical_damper` (`DampingFactor`, spring-mass), `infinite_impulse_response` and `double_infinite_impulse_response` (no exposed fields).

To migrate 42.x code: orbit → attach + boom arm (+ collision push); fixed angle → attach (translation only) + set rotation/offset; fixed point → panning framing (`SnapToIdealFramingOnEnable` → `ShouldInitializeWithIdealFraming`).

```verse
using { /Verse.org/SceneGraph }
using { /Verse.org/SpatialMath }
using { /Fortnite.com/SceneGraphCameras }

# Third-person follow cam: follow Target's position, then a player-rotatable boom.
# Everything is transactional: if AddCamera fails, the AddModifier/set calls roll back too.
ShowFollowCam(Director:camera_director_component, Cam:perspective_camera_component, Target:entity)<transacts><decides>:cancelable =
    Cam.CameraModifiers.AddModifier(fort_attach_to_entity_camera_modifier{TargetEntity := Target, ShouldFollowTranslation := true, ShouldFollowOrientation := false})
    Cam.CameraModifiers.AddModifier(fort_boom_arm_camera_modifier{BoomOffset := vector3{Forward := -400.0, Left := 0.0, Up := 80.0}})
    set Cam.FieldOfView = DegreesToRadians(80.0)
    Director.AddCamera[Cam, 100]
```

## Gotchas

- `AddCamera` is `<decides>`: call it with `[]` in a failure context. It fails for a camera whose entity isn't in the scene yet (add a spawned entity to the scene first). Removal is only through the returned `cancelable`.
- **Radians:** `FieldOfView` (camera and modifier) and `DisableThreshold`. Porting `FieldOfViewDegrees := 90.0` to `FieldOfView := 90.0` compiles but means 90 radians; wrap it in `DegreesToRadians`.
- Targets are `var` now, so you can retarget in place (`set Attach.TargetEntity = E`, `set Framing.TargetEntities = map{E => 1.0}`). But `OffsetSpace`, `CanYaw`/`CanPitch`, `CanMoveHorizontally/Vertically`, `IsRotationAdditive`, `AutoRotateSettings`, the interpolation settings and `ShouldInitializeWithIdealFraming` are non-`var`: to change them, construct a new modifier.
- A director's own `CameraModifiers` don't touch its cameras; use `PostCameraModifiers`/`PresentationCameraModifiers`.
- `fort_field_of_view_camera_modifier` is experimental and can't ship in a published island. For a shippable FOV change, set `perspective_camera_component.FieldOfView`.
- To make a camera the player's view you still need a director (or the device-based camera stack in `devices.md`); a bare `perspective_camera_component` on an entity renders nothing by itself.
