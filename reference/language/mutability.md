# Mutability

Bindings, `var`/`set`, value versus reference semantics, nested assignment paths, module-scope state and the no-shadowing rule. Rollback of `set` on failure is in `failure.md`; the effects behind `var`/`set` in `effects.md`; `var` fields, construction and struct declarations in `classes.md`; container operations in `containers.md`; qualifier syntax in `modules-access.md`.

## Mental model

A definition names a value; it is not a storage slot. `X := E` and `X:t = E` bind once, and the name means that value in its scope and in every scope nested inside it. Two things follow, and both break habits from other languages:

- **No reassignment.** A plain name never gets a new value. Mutation is a separate, explicit mechanism: `var` creates a mutable cell, `set` is the only way to write one, and the effect system records it (declaring a `var` is `allocates`, reading one is `reads`, and `set` needs all of `<transacts>`). `X = 5` is a comparison, never an assignment.
- **No shadowing.** A name must mean one thing wherever it is visible, so a second definition of a visible name is an error: in a nested block, as a parameter, as a `for` variable, as a class member. Rust's `let x = x + 1`, a loop variable reusing an outer name, a parameter named after a field: all rejected. "Visible" is wide: locals and parameters, members of the enclosing class and its ancestors, everything at module scope in the enclosing modules, every public name a `using` brings in, and the built-ins.

What a variable holds is either a value or a reference:

- **Values**: numbers, `logic`, strings, arrays, maps, tuples, options, structs. Reading a `var` yields its value at that moment, an immutable snapshot; `set` stores a value. `B := A`, passing an argument, storing into a field or container and returning all behave as copies, so two variables never alias one array or struct and a function cannot change its caller's array. This is unlike Python, JS or C#.
- **References**: class instances. Every binding, field, array slot and argument that holds an instance refers to the same object, and a write to one of its `var` fields is seen through all of them. Making the variable itself `var` only allows pointing it at another object.

Mutability of a `var` is deep for values: under a `var` of array, map or struct type every element and field is assignable through a path (`set Squad[I].Pos.X = 0.0`), and the write changes only that part. A class instance on the path is a boundary: beyond it only that class's own `var` fields are assignable, whatever the variable was.

So shared mutable state is a class with `var` fields; data is a struct, array or map, changed by `set` on the `var` that owns it.

## Core forms

Immutable bindings, a `var`, and `set`:

```verse
ScoreRound(Kills:int, Assists:int)<transacts>:int =
    Base := Kills * 100          # immutable, type inferred
    Bonus:int = Assists * 25     # immutable, explicit type
    var Total:int = Base         # mutable: explicit type and initial value are required
    set Total += Bonus
    if (Total > 1000):
        set Total = 1000
    Total
```

A class instance is a shared reference; its `var` fields are assignable through any reference to it:

```verse
tower := class:
    Name:string                  # fixed at construction
    var Health:int = 100         # assignable through every reference

    Damage(Amount:int):void =
        set Health -= Amount
        if (Health < 0):
            set Health = 0

HitTwice(Target:tower):void =
    Alias := Target              # same object, not a copy
    Alias.Damage(10)
    set Target.Health -= 10      # Target is not `var`; its `var` field still is
```

Arrays and structs are values: reading gives a snapshot, and a nested path changes one part of the owning `var`:

```verse
waypoint := struct<computes>:
    X:float = 0.0
    Y:float = 0.0

Reroute()<transacts>:[]waypoint =
    var Path:[]waypoint = array{waypoint{}, waypoint{X := 5.0}}
    Before := Path                          # snapshot of the current value
    if (set Path[1].Y = 2.0) {}             # element, then field: only that part changes
    set Path += array{waypoint{X := 9.0}}   # append
    Before                                  # still 2 elements, Before[1].Y = 0.0
```

Map entries: update-or-create. A `set` on an element can fail, so it sits in a failure context:

```verse
tally := class:
    var Kills:[string]int = map{}
    var Order:[]string = array{}

    Record(Name:string):void =
        if (set Kills[Name] += 1) {}         # key exists: update in place
        else if (set Kills[Name] = 1):       # key missing: insert
            set Order += array{Name}
```

The right-hand side of `set` must succeed, so a failable read is bound first or folded into a compound assignment:

```verse
ammo_belt := class:
    var Clips:[]int = array{30, 30, 12}
    var Loaded:int = 0

    Reload()<transacts><decides>:void =
        Next := Clips[0]                     # may fail, so it is not written inside the `set`
        set Loaded = Next
        set Clips = for (I -> Clip : Clips, I > 0) { Clip }

    Spend(Slot:int, Rounds:int)<transacts><decides>:void =
        set Clips[Slot] -= Rounds            # compound form: no failable read on the right
        Clips[Slot] >= 0                     # failing here undoes the `set`
```

Module-scope mutable state is a `weak_map` keyed by `session` or `player`, read and written one entry at a time:

```verse
using { /Verse.org/Simulation }

round_stats := struct<computes>:
    Kills:int = 0
    Deaths:int = 0

var RoundStats:weak_map(session, [player]round_stats) = map{}

AddKill(Killer:player)<transacts>:void =
    Session := GetSession()
    if (not RoundStats[Session]):
        if (set RoundStats[Session] = map{}) {}
    if (not RoundStats[Session][Killer]):
        if (set RoundStats[Session][Killer] = round_stats{}) {}
    if (set RoundStats[Session][Killer].Kills += 1) {}   # one field of one entry

KillsOf(Target:player)<transacts>:int =
    RoundStats[GetSession()][Target].Kills or 0
```

Names: distinct names first, reuse only in sibling scopes, qualifiers when a colliding name is forced:

```verse
limits := module:
    Towers<public>()<computes>:int = 3

board := module:
    using { limits }

    grid := class:
        var Cells:[]int = array{}
        var (grid:)Towers:[]int = array{}          # forced name: qualify the definition...

        Fill(NewCells:[]int):void =                # not `Cells`: a parameter may not reuse a member name
            for (Cell : NewCells):
                set Cells += array{Cell}
            for (Cell : Cells, Cell < 0):          # `Cell` again: the first loop is a sibling scope
                set (grid:)Towers += array{Cell}   # ...and every use inside the class

        CanBuild()<transacts><decides>:void =
            (grid:)Towers.Length < (limits:)Towers()

        Resize((local:)Cells:[]int):void =         # last resort for a local: `(local:)` on definition and uses
            set (grid:)Cells = (local:)Cells

    Count(G:grid):int = G.Towers.Length            # access through an instance needs no qualifier
```

## Rules and edge cases

### Bindings

- `X := E` infers the type, `X:t = E` states it. Both are immutable: `set X = …` is 3509 ("…is not declared with `var`"). Parameters, `for` variables and `if (X := …)` bindings are immutable in the same way.
- A local needs a value: `X:int` alone is 3601.
- At module scope and in a class body the type is mandatory: `MaxPlayers := 16` is 3547; write `MaxPlayers:int = 16`.

### `var`

- `var X:t = E` needs both the type and the initial value. `var X := 0` is 3515 ("Missing type for `^` or `var` definition"), `var X = 0` and `var X` are 3502, a local `var X:int` is 3601.
- A local `var` allocates a mutable cell, an effect that `<computes>` and `<reads>` exclude, so a function that declares one can be neither (3512 "This mutable data definition has the 'allocates' effect"); see `effects.md`.
- A class field is `var F:t = Default`, or `var F:t` with the value given at construction. Reading it needs `<reads>`, `set` needs `<transacts>` (3512). Structs cannot have `var` fields (3607).
- Parameters cannot be `var` (`F(var X:int)` is 3502 "mutable parameters are not yet implemented"); copy into a local: `var Remaining:int = Start`.
- A `var` definition is an expression with the initial value: `X := (var Y:int = 42)` binds `X` to 42 and leaves `Y` mutable. It is not an assignable target: `set (var Z:int = 0) = 1` is 3509.

### `set`

- The target is a `var` variable, a `var` field of a class instance, or a path beneath either. Anything else is 3509.
- `set` is an expression whose value is the value stored: `Y := (set X = 7)`, `set Y = set X = 5`, and `(set X += 1)` yields the new `X`. A bare `set X` is 3682.
- **The right-hand side must succeed.** A failable expression there (`set X = Arr[0]`, `set Arr[I] = Arr[I] - 1`) is 3502 "Failure in the right operand of 'set ... = ...' is not yet implemented", even inside an `if` condition or a `<decides>` function. Bind first (`V := Arr[0]`, then `set X = V`), handle it inside (`set X = Arr[0] or 0`), or use compound assignment.
- **The target may fail.** `set Arr[I] = V` fails when `I` is out of range (it never grows the array). `set M[K] = V` inserts or updates and always succeeds, but is still typed as failable. Both need a failure context (3512 "This … can fail…"): `if (set M[K] = V) {}`.
- The target location is fixed first, then the right-hand side runs, then the write happens: a `set` inside the right-hand side that changes an index variable does not redirect the write.
- A right-hand side that grows the array holding the target does not lose the write: with `Rows` holding `array{1, 2}` and `More` holding `array{9}`, `set Rows[0] = block{ set Rows += More; 7 }` leaves `array{7, 2, 9}` (measured on a 44.10 Launch Session). For readable code, compute the value first, then `set`.
- A failure later in the same failure context undoes the `set` (`failure.md`).
- [BPVM] Keep `set` out of index expressions (`A[set A[1] = 13; 1]`): which element is read is not the same on every Verse runtime.

### Compound assignment

- `set X += V`, `-=`, `*=` and `/=` update a `var` in place: both sides have the same type, `/=` exists for `float` only, appending takes an array (`set A += array{V}`), and a user-defined `operator'+'` is never used. Overloads and codes: `operators.md`.
- The target is evaluated once and read and written in one step: `set Arr[I] -= V` fails, changing nothing, when the slot does not exist, and `set M[K] += 1` fails on a missing key.
- In the 3509 messages `ref t` stands for the assignable target; like the `^` in the 3515 message it is compiler notation, not syntax you can write.

### Value and reference semantics

- A struct or container that holds a class instance holds the reference: copies of the struct share the object, and the same instance stored twice in an array is one object.
- `for (E : Arr)` iterates the value `Arr` had when the loop started. `E` is an immutable copy: `set E = …`, and `set E.F = …` on a struct element, are 3509. On a class-instance element `set E.Health = …` works.
- To change value elements in place, index them (`for (I -> E : Arr) { if (set Arr[I] = E * 2) {} }`) or rebuild (`set Arr = for (E : Arr) { E * 2 }`).
- There are no by-reference parameters. To "modify" a value argument, return the new value and `set` it at the call site.
- Copies cost time on hot paths: a `var` array field passed to a function is copied on every call, and `set A += array{X}` rebuilds `A`. What to write instead: `../performance.md`.

### Nested paths

- Under a `var` of value type every level is assignable and levels combine freely: `set A[I] = …`, `set M[K][I] = …`, `set S.Inner.X = …`, `set A[I].F = …`.
- A struct field is assignable only if the struct is declared `struct<computes>`; on a plain `struct` it is 3509, and the whole value must be replaced.
- Tuple elements and option contents are not assignable (`set T(0) = …`, `set O? = …`: 3509). Replace the whole tuple or option.
- Every indexing step can fail, and then the whole `set` fails and changes nothing: `set Grid["b"][0] = 1` fails while key `"b"` is absent. Insert the inner container first.
- Through a class instance, the field written must be `var` (3509 otherwise), and the root need not be: `set Units[0].Health = 1` works on an immutable `Units`.
- A non-`var` field that holds an instance can be passed through (`set U.Weapon.Ammo = 5`); a non-`var` field that holds a value cannot be written into (`set U.Items[0] = 5` is 3509).
- The root may be any expression yielding an instance: `set Pick(A, B).Health = 1`, or `set MaybeUnit?.Health = 5` (failable).

### Module-scope state

- The only mutable definition allowed at module scope is `var Name:weak_map(session, t) = map{}` or `var Name:weak_map(player, t) = map{}`, read and written one key at a time; anything else is 3502. A `player` key makes the map persistent. Rules, messages and limits: `persistence-evolution.md`.
- An entry is updated with the nested-path rules: `set Stats[Session][Player].Kills += 1`, or `set Saves[Player].Gold += N` when the entry is a `struct<computes>`. An entry that is a class instance is read and then mutated through its `var` fields.
- A module-scope constant is not the place for mutable state: `State:game_state = game_state{}` is 3512 for a class declared without an effect, a `class<computes>` cannot have `var` fields (3512), and `set` on module-scope data itself is 3509. A `class<allocates>` with `var` fields gets past the compiler as a module-scope instance, but the project then fails to build with 9003 "Runtime error while evaluating module.", reported without a file or line (UEFN 44.10). Keep the state in a `weak_map` entry or in an object you already hold.

### Shadowing: what collides

A definition may not have the same name as any definition that is visible and accessible where it stands. The error is 3532 "The data (/…/F:)X in package … is ambiguous with this definition: …", reported once: at the inner definition, at the later of two in one scope, or at yours when the other is imported.

| New definition | Same name as | Result |
|---|---|---|
| Local (`X := …`, `X:t = …`, `var X:t = …`) or parameter | Earlier local or parameter of the function, same or enclosing block; the function's own name | 3532 |
| Local written `X := …` | A `var` local in scope, or a `var` field of the enclosing class | 3653 "Did you mean to write 'set X = ...'?" |
| `for` variable, `for` filter binding, `if (X := …)` binding | Local or parameter of the enclosing scopes | 3532 |
| Local, `for` variable or `if` binding in a nested block | Local defined *later* in an enclosing block | 3532, at the nested one |
| Local, parameter or `for` variable in a method | Field or method of the class, inherited and interface members included | 3532 |
| Local or parameter | Module-scope function, constant or type; a type parameter | 3532 |
| Local, parameter, `for` variable, field or method | Name of a module (folder) defined in an enclosing module: the own module, its child and sibling modules, each ancestor and that ancestor's siblings, so every top-level folder of the project | 3532 |
| Local, parameter, field or module-scope definition | Public name from a module in `using`, including that module's submodules | 3532 |
| Any definition | Built-in of `/Verse.org/Verse`, visible with no `using` (`Abs`, `Floor`, `Ceil`, `Round`, `Min`, `Max`, `Clamp`, `Lerp`, `Sqrt`, `Mod`, `ToString`, `Join`, `Err`, `NaN`, `Inf`, …) | 3532 |
| Enumerator | Any name visible at module scope where the enum is defined: module-scope definitions, module names, imported names, built-ins (`enum{Wall, Floor}` against the library's `Floor`) | 3532; to keep the name, qualify it (`classes.md` → Enums) |
| Field or method | Module-scope name; another member of the class | 3532 |
| Field | Inherited field | 3532 "…is already defined in `base`, did you mean to add the <override> specifier?" (`classes.md`) |
| Module-scope definition | Definition in the same or an ancestor module: function with the same parameter types, type and function of one name, module and function of one name | 3532 |
| Any of the above | Content Browser asset folder: it is a module like a code folder, so the module-name row above applies | 3532 |

- Order does not matter: a local collides with a module-scope function defined further down the file, and with a member declared later in the class.
- **A new folder takes its name from all code under its parent.** A folder's module name is in scope, with no `using`, in the parent module and in everything nested there, sibling folders included; a top-level folder's name is in scope in the whole project. Creating a folder therefore breaks code that compiled before: each field, parameter and local of that name becomes 3532, with 3588 at its uses. Choose folder names that are unlikely as value names (a folder `Enemies` takes the name from every `Enemies` array below its parent) and never a library name (`Floor`); when a folder already has the name, rename the value (`LiveEnemies`, `Candidates`).
- 3588 "Ambiguous identifier; could be … or …" (for a type name: "Identifier X could be one of many types: … or …") is the *use-site* error. It accompanies 3532 for each unqualified use that sees both definitions.
- 3588 appears alone when two `using` modules export the same name, and when a qualified definition is used without its qualifier.
- 3588 also appears alone inside a class or interface body, at every bare use of a field, parameter or local that has the name of a visible extension method: `Last`, `Find`, `Slice`, `Insert`, `Remove` always, `Length` in a file that imports a SpatialMath module ("Ambiguous identifier; could be …Last, (/Verse.org/Verse:)operator'.Last', …"). The definition itself is accepted, and the same local compiles in a module-level function. Rename it, or read a field as `Self.Length` (`functions.md` → Extension methods).
- For a call that matches two functions the code is 3518 "Multiple overloads of the function match".
- A second definition of a name in the same scope is 3532 in every form (`X := 0` twice, `var X` twice, `X := 0` then `var X`), except `X := …` over a `var`, which is 3653.

### Shadowing: what is allowed

- **Sibling scopes.** The branches of an `if`/`else` or `case`, consecutive `for` loops, consecutive `block`s, consecutive `if (X := …)` conditions, and different functions may reuse a name. A binding in an `if` condition is not visible in its `else`.
- **Overloads.** Functions of one name with distinct parameter types coexist: at module scope, against an imported or built-in function (`Abs(V:vec)`), and a method against a module-scope function.
- **Names that are not visible.** Members of other classes (`Health := U.Health`), enumerators (`team.Red` does not block a local `Red`), names in modules the file does not import, and names inside child modules.
- **Names that are not accessible.** A local may reuse the name of a `<private>` field of a superclass, or of a non-public name in an imported module. A subclass *field* may not reuse an inherited field's name even when that field is private (3593 and 3532).
- **Archetype fields outside the class.** `MakeUnit(Health:int):unit = unit{Health := Health}` is fine at module scope: the field name is not in scope there. As a method parameter of `unit`, `Health` is 3532.

### Shadowing: qualifiers

Prefer a distinct name. When a name is forced (an existing API name, a field that must keep its name), a qualifier makes the definition a different name:

- **Members:** define `(my_class:)Name` and write `(my_class:)Name` or `Self.Name` at every use inside the class. An unqualified use there is 3588 (3518 when both are functions), and so is an unqualified use of the outer name: qualify that one too, `(module_name:)Name` or `(/full/module/path:)Name`. Access through an instance from outside, `Obj.Name`, needs no qualifier.
- **Locals and parameters:** `(local:)Name` on the definition and on every use, also with `var` and `set`, `for` variables and `if` bindings. An unqualified use is 3588. `(local:)` does not separate two locals of the same name.
- **Imported names:** when two `using` modules export one name, qualify each use with the module, `(limits:)Towers()` or `(/Path/To/Module:)Towers()`.
- A class qualifier on a local (`(unit:)Health:int = 5` inside a method) does not help: 3532.

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `X = 5` to assign | A comparison: 3512 "This … can fail…" outside a failure context; inside one it compiles and just compares | `set X = 5`, with `var X:int` |
| `Count := Count + 1` to update | 3532, or 3653 if `Count` is a `var`; plus 3588 at the `Count` on the right | `set Count += 1` |
| `var Count := 0` | 3515 | `var Count:int = 0` |
| `Count += 1`, `Count++` | Syntax error 3100 | `set Count += 1` |
| `set Total = Scores[0]` | 3502, the right-hand side can fail | `set Total = Scores[0] or 0`, or `if (S := Scores[0]) { set Total = S }` |
| `set Hp[I] = Hp[I] - Dmg` | 3502, same reason | `if (set Hp[I] -= Dmg) {}` |
| `set Scores[Name] = 1` as a plain statement | 3512 "This … can fail…" | `if (set Scores[Name] = 1) {}` |
| `set Arr[Arr.Length] = V` or `set Arr += V` to append | The first compiles in a failure context and always fails; the second is 3509 | `set Arr += array{V}` |
| `set P.X = 1.0` where `point := struct:` | 3509 | Declare `point := struct<computes>:`, or `set P = point{X := 1.0, Y := P.Y}` |
| `for (E : Enemies) { set E.Hp = 0 }` with struct elements | 3509, `E` is a copy | `set Enemies = for (E : Enemies) { enemy{Name := E.Name, Hp := 0} }`, or make `enemy` a class |
| `var Copy:[]int = Original` then `set Copy[0] = 9`, expecting `Original` to change | Compiles; `Original` is untouched | `set` the owning `var`, or share a class instance |
| `Push(A:[]int, V:int):void = set A += array{V}` | 3509, parameters are immutable values | Return the new array, `Pushed(A:[]int, V:int):[]int = A + array{V}`, and `set Mine = Pushed(Mine, V)` |
| `set (A, B) = (B, A)` | 3509 | `Tmp := A`, `set A = B`, `set B = Tmp` |
| `Heal(Health:int)` in a class with a `Health` field | 3532 | `Heal(Amount:int)` |
| `for (I := 0..2) { for (I := 0..2) { … } }` | 3532 | `Row`, `Col` |
| `if (X := A[0]) { … }` and later `X := 2` in the same function body | 3532, reported at the `if` | Two names |
| A local or enumerator named `Round`, `Max`, `Floor` | 3532 against the built-in | `RoundIndex`, `MaxHp`; an enumerator may stay as `(surface:)Floor` |
| In a class method: a local or parameter `Last`, or `Length := Distance(A, B)` with a SpatialMath module imported | 3588 at each use: inside a class the name also means the extension method | `LastIndex`, `SweepLength` |
| A field, parameter or local `Enemies` anywhere under the parent of a new folder `Enemies/` | 3532, with 3588 at its uses, from the moment the folder exists | `LiveEnemies`, `Candidates`; or another folder name |
| `var Score:int = 0` at module scope | 3502 | `var Score:weak_map(session, int) = map{}` |
| `State:game_state = game_state{}` at module scope as a global object | 3512; with `game_state := class<allocates>` the file compiles and the project build fails with 9003 | An entry of a `weak_map(session, game_state)`, or a field of an object you already hold |

## Not available to creators

- Live variables (`var live X:int = …`, `live X:int = …`, `set live X = …`) and the reactive constructs built on them, described in the public Verse book as unreleased: `live` is 3506 "Unknown identifier `live`".
