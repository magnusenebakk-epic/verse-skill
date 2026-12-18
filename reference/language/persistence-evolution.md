# Persistence and evolution

Per-player saved data through module-scope `weak_map`s, and what may change in saved-data schemas and public definitions once a version is published. `weak_map` as a container: `containers.md`. Defining classes, structs and enums: `classes.md`. Write costs, UEFN-side limits and testing saves: `../uefn/toolchain.md`, `../uefn/island-and-publishing.md`.

## Mental model

Verse has no ordinary global variables. The only mutable state at module scope is a `var` `weak_map` keyed by `player` or `session`, and the key type picks the lifetime. A `session` key holds state for the current round and takes any value type. A `player` key makes the map **persistent**: a player's entry is loaded when they join, committed changes to it are saved automatically, and the key stops being usable when they leave. There is no save call, no load call and no serialization step; persisting is assigning into the map.

The restrictions follow from that:

- The value must be **persistable**: plain data that can be written out and rebuilt later — numbers, text, containers, and classes, structs and enums marked `<persistable>`. Identity (`<unique>`), inheritance, mutable fields, functions and interfaces can't be rebuilt from saved data, so they are excluded.
- You address **one key's entry** at a time (`Saves[P]`, `set Saves[P] = …`). The map stands for every player's data, but only the entries of players in the game exist on the server, so it can't be read whole, replaced, counted or iterated.
- Reads and writes are ordinary transactional operations: a lookup fails when there is no entry, a write in a failure context that then fails is rolled back, and only committed values are saved.

Saved data outlives the code that wrote it: every later version of the island must load what every earlier public version saved. So once a version is public the compiler compares your project with it and rejects changes that could orphan data. A saved schema can only **grow**: new class fields with defaults, new values in `<open>` enums, new types, new maps. A class is the only record type whose schema can grow, which is why the limits below push you towards a few class-valued maps, one per concern.

The same idea governs published public definitions in general: a new version must keep every existing use valid, so a definition may accept more and promise more, never less. That is why some specifiers can only be added and others only removed. For an island on 44.10 the check that runs against your published version covers saved data only; the wider rules describe how any published Verse API may change.

## Core forms

Examples assume `using { /Verse.org/Simulation }` (`player`, `session`, `GetSession`, `Sleep`).

Persistable types: an enum that can gain values, a fixed-shape struct, a class that can gain fields.

```verse
player_rank := enum<open><persistable>:
    Bronze
    Silver

map_position := struct<computes><persistable>:
    X:float = 0.0
    Y:float = 0.0

player_save := class<final><persistable>:
    Version:int = 1
    Coins:int = 0
    Rank:player_rank = player_rank.Bronze
    LastPosition:map_position = map_position{}
    Unlocks:[string]logic = map{}
```

Module-scope state: the key type selects the lifetime.

```verse
var Saves:weak_map(player, player_save) = map{}          # persistent: saved per player
var RoundKills:weak_map(session, [player]int) = map{}    # this round only; any value type
```

Reading with a fallback, and creating the entry on first use (a lookup fails until the player has one).

```verse
GetCoins(P:player)<reads>:int =
    if (Save := Saves[P]) then Save.Coins else 0

EnsureSave(P:player)<transacts>:player_save =
    if (Existing := Saves[P]):
        Existing
    else:
        Fresh := player_save{}
        if (set Saves[P] = Fresh) {}
        Fresh
```

Updating a class-valued entry: the instance is immutable, so store a replacement. A copy constructor keeps the field list in one place; an explicit field initializer wins over the constructor's value and must come before the constructor call.

```verse
CopySave<constructor>(Old:player_save)<transacts> := player_save:
    Version := Old.Version
    Coins := Old.Coins
    Rank := Old.Rank
    LastPosition := Old.LastPosition
    Unlocks := Old.Unlocks

AddCoins(P:player, Amount:int)<decides><transacts>:void =
    Old := Saves[P]
    set Saves[P] = player_save:
        Coins := Old.Coins + Amount
        CopySave<constructor>(Old)
```

Partial updates: when the entry is a `<computes>` struct or a container, one field or element can be assigned through the map.

```verse
var Positions:weak_map(player, map_position) = map{}
var Inventory:weak_map(player, [string]int) = map{}

MoveTo(P:player, NewX:float)<decides><transacts>:void =
    set Positions[P].X = NewX

GiveItem(P:player, Item:string)<decides><transacts>:void =
    Count := Inventory[P][Item] or 0
    set Inventory[P][Item] = Count + 1
```

Session-keyed state, and guarding a player key after a suspension (the player may have left).

```verse
AddKill(P:player)<transacts>:void =
    S := GetSession()
    if (not RoundKills[S]):
        if (set RoundKills[S] = map{}) {}
    Kills := RoundKills[S][P] or 0
    if (set RoundKills[S][P] = Kills + 1) {}

PayOutLater(P:player, Amount:int)<suspends>:void =
    Sleep(30.0)
    if (P.IsActive[], AddCoins[P, Amount]) {}
```

Guarding a write that makes the entry bigger: `FitsInPlayerMap` fails when the value is too large to save.

```verse
Unlock(P:player, Name:string)<decides><transacts>:void =
    Old := Saves[P]
    var NewUnlocks:[string]logic = Old.Unlocks
    set NewUnlocks[Name] = true
    Grown := FitsInPlayerMap[player_save{Unlocks := NewUnlocks, CopySave<constructor>(Old)}]
    set Saves[P] = Grown
```

Worked example — the next version of the island grows the published schema above (changed and new definitions only; `map_position` and the other maps stay as they were). All of it passes the compatibility check, and a returning player's old save loads with `Gems = 0` and `Loadout = loadout{}`.

```verse
player_rank := enum<open><persistable>:
    Bronze
    Silver
    Gold                                    # new value: allowed because the enum is <open>

loadout := class<final><persistable>:       # new persistable type
    Skin:string = "default"

player_save := class<final><persistable>:
    Version:int = 1
    Coins:int = 0
    Rank:player_rank = player_rank.Bronze
    LastPosition:map_position = map_position{}
    Unlocks:[string]logic = map{}
    Gems:int = 0                            # new fields: each has a default
    Loadout:loadout = loadout{}

CopySave<constructor>(Old:player_save)<transacts> := player_save:
    Version := Old.Version
    Coins := Old.Coins
    Rank := Old.Rank
    LastPosition := Old.LastPosition
    Unlocks := Old.Unlocks
    Gems := Old.Gems                        # copy the new fields too, or every update resets them
    Loadout := Old.Loadout

player_settings := class<final><persistable>:
    MusicVolume:float = 1.0

var Saves:weak_map(player, player_save) = map{}
var Settings:weak_map(player, player_settings) = map{}    # new map, class-valued so it can grow too

UpgradeSave(P:player)<decides><transacts>:void =
    Old := Saves[P]
    Old.Version < 2
    set Saves[P] = player_save:
        Version := 2
        Gems := 50                          # one-time gift for players saved by version 1
        CopySave<constructor>(Old)
```

## Rules and edge cases

### Module-scope variables

- A module-scope `var` must be a `weak_map` (3502 "Module-scoped `var` must have `weak_map` type") keyed by `player` or `session` (3502 "…must have `session` or `player` key type"), initialized with `map{}`.
- `weak_map(player, t)` is persistent and `t` must be persistable (3502 "Persistent `var` `weak_map` type must have `persistable` value type"). `weak_map(session, t)` takes any `t`. `weak_map` fields and locals have neither restriction.
- Only per-key access compiles. Reading the whole map (`X := Saves`, passing `Saves` as an argument) or replacing it (`set Saves = map{}`) is 3502 "Module-scoped `var` may only be partially read or written"; `.Length` and `for` over it report the same 3502 (together with 3506 and 3524). To visit every player, iterate the players and look each one up.
- Without `var` the declaration compiles but nothing can be stored: `set Saves[P] = …` is 3509.
- `session` has one instance per round today (`GetSession()`, `<reads>`), so session-keyed state resets between rounds; the API notes it may become one per game.

### Persistable types

- Built in: `logic`, `int`, `float`, `char`, `char32`, `string`, and `[]t`, `[k]v`, `?t`, `tuple(…)` of persistable types. Library structs marked `<persistable>` in the digests: `color`, `color_alpha`, `vector2`, `vector2i`, both `vector3` types.
- Not persistable (3662 as a field, 3502 as a map value): `any`, `comparable`, `rational`, `type`, function types, `weak_map`, interfaces, and every class, struct or enum without `<persistable>` — including `rotation` and `transform`.
- `class<final><persistable>` must be `<final>` (3663), must not be `<unique>` (3664), has no superclass and implements no interface (3665), is not parametric (3502), and has only persistable, non-`var` fields (3662). Methods, a `block`, field access specifiers, `<computes>`, `<concrete>` and self-reference (`Next:?list_node = false`) are fine.
- `struct<persistable>`: persistable fields only (3662), not parametric (3502). Add `<computes>` to allow `set Map[P].Field = …`.
- `enum<persistable>` is closed by default; write `enum<open><persistable>` if it may ever gain values.
- `<persistable>` goes on the `class`/`struct`/`enum` macro; on the name it is 3596. Interfaces can't be persistable (3596).
- Field defaults follow the general rule for fields: literals, operators, container literals and constructors of persistable types; calling your own function is 3582. A default is also what a saved record that lacks the field receives, so it must not depend on effects.
- A persistable class instance is not comparable (`A = B` is 3509) and can't be a map key; persistable structs and enums can.
- `persistable` is not usable as a type in your own code: `F(X:persistable)` declares, but every call is 3509, and a field of that type is 3552. Only built-ins such as `FitsInPlayerMap` accept "any persistable value".

### Limits

- A project may declare at most **6** player-keyed `weak_map`s, counted across all its modules: 3502 "Only 6 persistent `var`s allowed (used 7).", reported on every one of them. Session-keyed maps don't count.
- At most **3** of them may have a value type that is not a class: 3502 "At most 3 persistent `weak_map`s may have a value type that is not a `class`…". Structs, primitives and containers count as non-class, even `[]my_class` and `?my_class`.
- The count is a server-side setting, not a language constant, and has been raised before; trust the number in the error. UEFN records the value it enforces as `maxNumPersistentVars` in the project's generated `.vproject` file.
- Design within the limits: one persistable class per concern (progress, settings, inventory), with containers and structs as its fields. A class can gain fields later; a `weak_map(player, int)` can only ever hold one `int`.
- Each map has its own per-player size budget and is saved as a whole, so keep often-written data in a small class of its own (`../uefn/toolchain.md`).

### Reading and writing

- `Map[P]` is failable and has the `<reads>` effect; it fails when that player has no entry. `set Map[P] = V` is failable (it needs a failure context) and has the `<transacts>` effect; it creates or replaces the entry.
- Compound and partial writes need an existing entry: `set Map[P] += 1`, `set Map[P].Field = V` and `set Map[P][Key] = V` fail when `Map[P]` has none. Create the entry first, or read with `Map[P] or Default`.
- A class-valued entry is replaced whole. `set Saves[P].Coins = 5` is 3509, because persistable class fields can't be `var`; the same holds for a struct stored in a class field (`set Saves[P].Stats.Xp = 5`).
- A struct-valued entry accepts `set Map[P].Field = V` only if the struct is `<computes>` (3509 otherwise; `mutability.md`). Map- and array-valued entries accept `set Map[P][Key] = V`, also through nested containers and `<computes>` structs.
- Writes belong to the enclosing transaction. If the failure context fails after `set Map[P] = …`, the write is rolled back and nothing is saved. When the transaction commits, the entry's final value is what gets saved, however many times it was written (`failure.md`).
- Using a `player` who is not in the game as a key is a **runtime error**, not a failure, for reads and writes alike. `P.IsActive[]` succeeds exactly while the key is usable: check it after any suspension before touching `Map[P]`.
- `FitsInPlayerMap[Value]` (`<decides><reads>`, no import needed, returns `Value`) fails when the value is too large to store as one player's entry. An oversized record is a runtime error when it is saved, so guard writes that grow an array, map or string.

### Loading

- On join, each persistent map receives the player's saved entry, if there is one. A player without saved data has no entry: `Map[P]` fails until you set it.
- A class field missing from the saved record takes its default. Fields are matched by name, so their order is free.
- A persistable class's `block` does not run for loaded data; don't rely on it to validate or repair a save.
- A player whose saved data fails to load can't join the island, and Launch Sessions start players as new users (`../uefn/island-and-publishing.md`).

### Changing saved data after publishing

Once a version of the island is public, every persistable type and every persistent map is checked against it, whatever its access level.

- **Allowed:** a new class field with a default; a new value in an `<open>` enum, or reordering its values; new persistable types and new persistent maps (within the limits); adding `<persistable>` to an existing class; changing field defaults, field order, field access, methods; adding `<computes>` or `<concrete>`; giving a field a default.
- **New class field without a default:** 3648 "…is a new field in a previously published type, but doesn't have a default value."
- **Removing or renaming** a field, a persistable type (even an unused one), a persistent map or an enumerator, or moving one to another module or renaming its module: 3643 "Missing definition in source package that corresponds to published definition …".
- **Retyping** a field or a map's value in any way — `int` to `float`, `int` to `?int`, `[]int` to `[]float`, tuple to array, a different class, `player` key to `session`: 3645 "The type of this definition (…) is not compatible with the type of the published definition (…)."
- **Structs are frozen:** any new field, with or without a default, is 3647 "Fields may not be added to previously published structs", including a struct nested in a saved class. Use a struct only for a shape that is final, such as a coordinate.
- **Closed enums are frozen:** adding a value is 3645, removing one 3643, reordering 3648, making it `<open>` 3645 ("…was already published as a <closed> enumeration"). An open enum can be closed, which freezes it.
- **Also rejected:** removing a field's default (3648); turning a struct into a class (3648).
- There is no in-place migration. To change what a field means, add a new field and keep the old one; to restructure, add a new optional field per schema version (`V2:?save_v2 = false`). Upgrade code is an ordinary transaction that reads the old shape and writes the new one when the player joins, as `UpgradeSave` does.

### Published public definitions

These are the language's rules for a published public API (the Verse book lists them; the compiler implements them with the codes shown). They are not applied to an island's own non-persistable code on 44.10 — between island versions you can still change or remove it — but they are how stable Verse APIs evolve.

| Aspect | May change | Rejected |
|---|---|---|
| Existence | add definitions | remove or rename (3643); change kind, e.g. value to function, class to interface (3645) |
| Access | widen, including constructor access | narrow (3646) |
| `<final>` on a class | remove | add (3648) |
| `<final>` on a field or method | remove | add (3649) |
| `<unique>` | add | remove (3648) |
| `<abstract>` | remove | add (3648) |
| `<final_super>` | add | remove, or change the direct parent (3648) |
| `<castable>` | add to a class that was published `<final>` | remove; add to a non-final class |
| `<concrete>` | add to a `<final>` class | remove; add to a non-final class |
| Superclass, interfaces | add to a non-abstract class | remove or replace (3645) |
| Class fields | add with a default; give a default | add without a default, remove a default (3648); retype, or switch `var` on or off (3645) |
| Struct fields | — | add any field (3647) |
| Class and struct | final class without superclass to struct | struct to class (3648) |
| Methods | add with an implementation | add an abstract one (3648) |
| Module functions, `<final>` methods | drop effects; narrow the return type; widen a parameter type; add a `?Named` parameter with a default; relax a `where` constraint | add effects, including `<decides>` or `<suspends>`; widen the return; narrow a parameter; add a required parameter (3645) |
| Overridable methods (not `<final>`, even in a `<final>` class) | — | any change to effects, parameter or return types (3645) |
| Module-level constants | new value; narrower type | wider type (3645) |
| Closed enum | — | add (3645), remove (3643), reorder (3648), make `<open>` (3645) |
| Open enum | add, reorder, close | remove (3643) |
| Type alias | — | point it at another type (3648) |

- Effects can only be removed later, so declare the widest effect a public function may ever need; types can only narrow on the way out and widen on the way in.
- A public function without `<reads>` promises the same result for the same arguments in every version. The compiler does not check the body; use `<reads>` if results may change.

### How compatibility is enforced

- The check is part of compilation: once the island has a public version, UEFN builds your project against it and reports mismatches as ordinary compile errors. Public docs list Launch Session, Push Changes, Push Verse Changes, publishing and activating a version.
- The codes: 3643 a published definition is missing; 3645 a type changed; 3646 access narrowed; 3647 field added to a struct; 3648 other incompatible change (missing default, specifier, enum order); 3649 a member became `<final>`.
- Nothing is compared before the first public version, so settle open versus closed enums, struct versus class and map layout before publishing.

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `var Score:int = 0` at module scope | 3502 "Module-scoped `var` must have `weak_map` type" | `var Score:weak_map(session, int) = map{}`, or a field of a device or component |
| `Saves:weak_map(player, int) = map{}` then `set Saves[P] = 0` | 3509: without `var` it can't be assigned | `var Saves:weak_map(player, int) = map{}` |
| `weak_map(player, my_class)` with an ordinary class | 3502 "…must have `persistable` value type" | `my_class := class<final><persistable>` |
| `var Coins:int = 0` in a persistable class | 3662 | `Coins:int = 0`, and replace the entry to change it |
| `set Saves[P].Coins = 5` (class-valued entry) | 3509 "…is not declared with `var`" | `if (set Saves[P] = player_save{Coins := 5, CopySave<constructor>(Old)}) {}` |
| `set Stats[P].Xp = 5` with `stats := struct<persistable>` | 3509 | `stats := struct<computes><persistable>` |
| `for (P->S : Saves)`, `Saves.Length`, `set Saves = map{}` | 3502 "…may only be partially read or written" | loop over the players and use `Saves[P]` |
| `set Scores[P] += 1` for a player with no entry | Compiles; the expression fails, so nothing is stored | `Old := Scores[P] or 0`, then `if (set Scores[P] = Old + 1) {}` |
| `Saves[P]` after `Sleep` when the player has left | Runtime error | `if (P.IsActive[], Save := Saves[P])` |
| A seventh player-keyed map | 3502 "Only 6 persistent `var`s allowed (used 7)." | Add a field to an existing persistable class |
| A fourth map valued `int`, `[]t`, `[k]v` or a struct | 3502 "At most 3 persistent `weak_map`s may have a value type that is not a `class`…" | Wrap the value in a persistable class |
| `Gems:int` added to a published class | 3648 | `Gems:int = 0` |
| Renaming, deleting or retyping a saved field, type or map | 3643 (missing) or 3645 (type) | Keep it; add a new field beside it |
| A field added to a published `struct<persistable>` | 3647 | Add the field to the class that holds the struct |
| A value added to a published `enum<persistable>` | 3645 | Declare `enum<open><persistable>` before first publish |
| A new field left out of the copy constructor | No error; the field resets to its default on every update | List every field in the copy constructor |
| `player_save{CopySave<constructor>(Old), Coins := 5}` | 3690: initializers must come before the constructor call | `player_save{Coins := 5, CopySave<constructor>(Old)}` |

## Not available to creators

- Converting persistable values to or from JSON (`ToJson`/`FromJson`): marked unreleased in the Verse book. `/UnrealEngine.com/JSON` only parses JSON text into a generic `value`.
