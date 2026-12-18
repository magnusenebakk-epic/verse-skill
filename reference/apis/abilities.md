# Abilities (`/UnrealEngine.com/Abilities` + `/Fortnite.com/Abilities`)

Data-driven gameplay abilities: a scene-graph `ability` description (cooldowns/targeting/CanUse) that, on `Use`, spawns an `ability_effect` prefab entity whose `ability_effect_component` runs the lifecycle. The Fortnite layer adds a template ability driven by an input action, a target query, and a **timeline** of effect elements (damage, heal, attribute modifiers, animation, particles, sound, status effects, projectiles, and custom Verse points/spans).

> **Digest = source of truth.** Exact signatures live in your build's generated digests; `grep` them. See `../uefn/toolchain.md`.

**Experimental status.** Both ability layers and the `/Verse.org/Timeline` element bases carry no `@experimental` in 44.10 (on 42.x the ability layers were experimental, so warning 2304 blocked publishing). The only experimental Timeline pieces are the standalone `timeline` class and its interrupt classes (`../language/verse-org.md`); abilities don't need them.

## Core layer — `/UnrealEngine.com/Abilities`

- **`ability_context`** (`class<concrete>`) — data passed on activation ("who fired, who helped, what got hit"): `var Instigator:?entity` (was `?agent` on 42.x; `agent` is an `entity` subclass, so `agent[E]` recovers one, but a player's pawn root entity is not an agent — `scene-graph.md`), `var Participants:[]entity`, `var Targets:[]entity`. Subclass to carry custom context for your effects.
- **`ability(context_type:subtype(ability_context), ability_effect_type:subtype(ability_effect))`** (`class<abstract>(has_icon)`) — the high-level description (can it run, cooldowns, distance/targeting). Members:
  - `Use<final>(AbilityEffectParent:entity, AbilityContext:context_type):?ability_effect_type` — **returns an option** (empty = didn't fire), not `<decides>`. No effect specifiers, so default effects: call it outside `<transacts>` code and failure contexts.
  - `CanUse(AbilityEffectParent:entity, AbilityContext:context_type)<decides><reads>:void` — the failable pre-check (overridable).
  - `BeginUseEvent`/`EndUseEvent : listenable(entity)`.
  - `MakeContext()<transacts>:context_type`, `MakeAbility()<transacts>:ability_effect_type` — factory hooks with **no default body** (a non-`<abstract>` subclass must implement them). `fort_template_ability` supplies both.
  - `var ActiveEffects:[]ability_effect_type` (private-write, has a default), `var Icon:texture` (from `has_icon`).
  - It's a **parametric class**, invariant in both parameters — the usual parametric-type toolchain hazards apply (`../gotchas.md`).
- **`ability_effect`** (`class<concrete>(entity)`) — the prefab spawned per use; carries `AbilityComponent:ability_effect_component`.
- **`ability_effect_component`** (`class<final_super>(component)`) — guaranteed on every effect prefab; owns the lifecycle:
  - protected overridables: `OnBeginUse()<transacts>`, `OnEndUse(Reason:?cancel_reason)<transacts>`, `CanCancel(Reason:cancel_reason)<transacts><decides>`.
  - `OnBeginUse` runs after the effect entity has been added to the scene (`AddEntities`), so sibling components on the effect entity already exist (`GetComponent[]` finds them) — but they may not have begun simulating yet.
  - `EndUse<final>(Reason:?cancel_reason)<transacts>` (protected), `Cancel<final>(Reason:cancel_reason)<transacts><decides>` (public; `CanCancel` is its veto hook).
  - `var Context:?ability_context`, `var Ability:?ability(ability_context, ability_effect)` (public read, protected write).
  - The old `MakeAbilityEffectComponent` factory is gone with no replacement: author your subclass on the effect prefab, or construct it like any component (`{Entity := E}`, `scene-graph.md`).
- **`cancel_reason`** (`class<abstract><castable>`) — lightweight "why did it end" tag; base subclasses `ability_ended`, `ability_removed_from_scene`. Downcast with `[]` to inspect.

## Timeline base — `/Verse.org/Timeline`

Not abilities-specific, but abilities are its main consumer (general docs, including the public `Update`/`Begin`/`End` hooks and the standalone `timeline` class: `../language/verse-org.md`). All elements are `cancelable`.

- **`timeline_element`** (`class<abstract>(cancelable)`) — root base. `@editable Order:rational` orders elements at the same time: Begin/Update run in ascending `Order`, End in descending.
- **`timeline_element_point`** (`class<abstract>`) — one instant: `var Time:float` (`@editable`, private-write; `SetTime(NewTime)<transacts>`). May be ±`Inf`; **`NaN` is never updated or queried**. Fires at most once across continuous update ranges. `@editable CanUpdateForwards`/`CanUpdateBackwards:logic` gate it by playback direction.
- **`timeline_element_span`** (`class<abstract>`) — a range: `var BeginTime` (default `0.0`) / `var EndTime` (default `Inf`), both `@editable`, private-write; `SetRange(NewBeginTime, NewEndTime)<transacts>`. Must keep `BeginTime <= EndTime` and non-NaN or the element is ignored. **Zero-duration spans (`BeginTime = EndTime`) never Begin/Update/End**; otherwise a span gets ≥1 Update between Begin and End.
- **Custom logic in an ability: subclass `fort_ability_point`/`fort_ability_span`** (below). On 42.30, raw `timeline_element_point`/`_span` subclasses compiled but never ran in an ability (their hooks were Epic-internal; overriding was 3593). 44.10 makes those hooks public, but whether an ability runs overrides on raw (non-`fort_ability_*`) elements is unverified, so stick to the `fort_ability_*` bases.

## Template abilities — `/Fortnite.com/Abilities`

- **`fort_template_ability`** (`class(ability(ability_context, fort_template_ability_effect))`) — the data-driven shape. **Not parametric and not `<abstract>`:** the context is fixed to `ability_context` and the effect to `fort_template_ability_effect`. It supplies `var ActiveEffects:[]fort_template_ability_effect`, `MakeContext()<transacts>:ability_context` and `MakeAbility()<transacts>:fort_template_ability_effect`; subclass it to override `CanUse`. `@editable` fields:
  - `var InputTrigger:?input_action(logic)` — activation binding (input actions: `input.md`). Only Boolean "pressed" triggers count (value above 0.5). **`CanUse` polling:** for template abilities with an `InputTrigger` (item-equipped abilities only while equipped), the server re-evaluates `CanUse` every 0.15 s + a random 0–0.1 s (server-tunable) and caches the result in a replicated value; `Use` also re-checks `CanUse` live. Keep `CanUse` cheap.
  - `var TargetQuery:?ability_target_query` — who it can hit (below).
  - `var AbilityElements:[]timeline_element` — the effect timeline (elements below).
  - Also public but not `@editable`: `var SpecHandle:fort_ability_spec_handle` (empty struct) and `OnRep_SpecHandle()` — native plumbing; leave them alone.
- **`fort_template_ability_effect`** (`class<concrete>(ability_effect)`) / **`fort_template_ability_effect_component`** (`class(ability_effect_component)`) — the matching prefab pair. Note `OnBeginUse`/`OnEndUse` here are **`<override><final>`** — you cannot override them further; customize via timeline elements (including `fort_ability_point`/`_span`) and `CanCancel` (still overridable). The final `OnBeginUse` validates `Context` and `Ability` and, if either is missing, ends the use with `fort_cancel_reason_invalid`. The component also overrides `OnReceive(SceneEvent:scene_event):logic`.
- Cancel reasons: `fort_cancel_reason_ended` / `_canceled` / `_invalid` (all `class<final><castable>`).

### Custom Verse elements

Both run on the server. Subclass, override, and add instances to `AbilityElements`; the bases themselves do nothing.

- **`fort_ability_point`** (`class(fort_ability_timeline_element_point)`) — override `AbilityPoint(AbilityEffect:ability_effect_component)<suspends>:void`: called once when the timeline reaches `Time`.
- **`fort_ability_span`** (`class(fort_ability_timeline_element_span)`) — override `AbilitySpanStarted(AbilityEffect)<suspends>` (at `BeginTime`; canceled when the span stops) and `AbilitySpanStopped(AbilityEffect)<suspends>` (at `EndTime`, **or when the ability ends first — including `EndTime = Inf`**).
- Running hooks are **canceled when the ability ends**; work you `spawn` from them keeps running (clean it up yourself). Read the activation data via `AbilityEffect.Context?`.

```verse
using { /Fortnite.com/Abilities }
using { /Fortnite.com/Characters }
using { /Fortnite.com/Playspaces }
using { /UnrealEngine.com/Abilities }
using { /Verse.org/Simulation }

# <concrete>: instanced inline in the details panel, so every field needs a default.
pulse_damage_point := class<concrete>(fort_ability_point):
    @editable Pulses:int = 3
    @editable DamagePerPulse:float = 10.0
    @editable Interval:float = 0.5

    AbilityPoint<override>(AbilityEffect:ability_effect_component)<suspends>:void =
        if (Ctx := AbilityEffect.Context?, Playspace := AbilityEffect.Entity.GetPlayspaceForEntity[]):
            for (I := 1..Pulses):
                # Targets may hold agents or pawn root entities (unverified; scene-graph.md): match both.
                for (P : Playspace.GetPlayers(), C := P.GetFortCharacter[], Pawn := C.GetEntity[], (Ctx.Targets.Find[Pawn] or Ctx.Targets.Find[P])):
                    C.Damage(DamagePerPulse)
                Sleep(Interval)   # the whole loop is canceled if the ability ends first
```

### Timeline element catalog (add to `AbilityElements`)

Editor ranges: amounts, durations, `DamagePerSecond`, `EaseIn`/`EaseOut` are ≥ 0, and ability spans' `BeginTime`/`EndTime` are ≥ 0 (unlike the base span's ±`Inf`).

Points (base `fort_ability_timeline_element_point`, `class<concrete>`; set `Time`):

- **`fort_ability_damage_point`** — `Amount:float`, `Behavior:fort_damage_behavior` (`enum<open>`: `EffectiveDamage`/`Health`/`Shield` — open, so `case` needs `_`). Damage semantics: `characters-combat.md`.
- **`fort_ability_heal_point`** — `Amount`, `Behavior:fort_heal_behavior` (`enum<open>`: `EffectiveHealth`/`Health`/`Shield`).
- **`fort_ability_attribute_modifier_point`** (`class<concrete><final>`) — temporary stat change: `AttributeModifiers:[]fort_attribute_modifier`, `ApplyToInstigator`/`ApplyToTargets:logic`, `Duration:float` (seconds). `fort_attribute_modifier` (`struct<concrete>`): `Attribute:fort_ability_attribute` (`enum<open>`: `MaxHealth`/`MaxShields`/`Speed`/`Gravity`), `Modifier:fort_ability_attribute_modifier` (`enum<open>`: `Add`/`Multiply`/`Override`), `Value:float`.
- **`fort_ability_projectile_point`** — `Projectile:concrete_subtype(projectile_template)` (class handle, not an instance; defaults to the base template), `SpawnOffset:transform` (Verse.org SpatialMath; local offset from the spawn socket — muzzle nudge).
- **`fort_ability_particle_system_element_point`** — `ParticleSystem:particle_system`, `var ParticleAttachment:fort_ability_attach_socket`.
- **`fort_ability_sound_element_point`** — `Sound:sound_wave`.
- **`fort_ability_status_effect_point`** — `var StatusEffectDuration:float`; `<final>` subclasses `fort_ability_status_effect_icy_feet_point`/`_slap_point`/`_pepper_point`/`_burn_point`; the burn point adds `var DamagePerSecond:float`.
- **`fort_ability_status_effect_removal_point`** (`class<final>`) — `StatusEffects:[]concrete_subtype(fort_ability_status_effect_point)` (class handles of the status effects to remove).
- **`fort_ability_remove_item_participant_point`** — no fields; by its name, removes the item from the ability's participant.

Spans (base `fort_ability_timeline_element_span`, `class<concrete>`; set `BeginTime`/`EndTime`):

- **`fort_ability_animation_element_span`** — `AnimationSequence:animation_sequence`, `AnimationLayer:play_animation_layer` (`enum<open>`: `FullBody`/`UpperBody`, from `/Fortnite.com/Animation/PlayAnimation` — the same enum as `PlayAndAwait`'s `?Layer`, `characters-combat.md`), `EaseIn`/`EaseOut:float`.
- **`fort_ability_attribute_modifier_span`** (`class<concrete><final>`) — as the point form minus `Duration`: the modifiers last for the span.
- **`fort_ability_particle_system_element_span`**, **`fort_ability_sound_element_span`** — as the point forms, but active over the span.

`fort_ability_attach_socket` (`enum<open>`, so `case` needs `_`): `Root`/`LeftHand`/`RightHand`/`Head`/`Chest`/`LeftFoot`/`RightFoot`.

### Target queries

`ability_target_query` (base) → `fort_self_ability_target_query` (caster only; `self_ability_target_query` is a `@deprecated` alias, discontinued at 44.00), `fort_reticle_ability_target_query{Targets:[]fort_target_query_affiliation, Range:float}` (aim-at), `fort_wedge_ability_target_query{Targets, Radius, Angle, Height, HeightOffset}` (cone/AoE). Wedge `Angle` is in **radians** (editor range 0–2π; renamed from `CentralAngle`, which took degrees); `Height`/`HeightOffset` are undocumented (by name, the wedge's vertical extent and offset; `HeightOffset` has no minimum). `Targets` is an **array**. `fort_target_query_affiliation` is `enum<open>`: `Friendly`/`Neutral`/`Hostile` (no `Any`; list all three; `case` needs `_`).

### Projectiles

- **`fort_projectile_component`** (`class<final_super>(component)`) — `GetInstigator()<transacts><decides>:entity` (the entity that fired it; returned `agent` on 42.x), `GetSource()<transacts><decides>:entity` (the weapon/launcher/effect), `var Speed`/`Range`/`Gravity`/`LifetimeAfterStop:float` (`@editable`, private-write; **cm/s, cm travelled before it's cleared, cm/s² — 0 gravity = straight line, seconds it lingers after stopping before despawn**; runtime `SetSpeed`/`SetRange`/`SetGravity`/`SetLifetimeAfterStop`), `HandleCollision(Result:projectile_impact_result)`, `OnImpactEvent:listenable(projectile_impact_result)`.
- **`projectile_impact_result`** (`struct<concrete>`) — world-space `Location`/`Normal` (Verse.org `vector3`), `HitEntity:?entity` (**empty for world geometry**).
- **`projectile_template`** (`class<concrete>(entity)`) — the base projectile entity. Its constructor is no longer `<internal>`, but the projectile point takes a class handle, so derive prefabs and reference them via `concrete_subtype(projectile_template)` (as in `fort_ability_projectile_point.Projectile`). Carries `ProjectileComponent:?fort_projectile_component` (derived entities can change it).

### Item integration

**`fort_item_ability_component`** (`class<final><final_super>(component)`) — put on an item entity to grant abilities: `var ItemAbilities` vs `var ItemEquippedAbilities` (only while the item is equipped) — both `@editable`, private-write `[]?ability(ability_context, ability_effect)`, with runtime `AddItemAbility(InAbility)<transacts>`/`AddItemEquippedAbility(InAbility)<transacts>`; `var Equipped:logic` reflects state (`ComponentData` is plumbing). Items/inventories: `itemization.md`.

- **A template ability can't be added from Verse.** `AddItemAbility`/`AddItemEquippedAbility` take exactly `ability(ability_context, ability_effect)`, and `ability` is **invariant** in its effect type (the digest's variance markers use it in both directions) — a `fort_template_ability` (effect type `fort_template_ability_effect`) is 3509. Assign template abilities in the prefab editor instead. A generic `ability(ability_context, ability_effect)` subclass is accepted.
