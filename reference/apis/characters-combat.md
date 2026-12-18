# Characters, Combat, Playspaces & Teams (`/Fortnite.com`)

The agent-centric gameplay surface: `fort_character`, character movement components, cosmetics/outfits, damage/health/shield, playspaces, teams, animation, AI, vehicles. Verified against build 44.10. The entity-level health pipeline (`health_component`) is in `health.md`.

> **Digest = source of truth.** Exact signatures live in your build's generated `Fortnite.digest.verse`; `grep` it (~14k lines — don't read it whole). See `../uefn/toolchain.md`.

## `/Fortnite.com/Characters` — `fort_character` (central)

`fort_character` is an `interface<unique><epic_internal>` implementing `positional, healable, healthful, damageable, shieldable, game_action_instigator, game_action_causer`.

The following lists show available operations. Each `[]` call needs a failure context in your code.

```verse
Char := Agent.GetFortCharacter[]            # (agent).GetFortCharacter()<transacts><decides>:fort_character
Char.GetAgent[] / Char.GetEntity[]          # bridge to agent / Scene Graph entity
Char.EliminatedEvent()                       # listenable(elimination_result)
Char.GetGlobalViewTransform()                # <transacts>; /Verse.org transform the character looks/aims from (identity scale)
Char.GetViewRotation() / GetViewLocation()   # ⚠ older pair, returns Temporary (X/Y/Z) SpatialMath
Char.GetTransform()                          # ⚠ Temporary SpatialMath (from positional)
Char.GetGlobalTransform()                    # positional ALSO exposes the current (/Verse.org) transform
Char.IsActive[] / IsDownButNotOut[] / IsCrouching[] / IsOnGround[] / IsInAir[] / IsFalling[] / IsGliding[] / IsFlying[] / IsInWater[]
Char.TeleportTo[Position, Rotation]          # <transacts><decides>; overloads for /Verse.org or Temporary vector3+rotation; applies yaw+pitch;
                                             # fails if Position is outside the playspace or the character can't fit there
Char.PutInStasis(stasis_args{AllowTurning:=…, AllowFalling:=…, AllowEmotes:=…}) / ReleaseFromStasis()
Char.Show() / Hide() / SetVulnerability(logic) / IsVulnerable[]
Char.GetLinearVelocity() / SetLinearVelocity(v) / ApplyLinearImpulse(v) / ApplyForce(v) / GetMass()   # Verse.org vectors; m/s (positions are cm), N·s, N, kg; no-ops if physics disabled
Char.JumpedEvent()                           # listenable(fort_character)
Char.CrouchedEvent() / SprintedEvent()       # listenable(tuple(fort_character, logic)) — logic = entering the state
```

- **The `fort_character` survives respawn; its entity doesn't.** There's one `fort_character` per controller, rebound to each new pawn: `GetFortCharacter[]` returns the same `fort_character` after respawn (`=` succeeds), and an `EliminatedEvent()` subscription keeps firing across deaths until the player leaves. `GetEntity[]` follows the current pawn and returns a **different entity** after respawn (measured on a 42.30 Launch Session). Cache the `fort_character`; re-fetch `GetEntity[]` (and anything hanging off the pawn entity) each life.
- **`TeleportTo[]` positions the character's center, not its feet.** A standing player's center is about 77 cm above the floor, so a `Position` at floor height fails (the character doesn't fit there) and one 100 cm above the floor succeeds (measured on a 44.10 Launch Session).
- `if (not Char.TeleportTo[Position, Rotation])` never moves the character: `not` undoes an operand that succeeded. Test for success and handle failure in `else` (`../language/failure.md` → Rollback).
- **Most actions silently fail when the character is inactive** — test `IsActive[]` when you care.
- `Show`/`Hide`/`SetLinearVelocity`/`ApplyLinearImpulse`/`ApplyForce` are plain `:void` (no_rollback) — hoist them out of `if` conditions/`for` domains.
- Instigator bridges: `(agent).GetInstigator()<transacts>:game_action_instigator`, `(game_action_instigator).GetInstigatorAgent[]:agent`.

## Character movement components (`/Fortnite.com/Characters`)

**`fort_player_character`** (`class<concrete>(entity)`) is the prefab for customizing a player character. Base an editor prefab on it and tune its components (the settings are `@editable`). Fields: `LocomotionComponent`, `SwimComponent`, `JumpComponent`, `SprintComponent`, `StrafeComponent`, `CrouchComponent`, `SlideComponent`, `BoostedJumpComponent`, `HurdleComponent`, `MantleComponent`, `GlideComponent`, `SkydiveComponent`, `DownButNotOutComponent`, `CosmeticLoadoutComponent` (below), plus `IconComponent`/`DescriptionComponent`/`PossessableComponent`. The digest has no API that assigns the prefab to players: it is selected in the editor as the level's Character Template (`../uefn/island-and-publishing.md` → Project Settings that Verse depends on).

- Each movement component is `class<final_super><epic_internal>(component, enableable)`. You can't construct one: read it off the character entity (`Char.GetEntity[]`, then `GetComponent[fort_sprint_component]`). The digest doesn't say whether stock player pawns carry these, so handle failure.
- Shared shape: each setting is `var<private> X<public>` (readable anywhere) with a `SetX(New)<transacts>` setter. `Enable()`/`Disable()` are plain `:void` (no_rollback); `IsEnabled[]` is `<transacts><decides>`. Events are `listenable(entity)` **fields** (`Sprint.EnterSprintEvent.Subscribe(F)`).
- **Units are cm and cm/s**, unlike `fort_character` velocity (m/s).

| Component | Settings | Events |
|---|---|---|
| `fort_locomotion_component` | `WalkSpeed` (minimum speed, clamps at 0), `JogSpeed`, `RunSpeed`, `Acceleration`, `AirControl` (0–1), strafe modifiers | `Enter`/`ExitInAirEvent` |
| `fort_sprint_component` | `SprintSpeed`, `SprintAcceleration`, `SprintEnergyCost` (per s), `SprintJumpEnergyCost`, `ShoulderBash` (bash through closed doors) | `Enter`/`ExitSprintEvent` |
| `fort_crouch_component` | `CrouchWalkSpeed`/`CrouchJogSpeed`/`CrouchRunSpeed`, strafe modifiers | `Enter`/`ExitCrouchEvent` |
| `fort_slide_component` | `MaxSlideSpeed` (at or below the minimum slide speed, 400 by default, the character can't slide), `SlideKick` (sliding into enemies damages them) | `Enter`/`ExitSlideEvent` |
| `fort_jump_component` | `JumpVelocity`, `JumpChainInterval` (max time between chained jumps), `JumpChainVelocityScalars:[]float` (penalty on quick successive jumps; index 0 = first jump) | `JumpEvent` |
| `fort_boosted_jump_component` | `VerticalVelocity`, `HorizontalVelocity` (jumping off a ledge while sprinting) | `BoostedJumpEvent` |
| `fort_hurdle_component` | `AutoHurdle`, `HurdleOverJumpableObjects` | `HurdleEvent` |
| `fort_mantle_component` | `MinLedgeHeight`, `MinLedgeHeightInWater` | `MantleEvent` |
| `fort_glide_component` | `TerminalVelocity`, `MaxLateralSpeed`, `LateralFriction`, `MinimumDeployHeight`, `AutoDeployHeight`, `GliderRedeploy` | `Enter`/`ExitGlideEvent` |
| `fort_skydive_component` | `FreeFall…`/`Diving…` × `TerminalVelocity`/`MaxLateralSpeed`/`LateralFriction` (diving terminal velocity blends with free-fall by dive angle), `MaxAcceleration` (cm/s²) | `Enter`/`ExitSkydiveEvent` |
| `fort_swim_component` | `SwimSpeed` (surface swimming) | `Enter`/`ExitSwimEvent` |
| `fort_down_but_not_out_component` | Downed state instead of elimination: `MaxSpeed` (crawl), `PercentageHealthAfterRevive` (0–100), `Revivable`, `TimeToRevive` (s) | `Enter`/`ExitDBNOEvent` |
| `fort_strafe_component` | `TargetLock:?entity` | — |

- **Strafe modifiers** (`fort_strafeable`, implemented by locomotion and crouch): `SidewaysSpeedModifier`/`BackwardSpeedModifier` are 0–1 multipliers that apply while jogging or running; walking keeps full speed. Moving forward always counts as running, so `RunSpeed` is the forward speed and `JogSpeed` covers the rest (such as backward).
- **`fort_strafe_component`**: without it, the character turns toward its movement direction. When enabled, a possessed character faces its owner's camera direction, or `TargetLock` if that's set to an entity with a `transform_component`.
- (experimental) creature prefabs in the same module: `boar_`/`chicken_`/`raptor_`/`wolf_template`, plus their `_cosmetic` entities and `_mesh_component`s (with material slots), and `guard_template` (a creator-customizable guard).

## Cosmetics & outfits (`/UnrealEngine.com/Characters/Cosmetics`)

- **`cosmetic_loadout_component`** (`<epic_internal>`; lives on the character entity): `CosmeticLoadout:[cosmetic_category]castable_concrete_subtype(cosmetic)` (`@editable`, read-only at runtime) and `SetCosmetic(Category, NewCosmetic)` (plain `:void`; replaces whatever is in the slot). The authored loadout applies on `OnAddedToScene` through the same path as a runtime change.
- **`fort_cosmetic_loadout_component`** (`/Fortnite.com/Characters`, the Fortnite subclass) dresses the linked Fortnite character using full Fortnite customization. Players are re-dressed in place on top of their own loadout, which stays untouched. NPCs spawned by `fort_npc_component` (native, not in the Verse API) are re-dressed in place, and their later spawns wear the outfit. A category with no cosmetic keeps the player's own look.
- **Dress players by data.** In the `fort_player_character` prefab that is the level's Character Template (above), author `CosmeticLoadoutComponent`'s `CosmeticLoadout`: map `OutfitCosmeticCategory` to your outfit class. The map was set and saved on such a prefab in the 44.10 editor (from editor Python: `../uefn/editor-mcp.md` → Properties). The authored loadout is applied when the character entity is added to the scene (first bullet), so `SetCosmetic` is for changes during play.
- Categories are `<unique>` module-level `cosmetic_category` instances: `OutfitCosmeticCategory` (`/UnrealEngine.com/Characters/Cosmetics/Outfits`).
- **`cosmetic`** (`<abstract><unique><castable>`): `Styles:[cosmetic_style]castable_concrete_subtype(cosmetic_prefab)` (`@editable`). `GetName()`/`GetDescription()`/`GetShortDescription()<reads>:message` and `GetIcon()<reads>:?texture` read the `DefaultCosmeticStyle` prefab's description and icon components. That prefab is also the fallback for styles the cosmetic doesn't provide. `cosmetic_style` (such as Fortnite or LEGO) is `<epic_internal>`.
- **Outfits** (`/Fortnite.com/Characters`): `fort_outfit_cosmetic` is abstract; the built-in `creative_mannequin_outfit` is the Creative mannequin. To make a custom outfit:
  1. Make an editor prefab based on a body-type template (`masculine_medium_`/`feminine_medium_`/`masculine_large_`/`feminine_large_outfit_template`); the template sets the body type.
  2. Remove its placeholder cube mesh component **first** (an entity holds one component per type), then add your `mesh_component`.
  3. Subclass `fort_outfit_cosmetic` in Verse, with `Styles` mapping `DefaultCosmeticStyle` to that prefab.

```verse
using { /Fortnite.com/Characters }
using { /UnrealEngine.com/Characters/Cosmetics }
using { /UnrealEngine.com/Characters/Cosmetics/Outfits }

my_outfit<public> := class<concrete>(fort_outfit_cosmetic):     # my_outfit_prefab = your editor prefab
    Styles<override>:[cosmetic_style]castable_concrete_subtype(cosmetic_prefab) = map{DefaultCosmeticStyle => my_outfit_prefab}

DressAsMannequin(Char:fort_character):void =
    if (Loadout := Char.GetEntity[].GetComponent[fort_cosmetic_loadout_component]):
        Loadout.SetCosmetic(OutfitCosmeticCategory, creative_mannequin_outfit)   # or my_outfit; :void, so not in the condition
```

## `/Fortnite.com/Game` — damage / health / shield (build your combat on this)

```verse
positional : GetTransform()<transacts>              # ⚠ Temporary SpatialMath
             GetGlobalTransform()<transacts>        # current /Verse.org SpatialMath
healthful  : GetHealth()<transacts>:float           # 0.0..MaxHealth
             SetHealth(H)<transacts>                # clamps to [1.0, MaxHealth]; CANNOT SetHealth(0) — eliminate via Damage instead
             GetMaxHealth(), SetMaxHealth(M)        # M clamps [1.0, Inf); current health RESCALES proportionally on change
shieldable : GetShield/SetShield (clamps [0.0, MaxShield]) / GetMaxShield/SetMaxShield (rescales like MaxHealth),
             DamagedShieldEvent(), HealedShieldEvent()
damageable : Damage(Amount:float), Damage(damage_args), DamagedEvent():listenable(damage_result)
healable   : Heal(Amount:float),  Heal(healing_args),  HealedEvent():listenable(healing_result)

damage_args   = struct{ Instigator:?game_action_instigator = false, Source:?game_action_causer = false, Amount:float }
damage_result = struct{ Target:damageable, Amount:float, Instigator:?game_action_instigator, Source:?game_action_causer, IsWeakpointDamage:logic }
healing_args/healing_result — analogous (no IsWeakpointDamage).
game_action_instigator / game_action_causer — marker interfaces (who/what caused it).
elimination_result = struct{ EliminatedCharacter:fort_character, EliminatingCharacter:?fort_character }
```

- **`Damage(…)`/`Heal(…)` are plain `:void` (no_rollback)** — amounts < 0 do nothing; don't call them inside `if` conditions/`for` domains.
- **Not the same system as the health pipeline.** `/UnrealEngine.com/HealthPipeline` (`health_component`, pools, modifier stacks, `damage_event` scene events) is an entity-level system for your own entities. The 44.10 digest doesn't connect it to these interfaces or to `fort_character`, so players still use the API above. See `health.md`.
- Apply damage with a known source: `Char.Damage(damage_args{Amount := 25.0, Instigator := option{Agent.GetInstigator()}})` (`Instigator` and `Source` are options). Listen: `Char.DamagedEvent().Subscribe(OnDamaged)`.
- **`fort_round_manager`** (via `entity.GetFortRoundManager[]`): `SubscribeRoundStarted(Callback:type{_()<suspends>:void})` — spawns the callback on **every** round start, **and once immediately if a round is already in progress**. On 42.30 the round manager did not cancel it: it re-ran each round until `Cancel()` was called, although the digest comment says "upon the round ending, all callbacks will be canceled" (the 44.10 digest has the same comment; not re-measured there). In practice the round reset tears down level components and their tasks — a component's round-1 callback task stopped at round end, and round 2 got a fresh component instance (measured on a 42.30 Launch Session; the fresh component confirmed on 44.10) — but don't rely on auto-cancel: `Cancel()` the subscription in `OnEndSimulation`. `SubscribeRoundEnded(Callback:type{_():void})`. Both return `cancelable` and are unannotated (`no_rollback` — call outside failure contexts / `<transacts>` code). `var RoundNumber:int` — 0 before the first round, incremented *before* RoundStarted callbacks fire, retained between rounds, reset to 0 at game end.

## Eliminations, spawns & late join

- **Subscribe once per player** to `Char.EliminatedEvent()` (a method call, not a field) for an `elimination_result`; the subscription survives respawn (above).
- **Credit:** `EliminatingCharacter` is `false` for environmental eliminations, and **a Verse `Damage()` kill names the victim as its own eliminator** (measured on 42.30), so treat killer = victim as environmental. Those self-eliminations fired no `elimination_manager_device` events (measured on 42.30). That device's `EliminatedEvent:listenable(agent)` sends the victim; its `EliminationEvent:listenable(?agent)` sends the eliminator.
- **Late joiners:** a player can have no `fort_character` yet when `PlayerAddedEvent` fires (`GetFortCharacter[]` fails). Also hook spawns with an `@editable` `team_settings_and_inventory_device`'s `TeamMemberSpawnedEvent`, deduped because it fires on every spawn.
- **Spawn protection:** `Damage()` right after a spawn or respawn is ignored for a few seconds; health stayed at 100 (measured on 42.30). Don't script or test damage in that window.

```verse
using { /Fortnite.com/Characters }
using { /Fortnite.com/Devices }
using { /Fortnite.com/Game }
using { /Fortnite.com/Playspaces }
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation }

elimination_tracker_component<public> := class<final_super>(component):
    @editable TeamSettings:[]team_settings_and_inventory_device = array{}   # one per team
    var<private> Subs:[]cancelable = array{}
    var<private> CharSubs:[agent]cancelable = map{}
    var<private> Kills:[agent]int = map{}

    # Subscriptions made here carry from the edit session into the game (same instance).
    OnBeginSimulation<override>():void =
        (super:)OnBeginSimulation()
        if (Playspace := Entity.GetPlayspaceForEntity[]):
            for (Player : Playspace.GetPlayers()) { Watch(Player) }
            set Subs += array{Playspace.PlayerAddedEvent().Subscribe(OnPlayerAdded)}
            set Subs += array{Playspace.PlayerRemovedEvent().Subscribe(OnPlayerRemoved)}
        for (Device : TeamSettings):
            set Subs += array{Device.TeamMemberSpawnedEvent.Subscribe(Watch)}

    OnPlayerAdded<private>(Player:player):void = Watch(Player)

    # Runs on every spawn; a late joiner has no fort_character until the first one.
    Watch<private>(Agent:agent):void =
        if (not CharSubs[Agent], Char := Agent.GetFortCharacter[]):
            Sub := Char.EliminatedEvent().Subscribe(OnEliminated)
            if (set CharSubs[Agent] = Sub) {}

    OnPlayerRemoved<private>(Player:player):void =
        if (Sub := CharSubs[Player]) { Sub.Cancel() }
        set CharSubs = CharSubs.RemoveKey(Player)    # RemoveKey: ../patterns.md §10
        set Kills = Kills.RemoveKey(Player)

    OnEliminated<private>(Result:elimination_result):void =
        if:
            Killer := Result.EliminatingCharacter?
            Killer <> Result.EliminatedCharacter    # a Verse Damage() kill names the victim
            KillerAgent := Killer.GetAgent[]
        then:
            Count := Kills[KillerAgent] or 0
            if (set Kills[KillerAgent] = Count + 1) {}

    OnEndSimulation<override>():void =
        for (Sub : Subs) { Sub.Cancel() }
        for (Sub : CharSubs) { Sub.Cancel() }
        set Subs = array{}
        set CharSubs = map{}
        (super:)OnEndSimulation()
```

## `/Fortnite.com/Playspaces` & `/Fortnite.com/Teams`

- **`fort_playspace`** (`GetPlayspace()` on any `creative_object_interface`, which covers your `creative_device`, a placed device and a `creative_prop`, with `using { /Fortnite.com/Devices }`; or `entity.GetPlayspaceForEntity[]`, which fails if the entity isn't in the scene): `GetPlayers()` (humans), `GetParticipants()` (humans + registered AI agents), `GetTeamCollection()`, `PlayerAddedEvent()`/`PlayerRemovedEvent()` (`listenable(player)`), `ParticipantAddedEvent()`/`ParticipantRemovedEvent()` (`listenable(agent)`).
- **`fort_team_collection`**: `GetTeams()`, `AddToTeam[Agent,Team]`, `IsOnTeam[Agent,Team]`, `GetAgents[Team]`, `GetTeam[Agent]`, `GetTeamAttitude[Team1,Team2]` **and** `GetTeamAttitude[Agent1,Agent2]` → `team_attitude` (`Friendly`/`Neutral`/`Hostile`). All except `GetTeams()` are `<transacts><decides>` (they fail on an unknown team or a teamless agent). `team` is `<unique>`, so it works as a map key (`var Scores:[team]int`). A Free-For-All island gives every player their own team (a default island reported 100 teams; measured on 42.30), so team code (`GetTeam[]`, `GetTeamAttitude[]`, `AddToTeam[]` onto a leader's team for squads) works there too.

## `/Fortnite.com/Animation/PlayAnimation`

`fort_character.GetPlayAnimationController[]` → `play_animation_controller`:

- `PlayAndAwait(AnimationSequence:animation_sequence, ?Layer:play_animation_layer, ?PlayRate:float, ?PlayCount:float, ?StartPositionSeconds:float, ?BlendInTime:float, ?BlendOutTime:float)<suspends>:play_animation_result` (`Completed`/`Interrupted`/`Error`). `play_animation_layer` is `enum<open>`: `FullBody`, or `UpperBody` (upper body while the character is moving).
- `Play(AnimationSequence, ?…):play_animation_instance` (unannotated, so no_rollback) — fire-and-hold handle: `GetState()<transacts>` (`BlendingIn`/`Playing`/`BlendingOut`/`Completed`/`Stopped`/`Interrupted`/`Error`), `Stop()` (plain `:void`), `Await()<suspends>:play_animation_result`, `IsPlaying[]`, events (`listenable(tuple())` fields) `CompletedEvent`/`InterruptedEvent`/`BlendedInEvent`/`BlendingOutEvent`.

## `/Fortnite.com/AI`

Custom NPC brains (`npc_behavior`), navigation and focus via `npc_actions_component` (`navigatable`/`focus_interface`/`fort_leashable` are deprecated), guard actions/perception with alert levels and tethering, sidekicks. Standalone sight/hearing/touch senses and pathfinding (experimental): `perception-navigation.md`.
Covered in depth in `ai.md`.

## `/Fortnite.com/Vehicles`

- **`fort_vehicle`** (`interface<unique><epic_internal>(positional, healthful, damageable, game_action_causer, showable)`; via `fort_character.GetVehicle[]`): `GetOccupants()<reads>:[]agent` (`GetPassengers()` is `@deprecated` for it), `GetDrivers()<reads>:[]agent`, `AddAgent[Agent]`/`RemoveAgent[Agent]`/`RemoveAll()`, `GetSeats()<reads>:[]fort_vehicle_seat`, `TeleportTo[Pos, Rot]` (overloads for /Verse.org or Temporary vector3+rotation), `IsOnGround[]`/`IsInAir[]`/`IsInWater[]`, read-only `Speed:float` (m/s), fuel `GetFuelRemaining()`/`GetFuelCapacity()` (**-1.0 when the vehicle doesn't use fuel**) and `SetFuelRemaining(Amount)<transacts>` (clamped to [0, capacity]), burn rates per second (read-only `FuelUsageDriving`/`FuelUsageBoosting`/`FuelUsageIdle`, each with a `SetFuelUsage…(Value)<transacts>` setter), read-only boost `BoostRemaining`/`BoostCapacity:?float` (`false` when unused).
- **`fort_vehicle_seat`**: `IsDriverSeat[]`, read-only `Occupant:?agent` (change it with `SetOccupant[?agent]`: fails if occupied; pass `false` to eject), read-only `Vehicle:fort_vehicle`.

## `/Fortnite.com/FortPlayerUtilities`

`(player).SendToLobby()<transacts>`. `(agent).Respawn(RespawnTransform:(/Verse.org/SpatialMath:)transform)<transacts>` uses the translation and the rotation's yaw; the older `Respawn(Pos, Rot)` takes Temporary vectors and also applies yaw only. Spectator queries: `(agent).IsSpectator[]`, `(player).GetPlayersSpectating()<transacts>:[]player`, `(agent).GetSpectatedAgent[]<decides><reads>:agent` (fails if not spectating an agent), `(agent).GetSpectators()<transacts>:[]agent`.

## Related

`/Fortnite.com/Progression` (`fort_quest_category`, `fort_quest_collection`) builds on the engine quest system — see `progression.md`. The entity health pipeline is in `health.md`.
