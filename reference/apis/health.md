# Health pipeline (`/UnrealEngine.com/HealthPipeline`, `/Fortnite.com/FortHealthPipeline`)

Entity-level health for Scene Graph: a `health_component` holding ordered health pools, driven by damage/healing **scene events** and multiplicative modifier stacks. Nothing here is `@experimental`. Imports: `using { /UnrealEngine.com/HealthPipeline }` (+ `/Fortnite.com/FortHealthPipeline` for the stock pools, `/Verse.org/Simulation/Tags` for `tag`).

## Relation to `fort_character` health (`/Fortnite.com/Game`)

- **Coexists; it doesn't replace or wrap the old API.** `fort_character` still implements `healthful`/`shieldable`/`damageable`/`healable`, and `fort_vehicle` implements `healthful`/`damageable` only (`characters-combat.md`). The digest has no link between the two systems: `fort_character.Damage()` isn't said to route through a `health_component`, `fort_player_character` has no health component field, and nothing converts `damage_result` to or from `health_adjustment_result`. Keep players on `Damage`/`SetHealth`.
- Use the pipeline for **your own entities** (destructibles, bosses, custom NPC health, hit zones) and for damage math you want to own.
- `fort_health`/`fort_shield`/`fort_overshield` are named after Fortnite's character health, shield and overshield, but nothing attaches them to characters. Don't assume `Char.GetEntity[].GetComponent[health_component]` succeeds; check the result.

## Types

Signature summary. The complete example below shows how to call these members.

```verse
health_component        # class<final_super>(component); put it on the entity
  GetHealthPools()<reads>:[]health_pool_entry            # in application order
  GetHealthPool[PoolTag:castable_subtype(health_pool_tag)]<decides><reads>:health_pool_entry   # first pool whose Tag is that type
  AddHealthPool(Pool)<transacts> / RemoveHealthPool(Pool)<transacts>   # append (applied AFTER existing pools) / remove that instance
  var DamageModifiers, HealingModifiers:health_adjustment_modifier_stack   # component layer
  OnDamaged, OnHealed:listenable(health_adjustment_result)   # FIELDS: HC.OnDamaged.Subscribe(F)
  OnDied:listenable(tuple())             # an adjustment took IsAlive from succeeding to failing
  IsAlive()<decides><reads>              # "override to change the gate"; default rule undocumented
health_pool_entry       # class<concrete><unique>, not final
  var CurrentValue, var MaxValue:float   # @editable; public vars
  Tag:health_pool_tag                    # identity, non-var (fixed at setup)
  var DamageModifiers, HealingModifiers  # pool layer
  CanProcessAdjustment(Adjustment:health_adjustment_entry)<decides><reads>   # default: accepts everything
health_pool_tag         # class(tag): define one subclass per pool type
fort_health / fort_shield / fort_overshield   # class<concrete><final>(health_pool_entry); Tag fixed to fort_health_tag / fort_shield_tag / fort_overshield_tag
health_adjustment_entry # class<final><concrete><reads>: HealthDelta:float, Categories:[]tag (your own tag subclasses)
health_adjustment_context   # class<concrete>: var Instigator:?entity (an agent is an entity), var Participants:[]entity
damage_event / healing_event  # class(health_adjustment_event), which is a scene_event:
  Context:health_adjustment_context, Entries:[]health_adjustment_entry,
  var Modifiers:health_adjustment_modifier_stack     # event layer, filled by the SENDER before sending
  var Result:?health_adjustment_result               # set when a health_component processes the event
health_adjustment_result    # Results:[]health_adjustment_result_entry, Excess:[]health_adjustment_entry
health_adjustment_result_entry  # HealthDelta:float, PoolTag:?health_pool_tag, Categories (entry tags + damage_tag/healing_tag = direction actually applied)
```

- **Delivery:** build the event, then `Target.SendUp(Event)`. The first `health_component` on `Target` or an ancestor consumes it (adjusts pools, sets `Event.Result`, signals `OnDamaged`/`OnHealed`, then `OnDied` if `IsAlive` went from succeeding to failing). Sending to a child hit-zone entity therefore reaches the owner's health. Unhandled events keep climbing. `SendUp` returns `logic` (true = consumed) and is unannotated (no_rollback), so keep it out of `if` conditions.
- `CurrentValue`/`MaxValue` are public `var`s, but writing them directly bypasses the pipeline: no modifiers run, and the docs only signal `OnDamaged`/`OnHealed`/`OnDied` for processed events.
- **Custom pool rules:** subclass `health_pool_entry` and override `CanProcessAdjustment` (the digest's example: shields refusing "Penetrating" entries). A refused entry skips that pool. The `fort_*` pools are `<final>`, so you can't change their rules.

## The math (from the `health_component` doc comment)

- Pools are processed in order; within each pool, entries in order. For each (pool, entry), three layers each evaluate the **real** entry and fold to one factor `F = Stack.Evaluate(Entry).HealthDelta / Entry.HealthDelta`: **event** (`Event.Modifiers`), **pool** (`Pool.DamageModifiers`/`HealingModifiers`), **component** (`DamageModifiers`/`HealingModifiers`).
- `Multiplier = FEvent * FPool * FComponent`. A factor of 1.0 is inert; **0 from any layer nullifies the entry** (it records a 0-delta result and nothing continues); a negative factor flips the direction. Factors are ratios, so a modifier that subtracts a flat 10 acts as `(D-10)/D` on that entry.
- `Scaled = Remaining * Multiplier`. The pool's `CanProcessAdjustment` gates first. Then the **sign** picks the direction: in a `damage_event`, positive damages toward 0 and negative heals toward `MaxValue`; `healing_event` mirrors this. A negative `HealthDelta` is valid input. A pool with no room in that direction is skipped and the entry continues unchanged.
- The pool absorbs what fits; that becomes a result entry. Overflow **unwinds** (`Remaining = (Scaled - Absorbed) / Multiplier`) and moves on to the next pool at *that* pool's factors. Whatever survives every pool lands in `Result.Excess`, unwound.
- A zero-delta entry adjusts nothing but records one 0.0 result on the pool it would land on, with no Excess.
- Digest example: 70 damage against shields at 50, with a 2x pool factor and a 3x event factor, gives 420. Shields absorb 50, and the remaining 370 unwinds to about 61.7 for the next pool.
- **Pool order = `AddHealthPool` order:** add the shield before health so it absorbs first.

## Modifiers

- **`health_adjustment_modifier`** (`class(modifier(health_adjustment_entry))`, subclassable): override `Evaluate(InValue:health_adjustment_entry)<reads>:health_adjustment_entry`. You can build the output with `health_adjustment_entry{...}` because it's `<reads>`-constructible. Protected `Context`/`Target`/`Pool` (all `?`) are filled by `PreEvaluate(InContext, InTarget, InPool)<transacts>` before evaluation, with `PostEvaluate()` after. Read them for target- or pool-specific rules.
- **`health_adjustment_modifier_stack`** (`class(modifier_stack(...))`): `AddModifier(M)<transacts>:cancelable` appends (evaluated after existing modifiers; `Cancel()` removes it). Stacks are modifiers themselves, so they nest; Pre/PostEvaluate forward down the chain.

```verse
using { /Fortnite.com/FortHealthPipeline }
using { /UnrealEngine.com/HealthPipeline }
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation }
using { /Verse.org/Simulation/Tags }

piercing_tag<public> := class(tag) {}       # your own entry category

# Halves damage unless the entry carries piercing_tag.
armor_modifier<public> := class(health_adjustment_modifier):
    Factor:float = 0.5
    Evaluate<override>(InValue:health_adjustment_entry)<reads>:health_adjustment_entry =
        Piercing := for (C : InValue.Categories, piercing_tag[C]) { C }
        if (Piercing.Length > 0):
            InValue
        else:
            health_adjustment_entry{HealthDelta := InValue.HealthDelta * Factor, Categories := InValue.Categories}

# Sits next to a health_component on the boss entity.
boss_health<public> := class<final_super>(component):
    var<private> Subs:[]cancelable = array{}

    OnBeginSimulation<override>():void =
        (super:)OnBeginSimulation()
        if (Health := Entity.GetComponent[health_component]):
            Health.AddHealthPool(fort_shield{MaxValue := 200.0, CurrentValue := 200.0})    # absorbs first
            Health.AddHealthPool(fort_health{MaxValue := 1000.0, CurrentValue := 1000.0})
            set Subs += array{Health.DamageModifiers.AddModifier(armor_modifier{})}
            set Subs += array{Health.OnDamaged.Subscribe(HandleDamaged), Health.OnDied.Subscribe(HandleDied)}

    HandleDamaged<private>(Result:health_adjustment_result):void =
        for (Entry : Result.Results, Tag := Entry.PoolTag?, fort_shield_tag[Tag]):
            Print("shield took {Entry.HealthDelta}")

    HandleDied<private>(Payload:tuple()):void = Print("boss down")

    OnEndSimulation<override>():void =
        for (Sub : Subs) { Sub.Cancel() }
        set Subs = array{}
        (super:)OnEndSimulation()

# Sender: any code holding the hit entity.
DealDamage<public>(Target:entity, Instigator:?entity, Amount:float, Categories:[]tag):?health_adjustment_result =
    Event := damage_event:
        Context := health_adjustment_context{Instigator := Instigator}
        Entries := array{health_adjustment_entry{HealthDelta := Amount, Categories := Categories}}
    Target.SendUp(Event)     # no_rollback; true if a health_component consumed it
    Event.Result             # false when nothing handled it
```
