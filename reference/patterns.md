# Idiomatic Patterns (Scene Graph)

Battle-tested plumbing patterns for component-based Scene Graph games. These are engine-generic shapes — how you design *gameplay systems* on top of them is your design space, and this file deliberately stays out of it.

## 1. Component skeleton — event-reactive, not tick-driven

```verse
my_component<public> := class<final_super>(component):
    @editable var Speed:float = 100.0
    var<private> Subs:[]cancelable = array{}

    OnBeginSimulation<override>():void =
        (super:)OnBeginSimulation()
        if (Mgr := Entity.GetMyManager[]):
            set Subs += array{ Mgr.SomeEvent.Subscribe(OnSomething) }   # lifecycle-tied callback

    OnSimulate<override>()<suspends>:void =      # the component's behavior over time
        loop:
            Target := AwaitTargetSpotted()       # sleep until something HAPPENS
            race:
                Pursue(Target)                   # a sequence that plays out over time…
                AwaitTargetLost(Target)          # …interrupted by an event

    OnEndSimulation<override>():void =
        for (C : Subs) { C.Cancel() }
        set Subs = array{}
        (super:)OnEndSimulation()                # super first in begin hooks, last in end hooks
```

- **Do NOT write tick loops** (`loop { CheckStuff(); Sleep(0.1) }`). Polling for change is the imperative habit leaking back in — Verse's model is **event-reactive systems** and **gameplay expressed over time** with structured concurrency (`Await`, `race`, `sync`, plain sequencing). A `Sleep`-cadence loop is only right when the *effect itself* is periodic (a pulse every 2s), never for detecting state changes. Frame-coupled work that must run before/after physics uses `tick_events` — the exception, not the default.
- **Two ways to consume events — pick per use case.** The stored `Subs:[]cancelable` + `Subscribe(callback)` shape fits callbacks whose lifetime is the component's: subscribe in `OnBeginSimulation`/`OnAddedToScene`, cancel in the matching teardown. Events that are part of a *flow* are better `Await`ed inside a coroutine — `OnSimulate`, a `race` arm, a `branch` — where structured concurrency does the teardown for you.
- Lifecycle hooks have the default effects (`transacts|no_rollback`): they can write fields, allocate, and call `<transacts>`/`<decides>` helpers inside `if`, but can't themselves be called from `<transacts>` code or failure contexts. `OnSimulate` adds `<suspends>`.
- Component fields don't survive a round: the next round gets a fresh component (`apis/scene-graph.md` → Runtime facts). Derive state in `OnBeginSimulation`; keep cross-round data outside the component (§4).

## 2. Cancelable subscriptions: `subscribable_event` + `subscription_task`

The engine's `listenable.Subscribe` returns a `cancelable`; for your own events, wrap `event(t)` so subscribers get a cancel handle that stops a per-subscriber loop. `[42.30]` `event(t)` is only `signalable(t)` + `awaitable(t)` — it has no `Subscribe`, hence this wrapper. `[4300+]` `event(t)` implements `listenable(t)` and `MakeProxyListenable` exists.

```verse
subscribable_event<public>(t:type) := class(awaitable(t), signalable(t)):
    Event<protected>:event(t) = event(t){}
    Subscribe<public>(Callback:type{_(:t):void}):subscription_task(t) =
        subscription_task(t){ Callback := Callback, Event := Event }.Listen()
    Signal<override>(Payload:t):void = Event.Signal(Payload)
    Await<override>()<suspends>:t = Event.Await()

subscription_task<public>(t:type) := class<internal>:
    Callback:type{_(:t):void}
    Event:event(t)
    CancelEvent<private>:event() = event(){}
    Cancel<public>():void = CancelEvent.Signal()
    Listen<internal>():subscription_task(t) = spawn. CallbackLoop(); Self
    CallbackLoop<private>()<suspends>:void =
        race:
            CancelEvent.Await()
            loop:
                Payload := Event.Await()
                Callback(Payload)
```

Expose component events as `subscribable_event(payload)` fields and `.Signal(...)` them (remember: signalling is `<no_rollback>`).

**`subscription_task` cannot implement the engine `cancelable` interface.** `cancelable.Cancel()` is declared `<transacts>`, and this `Cancel` signals an event (no_rollback) — an override may reduce effects, never add no_rollback, so conformance is impossible. Store these concretely (`var Subs:[]subscription_task(payload)`). `cancelable` itself is a plain public interface (`Cancel()<transacts>`), so a creator class *can* hand out a real `cancelable` when its `Cancel` only does `<transacts>` work — e.g. a subscribable that keeps callbacks in a map field, calls them from `Signal`, and whose `Cancel` removes its own entry.

**That portable `listenable(t)`** (the same shape compiled on 42.30 and 43.10): a real `listenable`, so it slots in wherever engine events do, and `Subscribe` returns a genuine `cancelable`.

```verse
# One subscription; Cancel only does <transacts> work, so it's a real cancelable.
listenable_subscription<public>(t:type) := class(cancelable):
    Owner<public>:listenable_event(t)
    Id<public>:int

    Cancel<override>()<transacts>:void =
        Owner.Unsubscribe(Id)

listenable_event<public>(t:type) := class(listenable(t)):
    InnerEvent<private>:event(t) = event(t){}
    var Callbacks<private>:[int]type{_(:t):void} = map{}
    var NextId<private>:int = 0

    Await<override>()<suspends>:t =
        InnerEvent.Await()

    Subscribe<override>(Callback:type{_(:t):void})<transacts>:cancelable =
        Id := NextId
        set NextId += 1
        if (set Callbacks[Id] = Callback) {}
        listenable_subscription(t){Owner := Self, Id := Id}

    Unsubscribe<public>(Id:int)<transacts>:void =
        var Kept:[int]type{_(:t):void} = map{}
        for (Key -> Value : Callbacks, Key <> Id):
            if (set Kept[Key] = Value) {}
        set Callbacks = Kept

    Signal<public>(Payload:t):void =
        for (Callback : Callbacks):
            Callback(Payload)
        InnerEvent.Signal(Payload)

door_component<public> := class<final_super>(component):
    OpenedSource<private>:listenable_event(agent) = listenable_event(agent){}
    # A getter, not a field: 42.30 can't default a field from another instance field (3502).
    OpenedEvent<public>()<computes>:listenable(agent) = OpenedSource
    Open<public>(By:agent):void = OpenedSource.Signal(By)
```

- **Callbacks run synchronously inside `Signal`** — in the signaller's task, one after another, before any `Await`er resumes. A callback that needs to wait must `spawn`. `Signal` is no_rollback, so call it from unannotated code outside failure contexts.
- Outsiders see only `listenable(agent)`: they can `Subscribe`/`Await`, not `Signal`. They store the `cancelable` and cancel it in their own `OnEndSimulation`.
- Keep these classes in an early-sorting file (e.g. `_types.verse`): `[42.30]` a field default that constructs `listenable_event(t)` in a file that sorts *before* its definition is 3502 (files are analyzed in case-insensitive path order).

## 3. Tag-based manager/singleton lookup

Give a manager entity a tag; find it from anywhere via the simulation root:

```verse
my_manager_tag<public> := class(tag){}

(InEntity:entity).GetMyManager()<transacts><decides>:my_manager =
    Sim := InEntity.GetSimulationEntity[]
    MgrEntity := first{ E : Sim.FindDescendantEntitiesWithTag(my_manager_tag) }
    MgrEntity.GetComponent[my_manager]
```

## 4. Associating data with agents

There are **several ways to associate data with a `player`/`agent`** — pick per use case; don't standardize on one shape for all of a game's data.

**Round transitions reset** Verse device fields, component fields (a fresh component each round) and `weak_map(session, …)` (all measured on a 42.30 Launch Session). State that must survive a round lives in a module-scope player-keyed `weak_map` (persistent, so it counts toward the limit below).

- **Module-scoped `weak_map(session, [player]data)`** — plain per-round data, owned by the module that uses it:

  ```verse
  orb_data<public> := class: ...
  var OrbData<internal>:weak_map(session, [player]orb_data) = map{}

  (Player:player).GetOrbData()<transacts><decides>:orb_data =
      OrbData[GetSession()][Player]
  ```

  Keep each module's player data in that module — don't funnel every system's state into one shared blob. A single central accessor is fine for a genuinely shared core, not as the home for everything.

- **A map field on a manager component** — `var Data:[player]my_data = map{}` on a component in the scene; ownership and lifetime follow the manager (so it resets each round).

- **Persistent `weak_map(player, persistable)`** — cross-round and cross-session data. Limit: 4 player-keyed persistent `weak_map`s `[42.30]`, 6 `[4300+]`, counted per project (session-keyed ones don't count); at the limit at least one value type must be a class, and `[4300+]` at most 3 may have non-class values. See persistence in `language/language.md`.

- **The state-entity proxy — this one is a workaround.** Use it when a player needs *components or child entities* hung off them, because you currently **cannot attach entities/components to an `agent`/`player`**. A manager spawns one state-entity prefab per player on join (subscribe to `fort_playspace.PlayerAddedEvent`/`PlayerRemovedEvent`, round start/end via `entity.GetFortRoundManager[]`), caches it (runtime-spawned entities are removed at round end, so respawn proxies each round), and fires a `subscribable_event(player)`; systems attach their per-player components to that proxy, and per-player **watcher** objects subscribe to the player's events and tear down on leave/respawn. When agent attachment lands, attach directly and let this retire.

## 5. Typed results & error hierarchies

```verse
my_error<public> := class<computes>:                       # base
specific_error<public> := class<concrete><computes>(my_error){}
my_success<public> := class<concrete>{}

DoThing(...)<transacts>:result(my_success, my_error) =
    if (not Precondition[]). return MakeError(specific_error{})
    MakeSuccess(my_success{})

# consume:
R := DoThing(...)
if (Ok := R.GetSuccess[]) { ... }
else if (E := R.GetError[]):
    if (specific_error[E]) { Print("...") }
```

## 6. Declarative UI via `<constructor>` + `let:`

Build widget trees in a constructor, binding the runtime handles you need afterward:

```verse
MakeMyUI<public><constructor>(P:player, Source:entity)<transacts> := my_ui:
    let:
        Label := text_block:
            DefaultText := MsgReady
            DefaultTextSize := 18.0
        Stack := stack_box:
            Orientation := orientation.Horizontal
            Slots := array:
                stack_box_slot{ Widget := Label, VerticalAlignment := vertical_alignment.Center }
        Root := canvas:
            Slots := array:
                canvas_slot:
                    Widget := Stack
                    Anchors := AnchorAt(1.0, 0.5)
                    Alignment := vector2{X := 1.0, Y := 0.5}
    Player := P
    Widget := Root
    OptSlot := option{ player_ui_slot{ZOrder := 0, InputMode := ui_input_mode.None} }
```

A reusable `ui_component` base (with `Show`/`Hide`/`Initialize`, `GetPlayerUI[Player].AddWidget`, and `Shown`/`Hidden` events) plus a `ui_group` that forwards show/hide to children works well. Small helpers: `AnchorAt(x,y):anchors`, and `S2M(s)<localizes>:message = "{s}"` for **dynamic strings only** — static UI strings must be dedicated module-level `<localizes>` message fields (see `language/language.md` → Localization) or they never reach the localization table.

## 7. Spawned-entity ownership via `source_component`

When code spawns an entity on behalf of an agent, tag it with the instigator so later logic can resolve who caused it by walking up the hierarchy:

```verse
source_component<public> := class<final_super>(component): var Source:?agent = false

# on spawn:
New := Prefab{}
Sim.AddEntities(array{New})
New.AddComponents(array{ source_component{ Entity := New, Source := option{Activator} } })

# later (extension helper): check self, then ancestors
(Entity:entity).GetSource()<transacts><decides>:agent =
    if (SC := Entity.GetComponent[source_component]):
        SC.Source?
    else:
        AC := first{ C : Entity.FindAncestorComponents(source_component) }
        AC.Source?
```

## 8. Input handling (current workaround)

`subscribable`/`.Await` on input events needs a "primer" subscription:

```verse
if (Input := GetPlayerInput[Owner]):
    Events := Input.GetInputEvents(SomeInputAction)
    Events.BeginDetectEvent.Subscribe(NullCallback)   # NOTE: workaround so .Await() fires
    loop:
        Sleep(-1.0)                                    # complete immediately, don't yield
        Events.BeginDetectEvent.Await()
        Fire()
```

`NullCallback(:any):void = {}`.

## 9. Workaround for the missing iterative `sync`/`race` — recursive binary split

Since there's no `race(E : Gen){...}`, recurse over an array of `()<suspends>:t` thunks, splitting in half and combining with binary `sync:`/`race:`:

```verse
RecursiveSync<public>(Exprs:[](type{_()<suspends>:t}) where t:type)<suspends>:[]t =
    if (Mid := Floor(Exprs.Length / 2), R := Exprs.Slice[0, Mid], L := Exprs.Slice[Mid]):
        Res := sync:
            RecursiveSync(R)
            RecursiveSync(L)
        Res(0) + Res(1)
    else if (E1 := Exprs[0]) { array{E1()} }
    else { array{} }

RecursiveRace<public>(Exprs:[](type{_()<suspends>:t}) where t:type)<suspends>:t =
    if (Mid := Floor(Exprs.Length / 2), R := Exprs.Slice[0, Mid], L := Exprs.Slice[Mid]):
        race:
            RecursiveRace(R)
            RecursiveRace(L)
    else if (E1 := Exprs[0]) { E1() }
    else { Err("RecursiveRace: empty array") }
```

## 10. A utils file of extension helpers

A small `utils.verse` of shared extension methods makes the rest of the code read cleanly. The standard set (note `import(...)` for the SpatialMath aliases, and `p_interface` as the marker base for interface queries):

```verse
LUF := import(/Verse.org/SpatialMath)                       # (LUF:)vector3{...}
XYZ := import(/UnrealEngine.com/Temporary/SpatialMath)      # (XYZ:)vector3{...}

p_interface<public> := interface{}                          # base for castable interface queries
NullCallback<public>(:any):void = {}

(M:[k]v where k:subtype(comparable), v:type).RemoveKey<public>(Key:k):[k]v =
    var New:[k]v = map{}
    for (K -> Val : M, K <> Key) { set New = ConcatenateMaps(New, map{K => Val}) }
    New

(E:entity).GetFirstDescendantComponent(ct:castable_subtype(component))<transacts><decides>:ct =
    first{ C : E.FindDescendantComponents(ct) }
(E:entity).GetDescendantComponentsWithInterface(iface:castable_subtype(p_interface))<transacts>:[]iface =
    for (C : E.FindDescendantComponents(component), IF := iface[C]) { IF }
(Inv:inventory_component).GetOwningPlayer()<transacts><decides>:player =
    player[Inv.Entity] or first (A : Inv.Entity.FindAncestorEntities(entity), P := player[A]) { P }
(Agent:agent).GetInventoryRoot()<transacts><decides>:inventory_component =
    first (Child : Agent.GetEntities(), IC := Child.GetComponent[inventory_component]) { IC }
```

Interfaces you want queryable this way must be declared `interface<castable>(p_interface)`.

## 11. Pawn entity → player

Overlap events and overlap queries hand you the pawn's **root entity** (= `fort_character.GetEntity[]`) as a plain `entity`, so `agent[E]`/`player[E]` fail. Match it against each player's *current* pawn. The pawn entity changes on respawn, so never cache it; cache the `fort_character`, which survives respawn.

```verse
(Pawn:entity).GetPawnPlayer<public>()<transacts><decides>:player =
    Playspace := Pawn.GetPlayspaceForEntity[]
    Matches := for (P : Playspace.GetPlayers(), Char := P.GetFortCharacter[], Char.GetEntity[] = Pawn) { P }
    Matches[0]
```

- Needs `/Fortnite.com/Characters` and `/Fortnite.com/Playspaces`. To include NPCs, iterate `GetParticipants()` (agents) instead.
- It's O(players) per call: fine per overlap event, not per frame.

## 12. Trigger zones — Scene Graph first

1. **Mesh overlap events (the default).** Give the zone entity a mesh whose **asset** uses the OverlapAllDynamic collision preset (stock meshes are BlockAll, so they can't be walk-in zones), keep `Queryable` on, and subscribe to `EntityEnteredEvent`/`EntityExitedEvent`. The engine evaluates it once per frame, and only while something is subscribed.
2. **An entity overlap query on an interval: fallback only,** when no overlap-preset mesh fits. Use `FindOverlapHits` with a `collision_box` (half-size `Extents`, `DynamicOverlapAll` profile) and expose the interval as a cost knob.

(Islands built on devices can use `volume_device.AgentEntersEvent`/`AgentExitsEvent` instead.)

```verse
walk_in_zone_component<public> := class<final_super>(component):
    var<private> Subs<private>:[]cancelable = array{}

    OnBeginSimulation<override>():void =
        (super:)OnBeginSimulation()
        if (Mesh := Entity.GetComponent[mesh_component]):
            set Subs = array{Mesh.EntityEnteredEvent.Subscribe(OnEntered), Mesh.EntityExitedEvent.Subscribe(OnExited)}

    OnEndSimulation<override>():void =
        for (S : Subs) { S.Cancel() }
        set Subs = array{}
        (super:)OnEndSimulation()

    OnEntered(Pawn:entity):void =
        if (Player := Pawn.GetPawnPlayer[]):
            PlayerEntered(Player)

    OnExited(Pawn:entity):void =
        if (Player := Pawn.GetPawnPlayer[]):
            PlayerExited(Player)

    PlayerEntered(Player:player):void = {}
    PlayerExited(Player:player):void = {}
```

```verse
# Fallback: polls a box volume. Cost scales with 1 / PollInterval.
poll_zone_component<public> := class<final_super>(component):
    @editable
    PollInterval:float = 0.25
    @editable
    HalfExtent:float = 200.0

    var<private> Inside<private>:[]player = array{}

    OnSimulate<override>()<suspends>:void =
        Box := collision_box{Extents := vector3{Forward := HalfExtent, Left := HalfExtent, Up := HalfExtent}, CollisionProfile := CollisionProfiles.DynamicOverlapAll}
        loop:
            Sleep(PollInterval)
            Scan(Box)

    Scan(Box:collision_box):void =
        var Now:[]player = array{}
        for (Hit : Entity.FindOverlapHits(Entity.GetGlobalTransform(), Box), P := Hit.TargetComponent.Entity.GetPawnPlayer[], not Now.Find[P]):
            set Now += array{P}
        # Also fires for players who left the game while inside.
        for (P : Inside, not Now.Find[P]) { PlayerExited(P) }
        for (P : Now, not Inside.Find[P]) { PlayerEntered(P) }
        set Inside = Now

    PlayerEntered(Player:player):void = {}
    PlayerExited(Player:player):void = {}
```

- **If you track occupants, also drop them on `PlayerRemovedEvent()`**: a departed player's pawn no longer maps back to a player, so `OnExited` can't report them.
- `[42.30]` pawns already inside when you first subscribe fire `Entered`; from 43.10 they don't.
- Zones simulate during the edit session too, so gate gameplay effects on round start (`apis/scene-graph.md` → Runtime facts).

## Conventions

- **Folder = module**, mirrored by a `modules.verse` declaring the nested module tree (`Gameplay := module:` with `Stats := module:` indented beneath it, one level per folder).
- Types `snake_case`, members `PascalCase`; private fields `var<private> X<private>`.
- Generators are taken with the `first` macro (`first{ X : Gen }`); maps lose keys via `.RemoveKey`.
- Packages publish under `/yourname@fortnite.com/ProjectName/...` — cross-package imports use that full path.
- `.versefuture` files are a handy convention for experimental (live-variable) rewrites kept alongside the active `.verse` — not compiled as-is.
- **Regenerate the API digests from the current build** before trusting that a symbol is missing — bundled digests often lag the build a project targets.
