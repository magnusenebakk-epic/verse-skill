# Client Prediction (`<predicts>`)

Running chosen Verse functions on the player's own device as well as on the server, so input, movement, sound and particles respond without a network round trip. Available to creators from 44.10, in UEFN sessions and in published islands. The compile rules for `<predicts>` code and the `dictate` block are in `../language/effects.md` → `<predicts>`. This file covers what runs where, which events and systems work with it, and how to build with it.

> **Sources.** "(Epic docs)" marks statements taken from Epic's 44.10 page [Execute Client-Side Verse with Predicts](https://dev.epicgames.com/documentation/fortnite/execute-clientside-verse-with-predicts-in-fortnite) and not re-measured here; a paragraph or list introduced with that mark comes from the page as a whole. Which APIs carry `<predicts>` is from the 44.10 digests (build `CL-61568780`). Items marked "measured" were seen in a Launch Session on a 44.10 build from before the public release.

## How it works

- Without it, all creator code runs on the server: the input travels there, the code runs, and the result travels back before the player sees or hears anything.
- A `<predicts>` method subscribed to a supported event runs on the server as before and also on clients, right away. The server stays in charge: when the two disagree the server's result wins and the engine brings the client's view in line (Epic docs).
- It is opt-in per function. Code that is not marked runs on the server only, as before.
- What a client has to work with: the `<predicts>` fields of the object whose method was subscribed, and of every object reachable from it through `<predicts>` fields, for objects in range of that player. A `<predicts>` field holding a class reference syncs the reference, not the unmarked fields of the object behind it (Epic docs).
- Predicted code must compute the same thing on both sides. Nothing tells it which side it is on, and the only server-only construct is `dictate`.
- A client run is never guaranteed. Prediction can be off for a player or an island (below), and a client call can stop early, while the server always runs the whole function. Write every predicted function to be correct when only the server runs it.

## Events that start predicted code

| Event | Where it comes from | Use |
|---|---|---|
| `TriggerActivationEvent`, `BeginDetectEvent`, `DetectionOngoingEvent`, `CancelActivationEvent`, `EndDetectEvent` | `GetPlayerInput[Player].GetInputEvents(Action)` (`input.md`) | button presses and holds, stick values |
| `TickEvents.PrePhysics`, `TickEvents.PostPhysics` | every component (`scene-graph.md` → Per-frame ticks) | movement and anything that updates every frame, at the client's frame rate |

Those two rows are the full list (Epic docs).

- **Subscribe from ordinary server code**, such as `OnBeginSimulation` or a player-join handler: `Subscribe` is not `<predicts>`. The handler is a `<predicts>` method of a class: a component, a `creative_device` subclass or a plain class. It may call other `<predicts>` methods and module-level `<predicts>` functions (Epic docs).
- **Nothing else starts predicted code.** Device events, `EntityEnteredEvent`/`EntityExitedEvent` and other mesh overlap events run on the server only, and a `Sleep` loop is not an entry point: `Sleep` is not `<predicts>` on this build. For an instant pad, pickup or trigger, test distance or bounds in a predicted tick (Epic docs).
- **Built-in input actions only.** Prediction works with Fortnite's built-in actions (`/Fortnite.com/Input/Character`, `input.md`); custom input action assets are not supported yet (Epic docs).
- **Store input, act in the tick.** Input events and ticks do not run at the same rate: write the input value to a `<predicts>` field in the input handler and use it in the tick handler (Epic docs).
- **Tick order differs between client and server.** Handlers subscribed to the tick events can run in another order on a client. Read every position before writing any, or update entities that interact from one function (Epic docs).

## What predicted code can affect

(Epic docs)

| System | Predicted | What happens |
|---|---|---|
| Entity transforms (`GetGlobalTransform`, `SetGlobalTransform`) | yes, smoothed | The write sets position, rotation and scale with no collision check: a fast move passes through walls unless your code tests for hits, and a platform moved this way does not carry a character standing on it. When the server's position differs, small differences blend in and very large ones jump to the server's position |
| `sound_component`, `particle_system_component` (`Play`, `Stop`) | yes | Immediate on the client. Particles follow the entity's smoothed position. If the server does not confirm the change, playback changes to match the server |
| Player input | yes | The player's own input runs right away. Other players' input arrives a little late: the engine keeps held buttons going and fades stick and axis values until the next update |
| Fortnite character | read only | The character keeps Fortnite's own movement prediction. Predicted code can read where it is and cannot move it |
| Cameras | no | |
| Built-in physics | no | Prediction is off on an island with Enable Physics (Beta) turned on. With it off, physics math written in a predicted tick works |
| Creative devices | partly | A `creative_device` subclass can hold `<predicts>` fields and subscribe `<predicts>` methods to input events. Built-in devices, their events and their functions are server-only: keep references to them in unmarked fields and use them inside `dictate` |

Which functions and fields predicted code may use is decided by the `<predicts>` mark in the digest: the table is in `../language/effects.md` → `<predicts>`. In short: component and transform lookups, `GetGlobalTransform`/`SetGlobalTransform`, `Play`/`Stop` on sound and particle components, the math and string helpers, `Print`, and most of `/Verse.org/SpatialMath`. Not marked, so server-only: spawning and removing, `GetParent[]`, the entity and tag queries, collision queries, `mesh_component` visibility and `Enable`/`Disable`, `GetFortCharacter[]`, view and aim, random numbers, time, `Sleep`, and every device.

## Transform access on a client

(Epic docs)

- **Ordinary Scene Graph entities** can be read and moved freely. Reading an entity without a `transform_component` reads the nearest ancestor that has one, under that ancestor's rules.
- **Give every entity you move its `transform_component` on the server first.** The digest comment on `SetGlobalTransform` says predicted code on a client cannot add one, while Epic's page says a write adds one unless an ancestor follows an origin; an entity that already has the component works under both.
- **Read-only** (`GetGlobalTransform` works, `SetGlobalTransform` does not): the Fortnite character's root entity, and any entity whose transform follows another entity as its origin, directly or through an ancestor.
- **Neither call is allowed:** an entity with a simulating `keyframed_movement_component` (also while paused or stopped), an entity backed by another Fortnite actor or a Creative device, a non-root part of a character, and an entity following an origin that is not an entity, such as an actor or a socket.
- A call that is not allowed raises a Verse runtime error on the client, written to the client log, and the function stops at that line. Prediction stays on and the rest of the island is unaffected.
- A call on an entity that has not synced to that client, for example one out of range, stops the function at that line with no error.
- In both cases the server still runs the whole function, so it looks as if prediction did not run. Check a stored entity reference with `IsInScene[]` before using it.

## Setting it up

1. Mark the handler `<predicts>` and subscribe it to a supported event from server code.
2. Mark every field it reads or writes `<predicts>` (types allowed: `../language/effects.md`).
3. Put server-only work in a `dictate` block: rewards, damage, eliminations, spawning, devices, unmarked fields. On a client the block does nothing.

```verse
using { /Verse.org/Simulation }
using { /Verse.org/SceneGraph }
using { /Verse.org/SpatialMath }
using { /Verse.org/Input }
using { /Fortnite.com/Input/Character }
using { /Fortnite.com/Devices }

# On an entity that has a transform_component and a sound_component, with nothing else driving its transform.
hover_pad_component<public> := class<final_super>(component):
    @editable RewardGranter:item_granter_device = item_granter_device{}    # unmarked: used only inside dictate
    @editable CruiseSpeed<predicts>:float = 800.0
    @editable BoostSpeed<predicts>:float = 1500.0
    LapLength<predicts>:float = 10000.0
    var Boosting<predicts>:logic = false
    var Travelled<predicts>:float = 0.0
    var Driver:?agent = false                                    # unmarked: server only
    var Subs<private>:[]cancelable = array{}

    # Server-side setup, ordinary effects: subscribing is not <predicts>.
    OnBeginSimulation<override>():void =
        (super:)OnBeginSimulation()
        set Subs += array{TickEvents.PrePhysics.Subscribe(OnPrePhysics)}

    Bind<public>(Player:player):void =
        set Driver = option{Player}
        if (Input := GetPlayerInput[Player]):
            Input.AddInputMapping(TraversalMapping)
            Events := Input.GetInputEvents(Sprint)
            set Subs += array{Events.BeginDetectEvent.Subscribe(OnBoostBegin), Events.EndDetectEvent.Subscribe(OnBoostEnd)}

    # Input handlers: store the input in a <predicts> field, change sound only on the transition.
    OnBoostBegin(Player:player, Pressed:logic)<predicts>:void =
        set Boosting = true
        for (Thruster : Entity.FindDescendantComponents(sound_component)):
            Thruster.Play()

    OnBoostEnd(Player:player, HeldSeconds:float)<predicts>:void =
        set Boosting = false
        for (Thruster : Entity.FindDescendantComponents(sound_component)):
            Thruster.Stop()

    # Server and clients, every frame: the same math on both, scaled by DeltaTime.
    OnPrePhysics(DeltaTime:float)<predicts>:void =
        Speed := if (Boosting?) then BoostSpeed else CruiseSpeed
        Step := Speed * DeltaTime
        Pose := Entity.GetGlobalTransform()
        NewSpot := Pose.Translation + Pose.Rotation.GetForwardAxis() * Step
        Entity.SetGlobalTransform(transform{Translation := NewSpot, Rotation := Pose.Rotation, Scale := Pose.Scale})
        set Travelled += Step
        if (Travelled >= LapLength):
            set Travelled = 0.0
            dictate:
                GrantLapReward()    # server only: devices, rewards, unmarked fields

    GrantLapReward():void =
        if (Winner := Driver?):
            RewardGranter.GrantItem(Winner)

    OnEndSimulation<override>():void =
        for (Sub : Subs) { Sub.Cancel() }
        (super:)OnEndSimulation()
```

- The handlers are bare `<predicts>`, because `Play` and `Stop` are: a `<predicts><transacts>` function cannot call them (`../language/effects.md`).
- This example was compiled against stand-ins for the engine APIs with the signatures of the 44.10 digests. It has not been run in a session.

## Writing predicted code

(Epic docs)

- **Scale continuous movement by `DeltaTime`.** A fixed distance per tick moves faster on a client with a higher frame rate, which causes constant corrections.
- **Keep long timers and cooldowns on the server.** Small `DeltaTime` differences add up across clients. Run the clock in server code (a coroutine started with `spawn` inside `dictate`, or ordinary server code that calls `Sleep`) and share whole seconds or a ready flag through a `<predicts>` field.
- **Start and stop looping sounds on a state change.** Calling `Play()` every frame restarts the loop every frame.
- **Pool entities ahead of time on the server.** Predicted code cannot spawn. Create what is needed during setup and move it into or out of play with `SetGlobalTransform`; `Enable`/`Disable` on a `mesh_component` are server-only.
- **Never make client and server compute different results.** Changing a local inside `dictate` does that, because the block runs on the server only. Keep the math outside and only the server-only action inside.
- **Keep `<predicts>` fields few.** Mark only what predicted code reads or writes, and do not store what can be computed or read from the entity. Each extra field costs CPU and network every frame and is more state that can drift.
- **`<predicts>` changes no other effect rule.** A function called in a condition still needs `<decides>`, with `<transacts>` when it changes state, next to `<predicts>`.

## Limits and cost

(Epic docs)

- Predicted code has no per-frame time cap, so heavy predicted work lowers that player's frame rate. Avoid heavy loops and `Print` in code that runs every frame.
- The engine stops a single call that runs too long, loops too many times or nests calls too deeply. A player who keeps hitting those limits, or whose connection cannot keep up with the updates, gets prediction turned off, and the island runs server-only for that player. An ordinary Verse runtime error stops only that call.
- In a UEFN edit session, hitting the call limits shows an on-screen warning instead of turning prediction off, and network overload only logs a warning. A broken network stream still turns it off.
- Epic's figures for the most predicted work per frame, under steady network conditions and before art, rendering and other gameplay take their share:

| Work per frame | PC 60 fps | PS5 60 fps | Switch 2 60 fps | PS4 60 fps | PS4 30 fps | Switch 30 fps |
|---|---|---|---|---|---|---|
| Entities with an empty predicted tick | 1200 | 730 | 430 | 190 | 420 | 340 |
| Entities that move every frame | 260 | 260 | 140 | 62 | 130 | 130 |
| Transform reads, across 50 entities | 19000 | 9900 | 3500 | 750 | 2700 | 2600 |
| `int` field writes, 8 per ticking entity | 2000 | 1800 | 1100 | 510 | 900 | 810 |

## Debugging

- **Is prediction on?** The client network stats overlay shows `Predicts: On`, or a red `Predicts: Auto-disabled` when it was turned off during the game; the line is hidden when prediction is off or blocked by physics (Epic docs).
- **Client output.** A `Print` in a client run goes to that client's log, not to the editor log (measured: the line reads `LogVerse: <predicts> <message>`; `../uefn/debugging.md` → Where output goes). Client output for `Print` exists in UEFN edit sessions only (Epic docs).
- **A handler subscribed by a runtime-spawned entity** in its `OnBeginSimulation` ran on the client as well (measured).

| Symptom | Likely cause | Check |
|---|---|---|
| Input does nothing | the mapping is not active, or `Subscribe` never ran | `AddInputMapping` ran for that player and `GetPlayerInput[Player]` succeeded on the server |
| It works but still lags | the function is not running on the client | it is marked `<predicts>`; the event is an input event or a component tick; Enable Physics (Beta) is off; the response is outside `dictate`; the overlay shows `Predicts: On` |
| The function stops partway on the client while the server carries on | a transform access that is not allowed, or an entity that has not synced | Transform access above; the client log; `IsInScene[]` before using a stored entity |
| Compile error on a field, an override or a condition | unsupported field type, `<predicts>` repeated on an override, an unmarked field outside `dictate`, a missing `<decides>` or `<transacts>` | `../language/effects.md` → `<predicts>` |
| Warning banner in an edit session, or prediction turns off during the game | too much predicted work | fewer per-frame loops, `Print` calls and field writes |

## Related

- Compile rules, allowed field types, `dictate`, and the table of marked APIs: `../language/effects.md` → `<predicts>`.
- Input events, built-in actions and mappings: `input.md`.
- Per-frame ticks, transforms and built-in components: `scene-graph.md`.
- Where server and client output goes: `../uefn/debugging.md`.
