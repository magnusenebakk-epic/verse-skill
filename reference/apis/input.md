# Player Input

The full input stack: asset types in `/Verse.org/Assets` (`input_action(t)`, `input_mapping`), the current API in `/Verse.org/Input` (plus its experimental Scene Graph routing and `/Verse.org/Input/InputPriorities`), its deprecated engine-level predecessor `/UnrealEngine.com/ControlInput`, and built-in action/mapping catalogs (`/Fortnite.com/Input/Character`, `/Verse.org/Input/UI` and `/Gameplay`). Widget-side input consumption (`ui_input_mode`) is in `ui.md`.

> **Digest = source of truth.** Exact signatures live in your build's generated digests; `grep` them. See `../uefn/toolchain.md`. Verified against build 44.10.

## The asset types (`/Verse.org/Assets`)

- **`input_action(t)`** — `class<allocates><unique><computes><epic_internal>`: **asset-only**. You author Input Action assets in UEFN (Content Browser) and reference them via `@editable MyAction:input_action(logic)` or use the built-in module constants below — you can never construct one in code. `t` is the value type configured on the asset: digital = `logic`, analog (e.g. a trigger) = `float`, axis/pointer actions = `(/Verse.org/SpatialMath:)vector3`. `<unique>` means actions compare by identity.
- **`input_mapping`** — `class<computes><epic_internal>`: an asset bundling actions with their key/button/touch bindings. Same deal: asset-authored or built-in constant, `@editable` to reference.

## Acquisition & `player_input` (`/Verse.org/Input`)

```verse
using { /Verse.org/Assets }
using { /Verse.org/Input }
using { /Verse.org/Simulation }

EnableAction(Player:player, MyMapping:input_mapping, MyAction:input_action(logic)):?input_events(logic) =
    if (Input := GetPlayerInput[Player]):
        Input.AddInputMapping(MyMapping)
        Events := Input.GetInputEvents(MyAction)
        option{Events}
    else:
        false
```

- `AddInputMapping`/`RemoveInputMapping(input_mapping):void` — per-player, no_rollback (no effect specifiers: not callable in a failure context such as an `if`/`for` condition or from `<transacts>` code; an `if` body is fine). **An `input_action` only fires for a player while ≥1 active mapping on that player references it** — for an action of your own, forgetting `AddInputMapping` is the #1 "why no events" cause. The built-in `WeaponPrimary` and `Jump` fire without it (Built-in mappings, below).
- `AddMapping(input_mapping)<transacts>:cancelable` (**experimental**) — reference-counted alternative: each call is one hold, and the mapping stays enabled until every hold is canceled. Canceling releases only that call's hold, and `RemoveInputMapping` does **not** release these holds. Lets independent systems (a menu, an ability) share one mapping without turning it off under each other.
- `PreferredInputMethod:input_method` (`var<internal>`, so read-only for you) — `enum<open>`: `KeyboardAndMouse`/`Gamepad`/`Touch`; updates when the player switches. **There is no changed-event** — read it when you need it (e.g. on menu open), don't expect a `listenable`.
- `AvailableInputDevices:available_input_devices` (`var<internal>`) — struct of `logic` flags `Gamepad`/`Keyboard`/`Mouse`/`Touch`, live-updated on connect/disconnect. `Touch` is a platform capability and doesn't change during a session. **On desktop, `Keyboard` and `Mouse` report the platform's capability and are always true**, so they don't tell you whether a keyboard is actually plugged in. Pick button prompts from `PreferredInputMethod` instead.

## `input_events(t)` — the detection→activation state machine

```
BeginDetectEvent -> DetectionOngoingEvent -> TriggerActivationEvent -> EndDetectEvent
        \________________(early release)___> CancelActivationEvent __________/
```

| Event | Payload | Fires when |
|---|---|---|
| `TriggerActivationEvent` | `(player, t)` | all conditions met. The digest's default choice, but for the built-in `WeaponPrimary` and `Jump` it repeats while the button is held (below) |
| `CancelActivationEvent` | `(player, t, float elapsed)` | canceled before activation (e.g. released before a press-and-hold threshold) |
| `BeginDetectEvent` | `(player, t)` | detection starts (required key now down) |
| `DetectionOngoingEvent` | `(player, t, float elapsed)` | still processing (threshold not yet met) |
| `EndDetectEvent` | `(player, float elapsed)` | detection finished (no required keys down) |

All are `<predicts>` fields of type `listenable(tuple(...))`. Ordering guarantees (from the digest): `BeginDetectEvent` and `TriggerActivationEvent` may fire on the **same frame**, but Begin always fires first; **Begin/End always fire as a pair** regardless of success or cancel. The `.Await()` on these events needs a primer `Subscribe` first — workaround in `../patterns.md` §8.

- **`TriggerActivationEvent` is not a "pressed" event.** For the built-in `WeaponPrimary` and `Jump` it fired on every server tick, about 33 ms apart, for as long as the button was held (measured on a 44.10 Launch Session): a few presses gave dozens of events.
- **One-shot actions (confirm, place, buy):** subscribe to `BeginDetectEvent`, or act on the first `TriggerActivationEvent` and ignore the rest until `EndDetectEvent`.

## Client prediction: `<predicts>` handlers

A handler marked `<predicts>` and subscribed to one of the five events above also runs on clients, so the player gets a response before the server answers. How that works, what predicted code can affect, the server-only `dictate` block, a full component and troubleshooting: `client-prediction.md`. Compile rules: `../language/effects.md` → `<predicts>`.

What is specific to input:

- **Subscribe in ordinary server code.** `GetPlayerInput[]`, `GetInputEvents` and `Subscribe` are not `<predicts>`. The digest comment on `GetInputEvents` reads "Subscribe during server setup; a handler marked `<predicts>` can also run on clients".
- **Built-in actions only.** Prediction works with Fortnite's built-in input actions (below); custom input action assets are not supported yet (Epic docs).
- **Own input is immediate, other players' is late.** A player's own input runs on their client right away. Another player's input reaches that client a little late; the engine keeps held buttons going and fades stick and axis values until the next update (Epic docs).
- **Store the value, act in the tick.** Input events and ticks run at different rates: write the input to a `<predicts>` field in the handler and use it in a predicted tick handler (Epic docs).
- **The client does not run the handler once per server-side event.** A held `WeaponPrimary` gave 44 `TriggerActivationEvent` runs on the server and 15 on the client, and the client's run of a press came about 0.4 s before the server's (measured in a Launch Session on a 44.10 build from before the public release). Treat a client run as feedback, never as the count of what happened.

## Scene Graph input routing (experimental)

All of this is `@experimental` in 44.10, so it can't ship in a published island. Input arrives as `scene_event`s delivered to entities in priority order, and a handler can **consume** an event so lower layers never see it. Use it for menus or modals that must swallow gameplay input.

- `player_input.Subscribe(E:entity, Priority:rational)<transacts>:cancelable` — `E`'s components receive this player's input events in `OnReceive`. Delivery runs in descending `Priority`, with ties in subscription order. Returning `true` from `OnReceive` consumes the event and stops delivery to lower priorities. The subscription lasts until canceled; while `E` is out of the scene it receives nothing, and it resumes on re-entry without resubscribing. Actions still need an active mapping (`AddInputMapping`/`AddMapping`).
- **`/Verse.org/Input/InputPriorities`**: `Modal` > `Menu` > `HUD` > `Game` (`rational` constants: confirmation dialogs / full-screen pause, inventory, shop / radial menus and quick-slots / primary gameplay). They're widely spaced, so you can place custom priorities between them.
- **`input_event(t)`** (`class<epic_internal>(scene_event)`): `Player`, `Action:input_action(t)`, `Value:t` (zero for `EndDetect`), `Phase:input_evaluation_phase`, `ElapsedSeconds:float` (zero for `BeginDetect`/`TriggerActivation`). You can't match the generic class. Cast to **`logic_input_event`**, **`float_input_event`** or **`vector_input_event`**.
- `input_evaluation_phase` enum: `BeginDetect`/`DetectionOngoing` (every tick until trigger or cancel)/`TriggerActivation`/`CancelActivation`/`EndDetect`. It mirrors the `input_events` state machine above.

Retain the handle returned by `Bind` and cancel it when the menu closes or its component ends simulation. Replace `CloseMenu` with your own implementation.

```verse
using { /Verse.org/Input }
using { /Verse.org/Input/UI }
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation }

menu_component := class<final_super>(component):
    CloseMenu(Player:player):void = {}

    Bind(Input:player_input)<transacts>:cancelable = Input.Subscribe(Entity, InputPriorities.Menu)

    OnReceive<override>(SceneEvent:scene_event):logic =
        if (E := logic_input_event[SceneEvent], E.Action = Back):
            if (E.Phase = input_evaluation_phase.TriggerActivation) { CloseMenu(E.Player) }
            true
        else:
            false
```

## `/UnrealEngine.com/ControlInput` — the deprecated engine-level twin

**`@deprecated`** (44.10 digest: `input_events`, `GetPlayerInput` and `player_input` each say "use … from the '/Verse.org/Input' module instead") — read it only to port old code. Same `GetPlayerInput[Player]`/`player_input`/`input_events(t)` shape and the same state machine, but: **different event names**, and its `player_input` has only the three core methods — no `PreferredInputMethod`/`AvailableInputDevices`. The types are distinct — don't mix the modules; use `/Verse.org/Input`.

| `/Verse.org/Input` | `/UnrealEngine.com/ControlInput` |
|---|---|
| `BeginDetectEvent` | `DetectionBeginEvent` |
| `DetectionOngoingEvent` | `DetectionOngoingEvent` |
| `TriggerActivationEvent` | `ActivationTriggeredEvent` |
| `CancelActivationEvent` | `ActivationCanceledEvent` |
| `EndDetectEvent` | `DetectionEndEvent` |

## Built-in mappings & actions (bind to these before authoring your own)

All actions are `input_action(logic)` unless noted; default bindings from the digest comments (KBM/gamepad).

- **`/Fortnite.com/Input/Character`**: `RangedWeaponMapping` — `Reload`, `WeaponPrimary`, `WeaponSecondary`; `TraversalMapping` — `Crouch`, `Sprint`, `Jump`; `Interact`, `InteractMapping`, `Move:input_action(vector3)` (`/Verse.org/SpatialMath` vector). The digest doesn't say which mappings carry `Interact` and `Move`. (Listen to the player's existing combat/movement input without defining assets.)
  - `WeaponPrimary` and `Jump` fire for a player on the default loadout with no `AddInputMapping` call, and `WeaponPrimary` fires even when the player is unarmed, so it works as a confirm key (measured on a 44.10 Launch Session; the other actions were not measured).
- **`/Verse.org/Input/UI`** — active in UI mode when bound to an interactive UI element:
  - `MenuNavigationMapping`: `NextTab` (E / RShoulder), `PreviousTab` (Q / LShoulder), `NextPage` (C / RTrigger), `PreviousPage` (Z / LTrigger), `Back` (Esc / Back).
  - `InventoryMenuMapping`: `Use` (F / FaceTop), `Inspect` (I / FaceLeft), `Sort` (V / RThumb), `Drop` (X / LThumb).
  - `CraftingMenuMapping`: `Craft` (F / FaceTop), `Inspect`, `Favorite` (V / RThumb), `Scrap` (X / LThumb).
  - `MapMenuMapping`: `Track` (F / FaceTop), `PlaceMarker` (P / FaceLeft), `Reset` (R / LThumb), `ToggleView` (V / RThumb), `ZoomIn` (Z / LTrigger), `ZoomOut` (X / RTrigger).
  - `TouchMapping` (`input_mapping`) + `PointerSelect`, `PointerZoom`, `PointerRotate` (`PointerRotate` only is **experimental**), each `input_action(vector3)` — pointer/touch positions as viewport-space vectors (pair with deprojection below). The digest doesn't list which of these `TouchMapping` carries.
- **`/Verse.org/Input/Gameplay`**: `HotbarMapping` (mapping constant only — no individual actions exposed).

## Viewport ↔ world bridging (`/Verse.org/Input`)

- `(Player).ProjectWorldToViewport[WorldPos]<decides><reads>:vector3` — viewport coords in **centimeters**: `Left` = horizontal (positive rightward from the top-left corner), `Up` = vertical (positive upward, so on-screen points below the top have negative `Up`), `Forward` always 0. **Fails when the position is behind the camera.**
- `(Player).DeprojectViewportToWorld(ViewportPos)<reads>:deproject_results` — only `Left`/`Up` are read (`Forward` ignored; depth is unknown). Returns a `struct` with `Origin` (**the camera eye**, not the near plane — a trace from here can hit geometry that isn't visible on screen; filter out the player pawn or advance past the near clip) + `Direction` (unit ray) — trace the ray yourself to find the world hit. (Struct fields in Verse are always `<public>`, even when omitted in the digest.)

Both use `/Verse.org/SpatialMath` vectors. Typical touch-select flow: `PointerSelect` activation → `DeprojectViewportToWorld` → `FindSweepHits` along the ray (`scene-graph.md`).

## Related

- Whether a widget consumes input at all: `player_ui_slot{InputMode:ui_input_mode}` (`None`/`All`) — `ui.md`.
- Running input handlers on the client: `client-prediction.md`.
- Await-primer workaround for input events: `../patterns.md` §8.
- `scene_event`/`OnReceive` mechanics (used by the experimental routing above): `scene-graph.md`.
