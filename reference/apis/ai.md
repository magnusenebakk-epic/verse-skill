# NPC / AI (`/Fortnite.com/AI`)

Custom NPC behaviors, navigation, focus, guard combat actions/tethering/awareness, and sidekicks. The creator-attachable senses (`/Verse.org/Perception`) and path queries (`/Verse.org/Navigation`), both experimental, are in `perception-navigation.md`.

> **Digest = source of truth.** Exact signatures live in your build's generated `Fortnite.digest.verse`; `grep` it. See `../uefn/toolchain.md`. Verified against build 44.10.

## The shape of the system

- **You never construct or attach these components yourself** — every component, interface and data class here (`npc_actions_component`, `guard_*`, `npc_awareness_component`, sidekick/spark components, `navigation_target`, `npc_target_info`) is `<epic_internal>` (and the components `<final_super>`). The one exception is **`npc_behavior`** (`class<abstract>`, not epic_internal) — the class you subclass (below). The NPC infrastructure (an **NPC Character Definition asset** or an `npc_spawner_device`) spawns the agent and wires the components; your code *gets* them: `agent.GetNPCBehavior[]`, `Behavior.GetEntity[]` (or `(fort_character).GetEntity[]`) then the actions component among `Entity.GetComponents()` (example below).
- **Use the Scene Graph components** (`npc_actions_component`, `guard_actions_component`: current `/Verse.org` vectors, `result(...)` returns). The older per-`fort_character` interfaces `navigatable`/`focus_interface`/`fort_leashable` are `@deprecated` — port map at the end.
- All the `<suspends>` actions are **interruptible** — cancelling the arm (e.g. losing a `race`) stops the action; some (`Focus` with `?LockFocus := true`, guard `Crouch()`) never complete on their own and are *meant* to be raced.
- The plain `:void` mutators (`StopNavigation`, `Tether`/`Untether`) and `MakeNavigationTarget` are **no_rollback** — hoist them out of `if` conditions / `for` domains (error 3512). Speed is a field: `set Actions.MovementSpeedMultiplier = 1.5`.

## `npc_behavior` — your code's entry point

```verse
using { /Fortnite.com/AI }
using { /Verse.org/SceneGraph }
using { /Verse.org/SpatialMath }

my_guard_brain := class(npc_behavior):
    Waypoints:[]vector3 = array{vector3{Forward := 500.0}, vector3{Left := 500.0}}

    OnBegin<override>()<suspends>:void =
        if (Ent := GetEntity[], Actions := first (C : Ent.GetComponents(), Found := npc_actions_component[C]) { Found }):
            for (Waypoint : Waypoints):
                R := Actions.NavigateTo(MakeNavigationTarget(Waypoint))
                if (R.GetError[]) { return }
    OnEnd<override>():void = {}   # NPC removed from simulation
```

- `npc_behavior` is `class<abstract>`: override `OnBegin()<suspends>` (called when the NPC is added to the simulation — this is the brain's coroutine) and `OnEnd()` (removal). `GetAgent[]`/`GetEntity[]` are `<transacts><decides>`.
- **Attaching it is editor data** (seen in the 44.10 editor). An NPC Character Definition's **Behavior** holds one behavior modifier. For a Verse behavior that modifier is `CharacterModifier_VerseBehavior` on a definition of type Custom, or `CharacterModifier_GuardVerseBehavior` on type Guard or Participant (it also carries the guard accuracy settings); its `NPCBehaviorScript` field holds an instance of your class. An NPC Spawner device can override the script for the NPCs it spawns: `NPCBehaviorScript` on the device's `NPCBehaviorScriptComponent`. Epic's examples: `/NPCDefault/CharacterDefinitions/CharacterDefinition_FollowPlayer` and `CharacterDefinition_RandomMovement` (type Participant with the guard modifier). Writing these with the editor tools: `../uefn/editor-mcp.md`.
- Retrieve it from outside with `(agent).GetNPCBehavior[]` and downcast: `if (Brain := my_guard_brain[Agent.GetNPCBehavior[]])`.
- `OnBegin`/`OnEnd` have the default effects (`OnBegin` adds `<suspends>`), like Scene Graph lifecycle methods: they can call `<transacts>` code and use failure contexts, but can't be called from `<transacts>` code or a failure context.

## Navigation — `npc_actions_component`

- **`MakeNavigationTarget(Position)`** — overloads for **both** SpatialMath `vector3` types — and `MakeNavigationTarget(Agent:agent)` (tracks the moving agent). `navigation_target` itself is opaque.
- `NavigateTo(Target:navigation_target, ?MovementType:movement_type, ?ReachRadius:float, ?AllowPartialPath:logic)<suspends>:result(navigation_action_success_type, navigation_action_error_type)` — success `Reached`/`PartiallyReached` (destination currently unreachable), error `Invalid`/`Interrupted`/`Blocked`/`Unreachable`; both enums `<open>` (a `case` needs `_`).
- **`NavigateTo` succeeds short of the target.** With `?ReachRadius := 45.0`, guards stopped 70 to 77 cm from the target and the call returned without an error (measured on a 44.10 Launch Session), so allow for more than `ReachRadius`. After a step, don't work out "which tile am I on" from the NPC's position, which can still be on the tile before; continue from the target it just reached.
- One `NavigateTo` handles a long leg: guards ran 3,900 cm straight to a single target without leaving their line (measured on a 44.10 Launch Session).
- `GetCurrentDestination()<transacts><decides>:vector3` (`/Verse.org`), `StopNavigation()`, `Idle(?Duration)<suspends>`, `var MovementSpeedMultiplier:float` (clamped **[0.5, 2.0]**).
- `Focus(Location:vector3, ?LockFocus:logic)` / `Focus(Target:entity, ?LockFocus)` `<suspends>` — with `LockFocus := false` it completes once the NPC faces the target; `true` holds until interrupted.
- **`movement_type`** (`enum<open>`): write `movement_type.Walking`/`.Running`/`.Sprinting`. The `movement_types` module (`Walking`/`Running` constants) is `@deprecated` ("Use `movement_type` instead").
- Scene Graph meshes affect NPC routing only while `mesh_component.CanAffectNavigation` is `true` (`var`; also needs pawn-blocking collision; server-authoritative, not replicated) — otherwise NPCs path straight through them.
- Path *queries* that move nothing (reachability checks, path previews): `(entity).FindPath` — experimental, `perception-navigation.md`.

## Guard actions — `guard_actions_component` (extends `npc_actions_component`)

Guards carry this subclass, so everything under Navigation above (`NavigateTo`, `MovementSpeedMultiplier`, …) is on it too. A cast over `GetComponents()` finds it on a guard (measured on a 44.10 Launch Session); whether `GetComponent[npc_actions_component]` returns the subclass was not established. All actions `<suspends>:result(void, ai_action_error_type)` where `ai_action_error_type` = `Failure` (failed during execution) / `Canceled` / `Disallowed` (not allowed to start; `enum<open>`):

- `RoamAround(?MovementType)` — roams **anywhere** unless tethered; `Tether(Location:vector3, Radius:float)` / `Tether(Target:entity, Radius)` (cm, `/Verse.org` vector) / `Untether()` are the plain-`void` bounds.
- `MoveInRangeToAttack()` (current target; no parameter), `Attack(Target:entity)` — **the target must already be detected** (awareness below), or you get `Disallowed`.
- `Revive(Target:entity)`, `Crouch()` (**never completes unless interrupted** — race it) / `StandUp()`, `Jump()`, `Slide()`, `PlayRandomEmote()`.

## Awareness — `npc_awareness_component` / `guard_awareness_component`

- **`npc_awareness_component`**: `DetectedTargets:[]npc_target_info` (read-only), events `DetectTargetEvent`/`SeeTargetEvent` (sight sense must be active)/`HearTargetEvent` (hearing)/`TouchTargetEvent` (touch) — all `listenable(npc_target_info)` — and `ForgetTargetEvent:listenable(entity)`.
- **`guard_awareness_component`** adds obstacles (`DetectedObstacle:?entity`, `DetectObstacleEvent`/`ForgetObstacleEvent:listenable(entity)`), the primary threat (`PrimaryThreat:?npc_target_info`, `PrimaryThreatChangeEvent`), and alert state: `AlertLevel:guard_alert_level` + `AlertLevelChangeEvent:listenable(guard_alert_level)`, per-target `GetAlertLevel(Target:entity)<reads>:guard_alert_level`.
- `guard_alert_level` = `Unaware` → `Suspicious` (seen, not identified) → `Alerted` (identified) / `LostTarget` (identified but no longer visible).
- **`npc_target_info`**: `Target:entity`, `HasLineOfSight:logic`, `Attitude:team_attitude`, `LastKnownPosition` (`/Verse.org` vector3) — all externally read-only — plus `OnUpdateEvent:listenable(tuple())` (await it to react to field changes on a tracked target).
- These are the NPC's built-in senses. The `/Verse.org/Perception` sight/hearing/touch components are a separate system you attach to any entity; the digest doesn't link the two (`perception-navigation.md`).

## Sidekicks

- **`sidekick_component`** (abstract base): `GetMood()<reads>:sidekick_mood`, `var MoodOverride:?sidekick_mood` (locks the automatic mood system), `ChangeMoodEvent:listenable(tuple(sidekick_mood, sidekick_mood))` (previous, new), `PlayReaction(Reaction)<transacts><decides>` (queued, not immediate — monitor `StartPlayReactionEvent`/`StopPlayReactionEvent:listenable(sidekick_reaction)`), `var IdleAnticsEnabled:logic`.
- **`npc_sidekick_component`** (NPC sidekicks) adds `ApplyEquippedSidekickCosmetic(Agent)<transacts><decides>` (copies the agent's locker sidekick look; fails without the FortniteSidekick cosmetic look or an equipped sidekick).
- **`equipped_sidekick_component`** (an agent's own equipped sidekick; also `showable` — `var Show:logic`) adds `GetOwningAgent()<transacts><decides>:agent`, `var AutomaticReactionsEnabled:logic`, `var DefaultInteractionEnabled:logic` (the built-in player interaction).
- Moods (`enum<open>`): `Neutral`/`Combat`/`Worried`/`Bored`. Reactions (`enum<open>`): `Happy`/`Dance`/`Emote`/`Angry`/`Worried`/`Attack`/`HitReact`/`Sleeping`/`Eat`.
- **`spark_mode_component`**: the entity auto-transforms into a floating spark in impassable terrain / to cut clutter — `var SparkModeAlwaysActive:logic` forces it; `BeginSparkModeEvent`/`EndSparkModeEvent:listenable(tuple())`.

## Deprecated per-`fort_character` interfaces — port map

`(fort_character).GetNavigatable[]`/`GetFocusInterface[]`/`GetFortLeashable[]`, their interfaces and `navigation_result` are all `@deprecated` (⚠ Temporary X/Y/Z vectors). Port:

- `navigatable.NavigateTo` (same params) `:navigation_result` (`Reached`/`PartiallyReached`/`Interrupted`/`Blocked`/`Unreachable`) → `npc_actions_component.NavigateTo` `:result(...)`; `GetCurrentDestination`/`StopNavigation` → same names; `Wait(?Duration)` → `Idle(?Duration)`; `SetMovementSpeedMultiplier(F)` → `set MovementSpeedMultiplier = F`.
- `focus_interface.MaintainFocus(Location|Agent)` (never completed) → `npc_actions_component.Focus(Location|Target:entity, ?LockFocus := true)` (for an agent pass its character's `GetEntity[]`).
- `fort_leashable.SetLeashPosition`/`SetLeashAgent(…, InnerRadius, OuterRadius)` (0..20000 cm) / `ClearLeash()` → `guard_actions_component.Tether(Location|Target:entity, Radius)` / `Untether()` — one radius, and only on guards.

## Related surfaces

- **Spawning NPCs** — devices in `/Fortnite.com/Devices` (details in `devices.md`): `npc_spawner_device` (`SetNPCCharacterDefinition(...)<transacts><decides>`, `Spawn()`, `SpawnAt(Position, ?Rotation:?rotation)<suspends>:?agent` (current-namespace vectors; double-optional rotation, so pass `?Rotation := option{Rot}`; returns `false` once the spawn count is maxed), `DespawnAll(Instigator:?agent)` (positional — pass `false` for none), `GetAgents()`, `SpawnedEvent:listenable(agent)`, `EliminatedEvent`), `guard_spawner_device` (hireable Fortnite guards), `character_device` (a single interactive mannequin: `PlayEmote`, `Show`/`Hide`, `InteractedWithEvent`; no spawn or agent API), `creature_spawner_device`/`creature_placer_device` (`creature_spawner_device.SpawnAt` has no timeout — race it against a `Sleep`; see `devices.md`), `wildlife_spawner_device`, `sentry_device`, and `ai_patrol_path_device` (`Assign(Patroller:agent)`, `GoToNextPatrolGroup(Patroller:agent)`, node/patrol events) for waypoint patrols without hand-rolled `NavigateTo` loops.
- **LLM-driven conversation NPCs** — `/UnrealEngine.com/Conversations` (`persona_component`, `ai_session`): `conversations.md`.
- **Playing animations on characters** — `characters-combat.md` → `/Fortnite.com/Animation/PlayAnimation`; **combat/health** — same file.
