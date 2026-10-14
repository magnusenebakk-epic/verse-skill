# Abilities (`/UnrealEngine.com/Abilities` + `/Fortnite.com/Abilities`)

Data-driven gameplay abilities: a scene-graph `ability` description (cooldowns/targeting/CanUse) that, on `Use`, spawns an `ability_effect` prefab entity whose `ability_effect_component` runs the lifecycle. The Fortnite layer adds a template ability driven by an input action, a target query, and a **timeline** of effect elements (damage, heal, animation, particles, sound, status effects, projectiles).

> **Digest = source of truth.** Exact signatures live in your build's generated digests; `grep` them. See `../uefn/toolchain.md`.

⚠️ **The ability layers are `@experimental` on 42.x** (warning 2304 blocks publishing) and version-gated: the UE layer is `[4130+]`, `/Fortnite.com/Abilities` and `/Verse.org/Timeline` are `[4200+]`; `/Verse.org/Timeline` itself carries no `@experimental` on 42.30. Expect churn; regenerate digests before relying on a signature.

## Core layer — `/UnrealEngine.com/Abilities` `[4130+ experimental]`

- **`ability_context`** (`class<concrete>`) — data passed on activation: `var Instigator:?agent`, `var Participants:[]entity`, `var Targets:[]entity`. Subclass to carry custom context for your effects.
- **`ability(context_type:subtype(ability_context), ability_effect_type:subtype(ability_effect))`** (`class<abstract>(has_icon)`) — the high-level description (can it run, cooldowns, distance/targeting). Members:
  - `Use<final>(AbilityEffectParent:entity, AbilityContext:context_type):?ability_effect_type` — **returns an option** (empty = didn't fire), not `<decides>`. No effect specifiers, so default effects: call it outside `<transacts>` code and failure contexts.
  - `CanUse(AbilityEffectParent:entity, AbilityContext:context_type)<decides><reads>:void` — the failable pre-check.
  - `BeginUseEvent`/`EndUseEvent : listenable(entity)`.
  - `MakeContext()<transacts>:context_type`, `MakeAbility()<transacts>:ability_effect_type` — factory hooks with **no default body** (a non-`<abstract>` subclass must implement them); `ActiveEffects` has no default value either. `fort_template_ability` supplies all three.
  - `var ActiveEffects:[]ability_effect_type` (read-only from outside), `var Icon:texture` (from `has_icon`).
  - It's a **parametric class** — the usual parametric-type toolchain hazards apply (`../gotchas.md`).
- **`ability_effect`** (`class<concrete>(entity)`) — the prefab spawned per use; carries `AbilityComponent:ability_effect_component`.
- **`ability_effect_component`** (`class<final_super>(component)`) — guaranteed on every effect prefab; owns the lifecycle:
  - protected overridables: `OnBeginUse()<transacts>`, `OnEndUse(Reason:?cancel_reason)<transacts>`, `CanCancel(Reason:cancel_reason)<transacts><decides>`.
  - `OnBeginUse` runs after the effect entity has been added to the scene (`AddEntities`), so sibling components on the effect entity already exist (`GetComponent[]` finds them) — but they may not have begun simulating yet.
  - `EndUse<final>(Reason:?cancel_reason)<transacts>` (protected), `Cancel<final>(Reason:cancel_reason)<transacts><decides>` (public; `CanCancel` is its veto hook).
  - `var Context:?ability_context`, `var Ability:?ability(ability_context, ability_effect)` (protected-write).
- **`MakeAbilityEffectComponent(component_type:castable_subtype(ability_effect_component))<converges>:component_type`** — factory for effect-component subclasses.
- **`cancel_reason`** (`class<abstract><castable>`) — lightweight "why did it end" tag; base subclasses `ability_ended`, `ability_removed_from_scene`. Downcast with `[]` to inspect.

## Timeline base — `/Verse.org/Timeline` `[4200+]`

Not abilities-specific, but abilities are its main consumer today. All elements are `cancelable`.

- **`timeline_element`** (`class(cancelable)`) — root base.
- **`timeline_element_point`** (`class<abstract>`) — one instant: `var Time:float` (`@editable`, private-write, no default; `SetTime(NewTime)<transacts>`). May be ±`Inf`; **`NaN` is never updated or queried**.
- **`timeline_element_span`** (`class<abstract>`) — a range: `var BeginTime` (default `0.0`) / `var EndTime` (default `Inf`), both `@editable`, private-write; `SetRange(NewBeginTime, NewEndTime)<transacts>`. Must keep `BeginTime <= EndTime` and non-NaN or the element is ignored.
- **Custom elements never run.** Your own `timeline_element_point`/`_span` subclasses compile, but the executor only runs the native elements (the Fortnite catalog below); overriding their execution hooks is 3593, and there's no Verse event when an element triggers. Build timelines from the catalog elements.

## Template abilities — `/Fortnite.com/Abilities` `[4200+ experimental]`

- **`fort_template_ability`** (`class(ability(ability_context, fort_template_ability_effect))`) — the data-driven shape. **Not parametric and not `<abstract>`:** the context is fixed to `ability_context` and the effect to `fort_template_ability_effect`. It supplies `var ActiveEffects:[]fort_template_ability_effect`, `MakeContext()<transacts>:ability_context` and `MakeAbility()<transacts>:fort_template_ability_effect`. `@editable` fields:
  - `var InputTrigger:?input_action(logic)` — activation binding (input actions: `../language/verse-org.md`). Only Boolean "pressed" triggers count (value above 0.5). **`CanUse` polling:** for template abilities with an `InputTrigger` (item-equipped abilities only while equipped), the server re-evaluates `CanUse` every 0.15 s + a random 0–0.1 s (server-tunable) and caches the result in a replicated value; `Use` also re-checks `CanUse` live. Keep `CanUse` cheap.
  - `var TargetQuery:?ability_target_query` — who it can hit (below).
  - `var AbilityElements:[]timeline_element` — the effect timeline (elements below).
  - Also public but not `@editable`: `var SpecHandle:fort_ability_spec_handle` (empty struct) and `OnRep_SpecHandle()` — native plumbing; leave them alone.
- **`fort_template_ability_effect`** (`class<concrete>(ability_effect)`) / **`fort_template_ability_effect_component`** (`class(ability_effect_component)`) — the matching prefab pair. Note `OnBeginUse`/`OnEndUse` here are **`<override><final>`** — you cannot override them further; customize behavior via the built-in timeline elements and `CanCancel` (still overridable). The final `OnBeginUse` validates `Context` and `Ability` and, if either is missing, ends the use with `fort_cancel_reason_invalid`.
- Cancel reasons: `fort_cancel_reason_ended` / `_canceled` / `_invalid` (all `class<final><castable>`).

### Timeline element catalog (add to `AbilityElements`)

Points (base `fort_ability_timeline_element_point`, `class<concrete>`; set `Time`):

- **`fort_ability_damage_point`** — `Amount:float`, `Behavior:fort_damage_behavior` (`enum<open>`: `EffectiveDamage`/`Health`/`Shield` — open, so `case` needs `_`). Damage semantics: `characters-combat.md`.
- **`fort_ability_heal_point`** — `Amount`, `Behavior:fort_heal_behavior` (`enum<open>`: `EffectiveHealth`/`Health`/`Shield`).
- **`fort_ability_projectile_point`** — `Projectile:concrete_subtype(projectile_template)` (class handle, not an instance; defaults to the base template), `SpawnOffset:transform` (Verse.org SpatialMath; local offset from the spawn socket — muzzle nudge).
- **`fort_ability_particle_system_element_point`** — `ParticleSystem:particle_system`, `var ParticleAttachment:fort_ability_attach_socket`.
- **`fort_ability_sound_element_point`** — `Sound:sound_wave`.
- **`fort_ability_status_effect_point`** — `var StatusEffectDuration:float`; `<final>` subclasses `fort_ability_status_effect_icy_feet_point`/`_slap_point`/`_pepper_point`/`_burn_point`; the burn point adds `var DamagePerSecond:float`.
- **`fort_ability_status_effect_removal_point`** (`class<final>`) — `StatusEffects:[]concrete_subtype(fort_ability_status_effect_point)` (class handles of the status effects to remove).
- **`fort_ability_remove_item_participant_point`** — no fields; by its name, removes the item from the ability's participant.

Spans (base `fort_ability_timeline_element_span`, `class<concrete>`; set `BeginTime`/`EndTime`):

- **`fort_ability_animation_element_span`** — `AnimationSequence:animation_sequence`, `AnimationLayer:play_animation_layer` (`enum<open>`: `FullBody`/`UpperBody`, from `/Fortnite.com/Animation/PlayAnimation` — the same enum as `PlayAndAwait`'s `?Layer`, `characters-combat.md`), `EaseIn`/`EaseOut:float`.
- **`fort_ability_particle_system_element_span`**, **`fort_ability_sound_element_span`** — as the point forms, but active over the span.

`fort_ability_attach_socket` (closed `enum`): `Root`/`LeftHand`/`RightHand`/`Head`/`Chest`/`LeftFoot`/`RightFoot`.

### Target queries

`ability_target_query` (base) → `self_ability_target_query` (caster only), `fort_reticle_ability_target_query{Targets:[]fort_target_query_affiliation, Range:float}` (aim-at), `fort_wedge_ability_target_query{Targets, Radius, CentralAngle}` (cone/AoE; `CentralAngle` in **degrees**, 0–360). `Targets` is an **array**. `fort_target_query_affiliation` is a closed `enum`: `Friendly`/`Neutral`/`Hostile` (no `Any`).

### Projectiles

- **`fort_projectile_component`** (`class<final_super>(component)`) — `GetInstigator()<transacts><decides>:agent`, `GetSource()<transacts><decides>:entity` (the weapon/launcher/effect), `var Speed`/`Range`/`Gravity:float` (`@editable`, private-write; **cm/s, cm travelled before it's cleared, cm/s² — 0 gravity = straight line**; runtime `SetSpeed`/`SetRange`/`SetGravity`), `HandleCollision(Result:projectile_impact_result)`, `OnImpactEvent:listenable(projectile_impact_result)`.
- **`projectile_impact_result`** (`struct<concrete>`) — world-space `Location`/`Normal` (Verse.org `vector3`), `HitEntity:?entity` (**empty for world geometry**).
- **`projectile_template`** (`class<concrete><internal>(entity)`) — **internal constructor**: you don't instantiate it in code; derive prefabs and reference them via `concrete_subtype(projectile_template)` handles (as in `fort_ability_projectile_point.Projectile`). Carries `ProjectileComponent:?fort_projectile_component` (derived entities can change it).

### Item integration

**`fort_item_ability_component`** (`class<final_super><final>(component)`) — put on an item entity to grant abilities: `var ItemAbilities` vs `var ItemEquippedAbilities` (only while the item is equipped) — both `@editable`, private-write `[]?ability(ability_context, ability_effect)`, with runtime `AddItemAbility(InAbility)<transacts>`/`AddItemEquippedAbility(InAbility)<transacts>`; `var Equipped:logic` reflects state (`ComponentData` is plumbing). Items/inventories: `itemization.md`.

- **A template ability can't be added from Verse.** `AddItemAbility`/`AddItemEquippedAbility` take exactly `ability(ability_context, ability_effect)`, and `ability` is **invariant** in its effect type — a `fort_template_ability` (effect type `fort_template_ability_effect`) is 3509 (`[42.30]` plus warning 2304 for the `@experimental` types). A generic `ability(ability_context, ability_effect)` subclass is accepted.
