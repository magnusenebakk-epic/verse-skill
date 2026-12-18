# Idiomatic Patterns (Scene Graph)

These Scene Graph plumbing patterns include complete helpers and sketches that depend on project types or surrounding methods. Start with `using { /Verse.org/SceneGraph }` for `entity` and `component`, and `using { /Verse.org/Simulation }` for `agent`, `player`, `session`, `Sleep` and `@editable`.

## 1. Component skeleton — event-reactive, not tick-driven

This sketch assumes your own manager, event and targeting methods. The complete zone components in §12 use the pawn lookup from §11.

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

## 2. Cancelable subscriptions for your own events

`event(t)` is a `listenable(t)`: besides `Await`/`Signal` it has `Subscribe(Callback)<transacts>:cancelable`, the same shape as engine events. Expose component events as `event(t)` fields, or keep the `event` private and hand out a `listenable(t)` view so outsiders can `Subscribe`/`Await` but not `Signal`:

```verse
door_component<public> := class<final_super>(component):
    Opened<private>:event(agent) = event(agent){}
    # A getter, not a field: a field default may only read a preceding <final> field (3502).
    OpenedEvent<public>()<computes>:listenable(agent) = Opened
    Open<public>(By:agent):void = Opened.Signal(By)
```

- Subscribers store the `cancelable` and cancel it in their own `OnEndSimulation` (§1); flows `Await` it instead.
- `Signal` has the default effects (no_rollback): call it from unannotated code outside failure contexts.
- `MakeProxyListenable(L)<reads><converges>` wraps a `listenable` in a `proxy_listenable` that can't be cast back to the underlying `event` — use it when the view must be tamper-proof.
- `cancelable` is a plain public interface (`Cancel()<transacts>`), so a creator class can implement it when its `Cancel` only does `<transacts>` work.

## 3. Tag-based manager/singleton lookup

Give a manager entity a tag, then resolve its component from the simulation root. Replace the empty `my_manager` with your manager class.

```verse
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation/Tags }

my_manager_tag<public> := class(tag){}
my_manager := class<final_super>(component){}

(InEntity:entity).GetMyManager()<transacts><decides>:my_manager =
    Sim := InEntity.GetSimulationEntity[]
    MgrEntity := first{ E : Sim.FindDescendantEntitiesWithTag(my_manager_tag) }
    MgrEntity.GetComponent[my_manager]
```

## 4. Associating data with agents

There are **several ways to associate data with a `player`/`agent`** — pick per use case; don't standardize on one shape for all of a game's data.

**Round transitions reset** Verse device fields, component fields (a fresh component each round, confirmed on 44.10) and `weak_map(session, …)` (all measured on a 42.30 Launch Session). State that must survive a round lives in a module-scope player-keyed `weak_map` (persistent, so it counts toward the limit below).

- **Module-scoped `weak_map(session, [player]data)`** — plain per-round data, owned by the module that uses it:

  ```verse
  orb_data<public> := class{}
  var OrbData<internal>:weak_map(session, [player]orb_data) = map{}

  (Player:player).GetOrbData()<transacts><decides>:orb_data =
      OrbData[GetSession()][Player]
  ```

  Keep each module's player data in that module — don't funnel every system's state into one shared blob. A single central accessor is fine for a genuinely shared core, not as the home for everything.

- **A map field on a manager component** — `var Data:[player]my_data = map{}` on a component in the scene; ownership and lifetime follow the manager (so it resets each round).

- **Persistent `weak_map(player, persistable)`** — cross-round and cross-session data. Limit: 6 player-keyed persistent `weak_map`s, counted per project (session-keyed ones don't count); at most 3 may have non-class values. See `language/persistence-evolution.md`.

- **The state-entity proxy — this one is a workaround.** Use it when a player needs *components or child entities* hung off them, because you currently **cannot attach entities/components directly to an `agent`/`player`**. (One exception is verified: a sub-inventory under the player's root inventory, `apis/itemization.md`.) A manager spawns one state-entity prefab per player on join (subscribe to `fort_playspace.PlayerAddedEvent()`/`PlayerRemovedEvent()`, round start/end via `entity.GetFortRoundManager[]`), caches it (runtime-spawned entities are removed at round end, so respawn proxies each round), and signals an `event(player)` that systems `Subscribe` to (§2); systems attach their per-player components to that proxy, and per-player **watcher** objects subscribe to the player's events and tear down on leave/respawn. When agent attachment lands, attach directly and let this retire.

## 5. Typed results & error hierarchies

```verse
my_error<public> := class<computes>{}
specific_error<public> := class<concrete><computes>(my_error){}
my_success<public> := class<concrete>{}

DoThing(Allowed:logic)<transacts>:result(my_success, my_error) =
    if (not Allowed?). return MakeError(specific_error{})
    MakeSuccess(my_success{})

Handle(Allowed:logic):void =
    Outcome := DoThing(Allowed)
    if (Ok := Outcome.GetSuccess[]):
        Print("Done")
    else if (Problem := Outcome.GetError[], specific_error[Problem]):
        Print("Permission required")
```

## 6. Declarative UI via `<constructor>` + `let:`

Build widget trees in a constructor, binding the runtime handles you need afterward:

```verse
using { /Verse.org/Simulation }
using { /Fortnite.com/UI }
using { /UnrealEngine.com/Temporary/UI }

MsgReady<localizes>:message = "Ready"

my_ui<public> := class:
    Player<public>:player
    Widget<public>:widget
    OptSlot<public>:?player_ui_slot

AnchorAt(Left:float, Top:float)<computes>:anchors =
    Point := vector2{X := Left, Y := Top}
    anchors{Minimum := Point, Maximum := Point}

MakeMyUI<public><constructor>(P:player)<transacts> := my_ui:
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

A reusable `ui_component` base (with `Show`/`Hide`/`Initialize`, `GetPlayerUI[Player].AddWidget`, and `Shown`/`Hidden` events) plus a `ui_group` that forwards show/hide to children works well. Small helpers: `AnchorAt(x,y):anchors`. For player-facing text, use dedicated module-level `<localizes>` message fields for static text and parameterized `<localizes>` templates for dynamic values (see `language/modules-access.md` → Localization) — avoid a bare `"{s}"` wrapper so text reaches the localization table.

## 7. Spawned-entity ownership via `source_component`

When code spawns an entity on behalf of an agent, tag it with the instigator so later logic can resolve who caused it by walking up the hierarchy:

```verse
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation }

source_component<public> := class<final_super>(component):
    var Source:?agent = false

AttachSource(New:entity, Sim:entity, Activator:agent):void =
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

For one-shot actions prefer `BeginDetectEvent.Subscribe` (`apis/input.md`). If an input event's `Await()` does not resume, keep a primer subscription alive while waiting and cancel it via `defer` when the listening coroutine ends:

```verse
using { /Verse.org/Assets }
using { /Verse.org/Input }
using { /Verse.org/Simulation }

IgnorePress(:player, :logic):void = {}

Listen(Owner:player, Action:input_action(logic), Fire:type{_():void})<suspends>:void =
    if (Input := GetPlayerInput[Owner]):
        Events := Input.GetInputEvents(Action)
        Primer := Events.BeginDetectEvent.Subscribe(IgnorePress)
        defer { Primer.Cancel() }
        loop:
            Events.BeginDetectEvent.Await()
            Fire()
```

## 9. Workaround for the missing iterative `sync`/`race` — recursive binary split

Since there's no `race(E : Gen){...}`, recurse over an array of `()<suspends>:t` thunks, splitting in half and combining with binary `sync:`/`race:`. Split only when `Exprs.Length > 1` (`Slice[0, 0]` succeeds with an empty array, so the slice checks alone would recurse forever). `RecursiveSync` accepts an empty array; call `RecursiveRace` only with a nonempty array:

```verse
RecursiveSync<public>(Exprs:[](type{_()<suspends>:t}) where t:type)<suspends>:[]t =
    if (Exprs.Length > 1, Mid := Floor(Exprs.Length / 2), Left := Exprs.Slice[0, Mid], Right := Exprs.Slice[Mid]):
        Res := sync:
            RecursiveSync(Left)
            RecursiveSync(Right)
        Res(0) + Res(1)
    else if (E1 := Exprs[0]) { array{E1()} }
    else { array{} }

RecursiveRace<public>(Exprs:[](type{_()<suspends>:t}) where t:type)<suspends>:t =
    if (Exprs.Length > 1, Mid := Floor(Exprs.Length / 2), Left := Exprs.Slice[0, Mid], Right := Exprs.Slice[Mid]):
        race:
            RecursiveRace(Left)
            RecursiveRace(Right)
    else if (E1 := Exprs[0]) { E1() }
    else { Err("RecursiveRace: empty array") }
```

## 10. A utils file of extension helpers

A small `utils.verse` of shared extension methods makes the rest of the code read cleanly. The standard set (note `import(...)` for the SpatialMath aliases, and `p_interface` as the marker base for interface queries):

```verse
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation }
using { /UnrealEngine.com/Itemization }

LUF := import(/Verse.org/SpatialMath)                       # (LUF:)vector3{...}
XYZ := import(/UnrealEngine.com/Temporary/SpatialMath)      # (XYZ:)vector3{...}

p_interface<public> := interface{}                          # base for castable interface queries
NullCallback<public>(:any):void = {}

(M:[k]v where k:subtype(comparable), v:type).RemoveKey<public>(Key:k)<transacts>:[k]v =
    var New:[k]v = map{}
    for (K -> Val : M, K <> Key):
        if (set New[K] = Val) {}
    New

(E:entity).GetFirstDescendantComponent<public>(ct:castable_subtype(component))<transacts><decides>:ct =
    first{ C : E.FindDescendantComponents(ct) }
(E:entity).GetDescendantComponentsWithInterface<public>(iface:castable_subtype(p_interface))<transacts>:[]iface =
    for (C : E.FindDescendantComponents(component), IF := iface[C]) { IF }
(Inv:inventory_component).GetOwningPlayer<public>()<transacts><decides>:player =
    player[Inv.Entity] or first (A : Inv.Entity.FindAncestorEntities(entity), P := player[A]) { P }
(Agent:agent).GetInventoryRoot<public>()<transacts><decides>:inventory_component =
    first (Child : Agent.GetEntities(), IC := Child.GetComponent[inventory_component]) { IC }
```

Interfaces you want queryable this way must be declared `interface<castable>(p_interface)`.

## 11. Pawn entity → player

Overlap events and overlap queries hand you the pawn's **root entity** (= `fort_character.GetEntity[]`) as a plain `entity`, so `agent[E]`/`player[E]` fail. Match it against each player's *current* pawn. The pawn entity changes on respawn, so never cache it; cache the `fort_character`, which survives respawn.

```verse
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation }
using { /Fortnite.com/Characters }
using { /Fortnite.com/Playspaces }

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
- Pawns already inside when you first subscribe don't fire `Entered`.
- Zones simulate during the edit session too, so gate gameplay effects on round start (`apis/scene-graph.md` → Runtime facts).

## Conventions

- **Folder = module**, mirrored by a `modules.verse` declaring the nested module tree (`Gameplay := module:` with `Stats := module:` indented beneath it, one level per folder).
- Types `snake_case`, members `PascalCase`; private fields `var<private> X<private>`.
- Generators are taken with the `first` macro (`first{ X : Gen }`); maps lose keys via `.RemoveKey`.
- Packages publish under `/yourname@fortnite.com/ProjectName/...` — cross-package imports use that full path.
- **Regenerate the API digests from the current build** before trusting that a symbol is missing — bundled digests often lag the build a project targets.
