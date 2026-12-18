# Debugging, Networking & the Blueprint → Verse Map

Seeing what creator Verse does, what reaches clients, and how Blueprint/GAS habits map to Scene Graph. Failure/error semantics: `../language/failure.md`. `log`/`debug_draw` signatures: `../apis/engine.md`. Editor MCP: `editor-mcp.md`.

## Print vs log

| | `Print` (`/Verse.org/Verse`, no `using` needed) | `log` (`/UnrealEngine.com/Temporary/Diagnostics`) |
|---|---|---|
| Call | `Print(Msg, ?Duration, ?Color)`; `string`, `message` or `diagnostic` | `Logger:log = log{Channel := my_log}`; `Logger.Print(Msg, ?Level)`, `Logger.PrintCallStack(?Level)` |
| Effects | `<transacts>` (and `<predicts>` for `string`/`message`, not `diagnostic`): OK in `<transacts>` code and `if` conditions, not in `<computes>`/`<reads>` | `<computes>` (and `<predicts>` for `Print(string)`, not `diagnostic`/`PrintCallStack`): callable anywhere |
| Output | **on screen and in the log** | **log only**, prefixed with the channel class name |
| Levels | — | `Debug`, `Verbose`, `Normal` (default), `Warning`, `Error` |

- **Gate `Print` behind a debug flag** — it puts text on every player's screen; `log` stays off the HUD. Debug strings needn't be localized; player-facing text still goes through `Msg*<localizes>`.
- **Tag every line** with a plain-text tag (`"ZONE entered"`) and filter on it; regex-special characters such as `[` break MCP log filters. Print a version tag at startup: a running session keeps old code until pushed (`toolchain.md`).

## Where output goes

- **Launch Session:** the **editor** Output Log (file `%LOCALAPPDATA%\UnrealEditorFortnite\Saved\Logs\UnrealEditorFortnite.log`). A `Print` line is in category `LogVerseFramework` and reads `LogVerseFramework: : <message>` (measured on a 44.10 Launch Session; `log` output was not checked there). `Print` also shows on screen and in the in-game Log tab.
- **Fortnite client log** (`%LOCALAPPDATA%\FortniteGame\Saved\Logs\FortniteGame.log`): has no server-side Verse prints. It does have the prints of `<predicts>` code that ran on that client, as `LogVerse: <predicts> <message>` (measured on a 44.10 Launch Session). Which code runs on a client: `../apis/client-prediction.md`.
- **Window → Message Log → "Verse Diagnostics"**: Verse diagnostics with clickable source links.
- **Published islands:** runtime-error call stacks are in the Content Service Portal, project → Verse tab, kept 30 days.
- **A rolled-back `Print` still appears**, tagged "(Rolling Back)".

## Failure vs runtime error

- **Failure is control flow** — `Arr[99]`, a missing map key, a failed cast, `Int[NaN]`, `int/int` by zero — handled by `if`/`or`/`for` filters; nothing is logged.
- **A runtime error is fatal**: the transaction rolls back and the error **terminates the active content scope** (its whole task group is cancelled). Plan for "Verse is dead for this session" — the official docs say a runtime error stops all further Verse code.

| Trigger | Notes |
|---|---|
| `Err("msg")` | A `Print` in the same transaction just before it is logged "(Rolling Back)" — put the diagnostic in the `Err` message |
| Integer overflow | `[BPVM]` (all creator code): "A math intrinsic failed." Clamp before multiplying |
| Recursion depth 120 | Counts the awaiting caller chain across suspensions (`../gotchas.md` → Control flow) |
| 100M loop iterations per world tick; 9.0 s wall clock per task resume | Slice heavy work with `Sleep(0.0)` between slabs |
| A departed player used as a module-scope `weak_map` key | Check `P.IsActive[]` after any suspension (`../language/persistence-evolution.md`) |

- Limits are server config (hotfixable). `Sleep(0.0)` resets the iteration and time counters; `Sleep(-1.0)` returns without suspending and resets nothing.
- **Observed once (42.30 Launch Session):** after a deliberate `Err` the editor stopped answering MCP calls and later closed (`editor-mcp.md`). Test runtime errors with someone at the editor.

## debug_draw

```verse
using { /Verse.org/Colors }
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation }
using { /UnrealEngine.com/Temporary/Diagnostics }

zone_log := class(log_channel){}
zone_draw := class(debug_draw_channel){}

zone_debug_component<public> := class<final_super>(component):
    @editable
    DebugMode:logic = false

    Logger<private>:log = log{Channel := zone_log}
    DebugDraw<private>:debug_draw = debug_draw{Channel := zone_draw}

    OnBeginSimulation<override>():void =
        (super:)OnBeginSimulation()
        Logger.Print("zone ready")
        if (DebugMode?):
            DebugDraw.ShowChannel()
            DebugDraw.DrawSphere(Entity.GetGlobalTransform().Translation, ?Radius := 50.0, ?Color := NamedColors.Yellow, ?DrawDurationPolicy := debug_draw_duration_policy.Persistent)

    OnEndSimulation<override>():void =
        DebugDraw.Clear()
        (super:)OnEndSimulation()

    # <transacts>, so <transacts> helpers and if conditions can call it too.
    DebugPrint(Text:string)<transacts>:void =
        if (DebugMode?):
            Print(Text)
```

- **Channels:** subclass `debug_draw_channel` (empty body) and pass the **class**; one channel per feature. `ShowChannel`/`HideChannel` act **for all users**; `ClearChannel` clears the channel, `Clear` only this instance's shapes. All calls are `<transacts>`.
- **Shapes:** `DrawSphere`/`Box`/`Capsule`/`Cone`/`Cylinder`/`Line`/`Point`/`Arrow`/`Text`, each with overloads for both `vector3` namespaces; options `?Color`, `?Thickness` (not on `DrawText`), `?DrawDurationPolicy` (`SingleFrame | FiniteDuration | Persistent`), `?Duration`. `DrawBox` needs a `Rotation`; `DrawCone` angles are `?AngleWidthRadians`/`?AngleHeightRadians`. `Persistent` shapes stay until cleared — `Clear()` in `OnEndSimulation`.
- **Development only:** enable **Verse Debug Draw** in Island Settings → Debug (runtime-only, never affects published islands); expect nothing in a published island. Draw on events, not every frame.

## profile

`profile("Tag"):` + a block (or `profile("Tag"). Expr`) logs the block's wall time; its value passes through (`Hits := profile("zone scan"): CountHits()`). Only synchronous work is timed and the body can't suspend — profile a loop's body, not the loop. Use it in function bodies, not field defaults. Results go to the Verse Diagnostics message log (not yet observed in a session).

## Networking expectations

- **Creator Verse runs on the server** (hooks, `OnSimulate`, class-body init) — and during the UEFN edit session, so gate gameplay on round start (`../apis/scene-graph.md` → Runtime facts). The exception is `<predicts>` code: a `<predicts>` handler subscribed to an input event or a component tick also runs on clients (`../apis/client-prediction.md`).
- **Your fields don't replicate**, except fields marked `<predicts>`, which sync to clients in range for predicted code to use (Epic docs; `../apis/client-prediction.md`). Clients see native state that does: entity transforms, `mesh_component.Visible`, sound/particle `Play`/`Stop`, keyframed-movement commands, health, inventories, `player_ui` widgets. Replicate the *intent*: one `Play()`, one `SetKeyframes`+`Play()`, one visibility flip.
- **Movement:** `keyframed_movement_component` sends one command that clients animate locally; a server-side `SetGlobalTransform` every tick reaches clients at network rate and looks steppy. Called from a `<predicts>` tick handler it also runs on the client every frame, and the engine smooths the result (`../apis/client-prediction.md`).
- **Tick rate ≈ 30 Hz** (29.9 Hz measured with a `Sleep(0.0)` loop on a 42.30 Launch Session, and held-input events arrived 33 ms apart on 44.10; server config can pick 20/30/60) — `Sleep(0.0)` ≈ 33 ms.
- **Latency you can't remove:** input handlers fire on the server when the input arrives. A `<predicts>` handler acts on the player's own client ahead of that: movement, sound and particles (`../apis/client-prediction.md`). A template ability's `CanUse` is re-evaluated on the server every 0.15 s + 0–0.1 s and replicated, so a Verse cooldown reaches the client 150–250 ms + a round trip late. UI changes take a server→client hop — don't animate UI per frame from Verse.
- Don't depend on the order one event's subscribers run in. Measure time on the server (`GetSimulationElapsedTime()`).

## Blueprint / GAS → Verse

| Blueprint / GAS | Verse / Scene Graph | Watch out |
|---|---|---|
| Actor / BP class | `entity` + components; a BP class ≈ an entity prefab (`EP_X{}` → `Parent.AddEntities(array{E})`) | First add keeps the local transform; reparenting keeps the global one |
| ActorComponent | `my_comp<public> := class<final_super>(component):` | Logic in components, not entity subclasses |
| BeginPlay | `OnBeginSimulation`, `(super:)` first | Runs in the edit session too — gate gameplay on round start |
| EndPlay / Destroy Actor | `OnEndSimulation`/`OnRemovingFromScene`, `(super:)` last; destroy = `Entity.RemoveFromParent()` | `OnSimulate` is cancelled first; cancel subscriptions here |
| Tick | Nothing by default — subscribe to the event that causes the change. Frame-coupled work only: `TickEvents.PrePhysics`/`PostPhysics` `.Subscribe`, or `.Await()` in `OnSimulate` | Tick subscriptions survive removal and `OnEndSimulation` — cancel them |
| Delay | `Sleep(Seconds)` in a `<suspends>` function | `spawn{}` it from non-suspends code |
| Set Timer / Clear Timer | A task that `Sleep`s, raced against a cancel event (below) | Spawned tasks have no creator `Cancel` — the race is the handle. Loop only for periodic effects, interval as a knob |
| Event Dispatcher | `event(t)` + an exposed `listenable` (`../patterns.md` §2) | `Signal` is no_rollback; a signal nobody awaits or subscribes to is dropped |
| Bind / Unbind | `Sub := X.Subscribe(Handler)` → `cancelable`; `Sub.Cancel()` | Store it; cancel in `OnEndSimulation` |
| Interface message through the hierarchy | `scene_event` class + `Entity.SendUp`/`SendDown`, handled in `OnReceive` (`../apis/scene-graph.md`) | Returning `true` consumes it and stops propagation |
| Begin/End Overlap | OverlapAllDynamic mesh + `EntityEnteredEvent`/`EntityExitedEvent` (`../patterns.md` §12) | Payload is the pawn entity, not an agent (§11) |
| PostLogin / Logout / respawn | `Entity.GetPlayspaceForEntity[]` → `PlayerAddedEvent()`/`PlayerRemovedEvent()`, plus `GetPlayers()` for players already in. Respawns: an `@editable` `team_settings_and_inventory_device` ref → `TeamMemberSpawnedEvent` | Cache the `fort_character`, never its entity (respawn swaps the pawn) |
| Cast To / Get Component by Class | `if (C := my_type[X])`; `Entity.GetComponent[t]`, `FindDescendantComponents(t)` | No `<castable>` needed. Descendant queries include self, ancestor queries don't |
| Spawn Actor | Prefab + `AddEntities`; VFX via a `particle_system_component` subclass | Runtime-spawned entities are removed at round end |
| DataAsset / DataTable / Curve | `class<concrete>` with `@editable` fields; `@editable` arrays of them; `editable_curve.Evaluate` | |
| Gameplay Ability / CanActivate | `fort_template_ability`; override `CanUse` (`../apis/abilities.md`) | Custom Verse logic on the ability timeline: subclass `fort_ability_point` (`AbilityPoint`) or `fort_ability_span` (`AbilitySpanStarted`/`AbilitySpanStopped`); raw `timeline_element` subclasses aren't a supported hook |
| Gameplay Effect | `damageable.Damage(damage_args{...})`, `healable.Heal` | `SetHealth` clamps to ≥ 1 — eliminate through `Damage` |
| Gameplay Tags | `my_tag := class(tag){}`; `FindDescendantEntitiesWithTag(my_tag)` | Pass the tag **type** |
| Gameplay Cue | `sound_component`/`particle_system_component` `Play()`; Niagara user params via reflected vars (`asset-reflection.md`) | |
| UMG | `/UnrealEngine.com/Temporary/UI` widgets or a widget blueprint with Verse fields, via `GetPlayerUI[P].AddWidget` (`asset-reflection.md`) | Server-driven |

Set Timer and Tick, event-first:

```verse
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation }

fuse_component<public> := class<final_super>(component):
    @editable
    FuseSeconds:float = 3.0

    DefuseEvent<private>:event() = event(){}
    var TickSub<private>:?cancelable = false

    # Set Timer: the delay races a cancel event.
    Arm<public>()<suspends>:void =
        race:
            block:
                Sleep(FuseSeconds)
                Explode()
            DefuseEvent.Await()

    Defuse<public>():void = DefuseEvent.Signal()

    # Tick: only for work that must run every frame next to physics.
    StartSpin<public>():void =
        if (not TickSub?):
            set TickSub = option{TickEvents.PrePhysics.Subscribe(OnPrePhysics)}

    OnPrePhysics(DeltaTime:float):void = {}

    Explode():void = {}

    OnEndSimulation<override>():void =
        if (Sub := TickSub?) { Sub.Cancel() }
        set TickSub = false
        (super:)OnEndSimulation()
```
