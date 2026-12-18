# Building a UEFN game (Scene Graph-first)

How to structure a whole game or mode. Read `../apis/scene-graph.md` (lifecycle, runtime facts, scene events) and `../patterns.md` (plumbing) first. Island Settings, testing and publishing: `island-and-publishing.md`.

## Shape: compose small components

- **One responsibility per component**, on entities and thin prefabs: a capture zone, a spawn wave and a player tracker are separate components. State lives with the component that owns it; presentation (meshes, VFX, sound) goes on child entities.
- **Talk through events.** Cross-tree messages are scene events (`SendUp` to ancestors, `SendDown` into a subtree, handled in `OnReceive`); point-to-point notifications are a component's exposed `listenable` (`../patterns.md` §2).
- **Find once, cache, react.** Resolve collaborators (playspace, round manager, a tagged entity's component) once, then only react to events. No polling; a `Sleep` cadence only for genuinely periodic effects, with the interval as an `@editable`.
- **A coordinator is optional, not the template.** Many games need none: zones score themselves, spawners spawn. When a game genuinely has one cross-cutting rule (first team to N wins, a phase sequence), use a small rules component and keep it thin:
  - it owns only that rule and its state (e.g. this round's `[team]int` scores);
  - it hears about the world through scene events sent up to it (it sits on an ancestor) or listenables, never by reading other components' fields;
  - it acts through its own outputs: a scene event down, or a device call such as `EndRound`.
- This guide recommends components for a new game. A Verse-authored `creative_device` can also host gameplay; keep that structure when requested or when extending an existing device (`../apis/devices.md`).

## Epic devices: today's access route to some gameplay APIs

Some gameplay APIs exist only on Epic-provided devices. Reach them **from components** through `@editable` fields typed with the concrete device class. This moves to pure Scene Graph over time, so keep each device call in one small method. Catalog: `../apis/devices.md`.

| Need | API |
|---|---|
| Per-spawn and late-join setup | `team_settings_and_inventory_device.TeamMemberSpawnedEvent:listenable(agent)` (its *Team* option picks whose spawns; one device per team); `player_spawner_device.SpawnedEvent:listenable(agent)` (per pad) |
| End a round | `round_settings_device.EndRound(Agent)` (Agent's team wins), after `DisableEndRoundConditions()` if only Verse ends rounds; `team_settings_and_inventory_device.EndRound()` (its team wins) |
| End the game | `end_game_device.Activate(Agent)` (there is no zero-argument form; with the *Activating Team* option on, `Agent`'s team decides whether it ends); the device's *What to End* option picks round or game |
| Spawn and respawn | `player_spawner_device.SpawnPlayer(Player)`; `team_settings_and_inventory_device.RespawnAtPlayerSpawner(Player)` or `(Player, SpawnerGroup:[]player_spawner_device)`. All take `player`, not `agent` |

- **Field shape:** `@editable RoundSettings:round_settings_device = round_settings_device{}`; arrays work (`[]team_settings_and_inventory_device`).
- **An unbound ref is a silent no-op.** List every required ref in the setup, and print when a device event fires so the test plan proves the binding.
- **Timing:** subscribing to device events in `OnBeginSimulation` is fine (placed components simulate in the edit session and the same instance carries into the game). **Calling** device actions (`EndRound`, `SpawnPlayer`, `Activate`, …) waits until the round has started (a `SubscribeRoundStarted` callback or later), or they act during edit.
- Handlers for `listenable(?agent)` device events must take `?agent` (3509 otherwise).

## Players from a component

- **Playspace:** `Entity.GetPlayspaceForEntity[]` (fails while the entity isn't in the scene). `PlayerAddedEvent()`/`PlayerRemovedEvent()` are **functions**: `Playspace.PlayerAddedEvent().Subscribe(OnAdded)`. Seed from `GetPlayers()`, then subscribe. AI: `GetParticipants()`/`ParticipantAddedEvent()`.
- **The `fort_character` may not exist yet** at `PlayerAddedEvent` (with Join in Progress = Spawn on Next Round, not until the next round). Do player-level setup on join and character-level setup (elimination subscriptions, loadouts) on `TeamMemberSpawnedEvent`.
- **On `PlayerRemovedEvent`** drop the player's map entries and cancel their subscriptions. Gate module-scope `weak_map` access on `Player.IsActive[]`.
- **Respawn:** the `fort_character` survives (cache it); the pawn entity from `GetEntity[]` changes every life (never cache it). Measured on a 42.30 Launch Session.
- **Eliminations:** subscribe to `EliminatedEvent()` once per character; it fires for every elimination until the player leaves. `EliminatingCharacter` false or equal to `EliminatedCharacter` = environmental, no kill credit.

## Rounds from a component

- `Entity.GetFortRoundManager[]`: `SubscribeRoundStarted` (callback at every round start, and at once if a round is in progress), `SubscribeRoundEnded`, `RoundNumber` (`../apis/characters-combat.md`).
- **The round reset** (measured on a 42.30 Launch Session; fresh level components confirmed on 44.10): level components get `OnEndSimulation` and the next round gets fresh ones (fields at defaults, old tasks stopped). Runtime-spawned entities are removed; Verse device fields and `weak_map(session, …)` reset.
- So per-round state lives in component fields. Cross-round state goes in a module-scope player-keyed `weak_map` (persistent, so it also survives sessions; 6 per project; `../patterns.md` §4). Reset it yourself (e.g. when `RoundNumber` is 1), never on leave: a departed player as a key is a runtime error.
- Don't rely on the round manager to cancel anything. The digest comment says `SubscribeRoundStarted` callbacks are canceled at round end, but on 42.30 they were not (`../apis/characters-combat.md`). Cancel your own subscriptions in `OnEndSimulation`.

## Example: player tracker with late join (not compile-tested)

```verse
using { /Fortnite.com/Characters }
using { /Fortnite.com/Devices }
using { /Fortnite.com/Game }
using { /Fortnite.com/Playspaces }
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation }

# Killer is false for environmental and self-eliminations.
player_eliminated_event<public> := class(scene_event):
    Victim<public>:player
    Killer<public>:?agent

player_tracker_component<public> := class<final_super>(component):
    # One Team Settings & Inventory device per team.
    @editable
    TeamSettings:[]team_settings_and_inventory_device = array{}

    var<private> Subs<private>:[]cancelable = array{}
    var<private> EliminatedSubs<private>:[player]cancelable = map{}

    OnBeginSimulation<override>():void =
        (super:)OnBeginSimulation()
        # This hook also runs in the edit session; tracking is gameplay, so it starts with the round.
        if (RoundManager := Entity.GetFortRoundManager[]):
            RoundSub := RoundManager.SubscribeRoundStarted(OnRoundStarted)
            set Subs += array{RoundSub}

    OnEndSimulation<override>():void =
        for (S : Subs) { S.Cancel() }
        for (S : EliminatedSubs) { S.Cancel() }
        set Subs = array{}
        set EliminatedSubs = map{}
        (super:)OnEndSimulation()

    # Once per instance, since rounds recreate level components; a repeat run would be harmless.
    OnRoundStarted()<suspends>:void =
        if (Playspace := Entity.GetPlayspaceForEntity[]):
            RemovedSub := Playspace.PlayerRemovedEvent().Subscribe(OnPlayerRemoved)
            set Subs += array{RemovedSub}
            for (Device : TeamSettings):
                SpawnedSub := Device.TeamMemberSpawnedEvent.Subscribe(OnTeamMemberSpawned)
                set Subs += array{SpawnedSub}
            # Players who spawned before these subscriptions existed.
            for (Player : Playspace.GetPlayers()):
                Track(Player)

    OnTeamMemberSpawned(Agent:agent):void =
        if (Player := player[Agent]):
            Track(Player)

    # Once per player: the fort_character and its EliminatedEvent survive respawn.
    Track(Player:player):void =
        if (not EliminatedSubs[Player], FortCharacter := Player.GetFortCharacter[]):
            ElimSub := FortCharacter.EliminatedEvent().Subscribe(OnEliminated)
            if (set EliminatedSubs[Player] = ElimSub) {}
            Print("TRACKER tracking player")

    OnPlayerRemoved(Player:player):void =
        if (ElimSub := EliminatedSubs[Player]) { ElimSub.Cancel() }
        var Kept:[player]cancelable = map{}
        for (Key -> Value : EliminatedSubs, Key <> Player):
            if (set Kept[Key] = Value) {}
        set EliminatedSubs = Kept
        Print("TRACKER player removed")

    OnEliminated(Result:elimination_result):void =
        if (Victim := player[Result.EliminatedCharacter.GetAgent[]]):
            Killer:?agent = option{GetKiller[Result]}
            Entity.SendUp(player_eliminated_event{Victim := Victim, Killer := Killer})
            Print("TRACKER elimination sent up")

    GetKiller(Result:elimination_result)<transacts><decides>:agent =
        KillerCharacter := Result.EliminatingCharacter?
        KillerCharacter <> Result.EliminatedCharacter
        KillerCharacter.GetAgent[]
```

- **Setup:** an entity under the game root; `TeamSettings` = one Team Settings & Inventory device per team. A scoring component on an ancestor handles `player_eliminated_event` in `OnReceive`. Gate the test `Print`s behind a debug `@editable` before shipping (`debugging.md`).
- **Test:** Start Game → `TRACKER tracking player` once per player, nothing new on respawn; each elimination → `TRACKER elimination sent up`; a client joining mid-round → `TRACKER tracking player` when it spawns; a real second player leaving → `TRACKER player removed`.

## What to deliver for "build me a game/mode"

1. **Components and prefabs:** a table of each component, its one responsibility, the events it listens to and emits.
2. **Entity setup:** the hierarchy (which ancestor receives which scene events), the components per entity, every `@editable` value and ref.
3. **Epic devices:** which to place, the options that matter, which component field references each; Island Settings values (`island-and-publishing.md`).
4. **Launch Session test plan:** numbered steps, each with the expected tagged `Print` line; multi-client steps for anything per-player or per-team.
5. **Unverified and limits:** what wasn't compiled or run, and what needs a private version.
6. **Publishability:** no `@experimental` API (2304 blocks publishing); name any used and its publishable alternative.
