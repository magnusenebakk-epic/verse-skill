# Types

The type system as a whole: the hierarchy, subtyping and variance, inference, refinement types, parametric (generic) types, type aliases, metatypes and function types. Declaring classes, interfaces, structs and enums is in `classes.md`; containers in `containers.md`; generic *functions* beyond their type rules in `functions.md`.

## Mental model

A Verse type describes a **set of values**; it is not a tag stored on a value. `3` is at once an `int`, a `rational`, a `comparable`, an `any`, and a member of every refinement whose range contains it. There is no "the type of `3`", hence no `typeof`, no reflection, and no way to ask an arbitrary value what it is. Three consequences:

1. **Subtyping is set inclusion.** `A <: B` means every `A` value is a `B` value, so an `A` is accepted wherever a `B` is expected, with no conversion syntax.
2. **Unrelated sets never convert.** `int` and `float` share no values, so an `int` is never silently a `float`.
3. **Narrowing needs a runtime check, and only two exist:** the class/interface cast `c[X]` (objects remember their class) and the refinement cast `percent[X]` (a range test). Once a value is typed `any`, `comparable` or a type variable `t`, nothing recovers its original type.

Classes, interfaces, structs and enums are **nominal**: each definition is its own type, related to others only by declared inheritance. Arrays, maps, tuples, options and function types are **structural**: `[]int` is the same type wherever it is written, and an alias merely names it.

The hierarchy has `any` at the top and `false` — the type with no values — at the bottom. The bottom type is why `array{}`, the option `false` and `return` fit anywhere.

Variance follows from what a holder lets you do. A position you only read (array elements, option contents, map keys and values, function results, immutable fields) is covariant; a position you only write (function parameters) is contravariant; a position with both (`var` fields) is invariant. Verse containers are immutable values, so all of them are covariant — something languages with mutable containers cannot allow.

Inference never invents a conversion. Mixed elements or branches take the **join**: the most specific type that contains both, which may be a superclass, an interface, `comparable` or `any`. The join is computed before the expected type is consulted.

Generic code is checked once, against the constraint alone: inside `F(X:t where t:subtype(unit))` the only facts about `t` are those of `unit`. Type arguments cannot be tested at run time, which is why a parametric type is never a cast target. The type *values* that do exist at run time are the metatypes — `subtype(t)`, `castable_subtype(t)`, `concrete_subtype(t)` — which is how Scene Graph APIs take "a kind of component" as an argument.

## Core forms

Subtyping in use — upcasts are implicit, containers are covariant, and `void`, `comparable` and `any` are ordinary parameter types:

```verse
unit := class:
    Hp:int = 100

tank := class(unit):
    Armor:int = 5

TotalHp(Units:[]unit):int =
    var Sum:int = 0
    for (U : Units):
        set Sum += U.Hp
    Sum

Report(Tanks:[]tank, Lead:?tank, ByName:[string]tank):int =
    AsUnits:[]unit = Tanks          # []tank <: []unit
    MaybeUnit:?unit = Lead          # ?tank <: ?unit
    Roster:[string]unit = ByName    # maps are covariant in key and value
    TotalHp(Tanks)                  # upcasts are implicit

Ignore(Value:void):void = {}        # accepts any argument and ignores it

Matches(A:comparable, B:comparable)<computes><decides>:void =
    A = B                           # any two comparable values; fails if they differ

Loot:[]any = array{1, "gold", 2.5}  # heterogeneous; elements can only be passed along
```

Refinement types — a numeric range as a type, entered by a literal or a failable cast:

```verse
percent := type{_X:float where 0.0 <= _X, _X <= 1.0}
wave_number := type{_X:int where 1 <= _X, _X <= 50}

SetVolume(Volume:percent):void = {}
StartWave(Wave:wave_number):void = {}

Configure(Slider:float, Requested:int):void =
    SetVolume(0.5)                       # in-range literal: checked at compile time
    StartWave(3)
    if (Volume := percent[Slider]):      # runtime value: failable cast
        SetVolume(Volume)
    if (Wave := wave_number[Requested]):
        StartWave(Wave)
        Next:int = Wave + 1              # arithmetic gives the base type
```

Parametric types and generic functions (`unit` and `tank` as above):

```verse
# Constrained parameter: the body may use `unit` members on values of type t.
squad(t:subtype(unit)) := class:
    Members:[]t = array{}

    SquadHp()<transacts>:int =
        var Sum:int = 0
        for (M : Members):
            set Sum += M.Hp
        Sum

# Structs and interfaces can be parametric too.
ranked(t:type) := struct:
    Item:t
    Rank:int = 0

# A recursive type may refer to itself with the same argument.
tree(t:type) := class:
    Value:t
    Children:[]tree(t) = array{}

# Generic function: t is inferred from the argument and kept in the result.
Weakest(Units:[]t where t:subtype(unit))<transacts><decides>:t =
    var Best:t = Units[0]
    for (U : Units, U.Hp < Best.Hp):
        set Best = U
    Best

Size(Node:tree(t) where t:type):int =
    var N:int = 1
    for (C : Node.Children):
        set N += Size(C)
    N

Demo(Tanks:[]tank)<transacts>:void =
    TankSquad := squad(tank){Members := Tanks}   # type arguments are always written
    AnySquad:squad(unit) = TankSquad             # t is only read: covariant
    Top := ranked(tank){Item := tank{}, Rank := 1}
    if (W := Weakest[Tanks]):
        Armor:int = W.Armor                      # W is a tank, not just a unit
```

Type aliases and function types (`unit` and `tank` as above):

```verse
grid_pos := tuple(int, int)
lookup(t:type) := [string]t                                # parametric alias
damage_rule := type{_(:unit, :int)<transacts>:int}         # function type
unit_filter := type{_(:unit)<transacts><decides>:void}

Flat(Target:unit, Base:int)<transacts>:int = Base
Armored(Target:unit, Base:int)<transacts>:int =
    if (T := tank[Target]) then Base - T.Armor else Base
IsAlive(Target:unit)<transacts><decides>:void = Target.Hp > 0

weapon := class:
    Rule:damage_rule = Flat                 # a function value in a field

CountIf(Units:[]unit, Keep:unit_filter)<transacts>:int =
    var N:int = 0
    for (U : Units, Keep[U]):               # a <decides> function value is called with []
        set N += 1
    N

Hit(Units:[]unit, Target:unit, Costs:lookup(int), At:grid_pos)<transacts>:int =
    W := weapon{Rule := Armored}
    W.Rule(Target, 10) + CountIf(Units, IsAlive) + At(0)
```

Metatypes — a type passed as a value, used as a cast target or as a constructor:

```verse
part := class<castable>:            # <castable>: it and its subclasses can be castable_subtype values
    Name:string = ""

wheel := class(part):
    Radius:float = 1.0

enemy := class<abstract>:
    Hp:int

grunt := class<concrete>(enemy):    # <concrete>: every field has a default
    Hp<override>:int = 50

# A type value as a cast target; the result type names the parameter.
FindPart(Parts:[]part, PartType:castable_subtype(part))<transacts><decides>:PartType =
    Found := for (P : Parts, Typed := PartType[P]):
        Typed
    Found[0]

# A type value as a constructor. UEFN 44.10 does not construct through the parameter itself: bind it first.
SpawnWave(EnemyType:concrete_subtype(enemy), Count:int)<transacts>:[]enemy =
    Kind:concrete_subtype(enemy) = EnemyType
    for (I := 1..Count):
        Kind{}

Demo(Parts:[]part)<transacts><decides>:float =
    Wave := SpawnWave(grunt, 3)
    FindPart[Parts, wheel].Radius
```

## Rules and edge cases

### The hierarchy

- **`any`** is the top type. Every value converts to it implicitly (argument, initializer, `set`, result); `any(X)` is the explicit spelling. Nothing comes back out: no `=`/`<>`, no use as a map key, no cast `my_class[A]` (all 3509), no members. Use it only for values you never inspect.
- **`comparable`** is the supertype of every type with `=`/`<>`: `int`, `float`, `rational`, `logic`, `char`, `char32`, `string`, enums, `<unique>` classes and interfaces, and arrays, tuples, options, maps and structs built only from comparable parts. Use it as an ordinary parameter or field type, or as the constraint `t:subtype(comparable)`. Map keys must be comparable (3509).
- A `comparable` value can be compared with any other comparable value, but cannot be cast back to its class (3509). Comparison semantics: `operators.md`.
- **Numbers:** `int <: rational <: comparable` and `float <: comparable`. `int` and `float` are unrelated — returning one as the other is 3510. Conversions: `primitives.md`.
- **`void`** as a parameter, field or local type accepts any value; as a result type it lets the body end in any expression. A `void` result is not a usable value: `Count:int = Notify()` is 3509, and returning it as an `int` is 3510.
- **`false` as a type** is the bottom type: no values, a subtype of every type. It is the element type of `array{}` and of the option literal `false`, so those fit any `[]t` or `?t`, and it is the type of `return`, `break` and `Err(...)`, so those fit any expression position. `X:false = 0` is 3509.
- **`true` as a type** has exactly one value, written `false`; `X:true = true` is 3509. You rarely write it.
- **`persistable` is not a type.** It is a specifier and a property of types: `X:persistable = 1` is 3552, and a parameter `D:persistable` or a constraint `t:subtype(persistable)` accepts no argument (3509). Which types qualify: `persistence-evolution.md`.
- Overloads on subtype-related parameter types are ambiguous (3532): `F(:int)` beside `F(:comparable)` or `F(:any)`. See `functions.md`.

### Subtyping and variance

- Upcasts are implicit wherever a type is expected: arguments, initializers, `set`, results, container literals. There is no implicit downcast and no implicit numeric conversion.
- `[]t`, `?t`, `tuple(…)` and `generator(t)` are covariant in their element types. Maps are covariant in **both** key and value: `[int]tank <: [rational]unit`. The reverse direction is 3509.
- `[k]v <: weak_map(k, v)`, never the reverse (3510). `weak_map` is covariant in both parameters too. Basics: `containers.md`.
- Function types are contravariant in parameters and covariant in the result: a function `(:unit):tank` fits `type{_(:tank):unit}`; `(:tank):tank` does not fit `type{_(:unit):unit}` (3509).
- Function effects: a function fits a function type that allows **at least** its effects. A `<computes>` function fits a `<transacts>` type and the unannotated type; a non-`<decides>` function fits a `<decides>` type; a non-`<suspends>` function fits a `<suspends>` type. The reverse is 3509.
- An unannotated function has the default effect, which is more than `<transacts>`, so it does not fit `type{_(:int)<transacts>:int}` (3509). Effect sets: `effects.md`.
- [BPVM] A function is adapted to a function type with different effects, or with a parameter or result of another kind (`void`, `any`, `comparable`), only where it is named directly: `Use(MyFunction)` (`functions.md`).
- A subclass may narrow the type of a non-`var` field it overrides. A `var` field must keep its exact type (3602).
- A parametric type's variance is inferred per parameter from its members, inherited ones included. Only in field types and method results: covariant (`source(tank) <: source(unit)`). Only in method parameters: contravariant (`sink(unit) <: sink(tank)`). In both, or in a `var` field: invariant. In no member: every instantiation converts to every other.
- A conversion in the wrong direction is 3509 for an argument or initializer and 3510 for a function result.

### Inference and joins

- `X := Expr` gives `X` exactly the type of `Expr`. To get a wider type, annotate: `Leader:unit = tank{}`.
- Mixed array elements, map values and `if`/`case` branches join to the single most specific supertype they share: a common superclass, or the one interface they all implement.
- When two unrelated candidates exist — two shared interfaces, or a common superclass plus a shared interface that superclass does not implement — there is no unique join, and the result is `comparable` (if all are comparable) or `any`.
- `int` with `float` joins to `comparable`, which is not a number: `Fs:[]float = array{1, 2.0}` is 3509. Unrelated `<unique>` classes also join to `comparable`.
- The expected type does not steer a join: `Targets:[]damageable = array{Crate, Barrel}` is 3509 when the elements join to `any`. Type each element first (`First:damageable = Crate`), then build the array.
- `array{}`, `map{}` and the option `false` fit every container type of their kind.
- A function body must be a subtype of the declared result (3510).
- Type arguments of a parametric type are never inferred at construction: `box{Value := 1}` is 3605; write `box(int){Value := 1}`. Type variables of a generic function are always inferred from its arguments.

### Refinement types

- Form: `type{_X:int where 1 <= _X, _X <= 50}`. The base is `int` or `float` only; clauses are comma-separated; the placeholder name is arbitrary. A refinement can be named (an alias) or written inline as any annotation, including `?type{_X:int where 0 <= _X}`.
- Each clause compares the placeholder with a **literal** using `<`, `<=`, `>` or `>=`, on either side. Float refinements take float literals and `Inf`/`-Inf`. Everything else is 3502: `=`, `<>`, a named constant, a function call, `NaN`, an integer literal in a float refinement, any other base type.
- A refinement is a subtype of its base, so a refined value is usable wherever the base is. Arithmetic returns the base type: `Wave + 1` is an `int` (3510 if returned as the refinement), and `set Wave += 1` on a refined `var` is 3509.
- Getting in: a literal inside the range is accepted at compile time; a literal outside it is 3509; any other base-typed value needs the failable cast `wave_number[N]` in a failure context (3512 outside one). The cast's argument must have the base type: `percent[1]` is 3509.
- A narrower refinement converts implicitly to a wider one whose range contains it. The other direction needs the cast (3510/3509 without it).
- Float edge cases: `-0.0` equals `0.0`, so it fails `_X < 0.0` and passes `0.0 <= _X`. `NaN` fails every refinement. `Inf` passes unless excluded; `type{_X:float where -Inf < _X, _X < Inf}` is "finite float".
- Disjoint refinements can overload one function name; overlapping ones are ambiguous (3532). `case` works over an `int` refinement.

### Parametric types

- `name(t:type, u:type) := class…` defines a parametric type. `class`, `struct` and `interface` can be parametric; a parametric `enum` or `module` is 3502.
- A parameter is constrained where it is declared: `t:type` (anything), `t:subtype(base)`, `t:subtype(comparable)`, `t:castable_subtype(base)`. Inside the body a `t` value supports exactly what the constraint guarantees: with `t:type` it can only be stored, passed and returned (`A = B` is 3509, `X.Hp` is 3506); with `subtype(unit)` it has `unit`'s members.
- Use: `squad(tank)` in type positions and `squad(tank){…}` to construct. The bare name is not a type (3547). An argument outside the constraint is 3509.
- The same arguments give the same type everywhere; different arguments give distinct types related only by variance.
- A generic function over a constrained parametric type must state a constraint that implies it: `F(S:squad(t) where t:type)` is 3509 when `squad` requires `subtype(unit)`.
- A function's type variable takes one constraint; two `where` entries for the same variable are 3588. A later variable may be bounded by an earlier one: `where t:type, u:subtype(t)`.
- Functions can take **explicit** type parameters: `None(t:type)<computes>:?t = false`, called `None(tank)`.
- Class specifiers and effects go on the macro (`squad(t:type) := class<abstract>:`, `class<computes>`). An effect on the name — `box(t:type)<computes> := class` — is 3502. `<castable>` is 3678 and `<persistable>` is 3502 on a parametric class.
- Inheritance: a parametric type can inherit from ordinary types and from instantiations (`labelled(t:type) := class(box(t))`); an ordinary class can inherit from an instantiation (`int_box := class(box(int))`). Inheriting from the type variable itself is 3590.
- A parametric class or interface cannot inherit from a `<castable>` class or interface: UEFN 44.10 reports 3678 "Parametric class `box(t)` is not castable, but inherits the <castable> attribute." `component` and `entity` are `<castable>`, so there are no parametric components or entities; keep the component ordinary and give it a parametric field.
- An instantiation is not a cast target: for `box(int)[X]` UEFN 44.10 reports 3502 "Dynamic casting to a parametric type is not yet supported." Cast to an ordinary subclass instead (`int_box[X]`).
- Recursion: a type may mention itself with the same arguments (`Next:?list(t)`, `Children:[]tree(t)`). A recursive alias (`nested(t:type) := []nested(t)`) is 3502; self-reference with different arguments (`Next:?poly([]t)`) is 3509; inheriting from itself is 3590.

### Parametric limits and workarounds

- **Definition order (3502 "Can't access a function from a preceding type.").** A parametric type must be defined before the first type position that uses it: a field type, a parameter or result type, a superclass list, an alias. Uses inside function bodies are unaffected.
- Order is source order within a file. The dependable fix: keep parametric types, in dependency order, at the top of the file that uses them, or in one top-down file of shared types. Order across files: `modules-access.md`.
- If the order error persists on a class that lists several parametric superinterfaces, merge them into one interface and inherit that.
- **Mutual recursion (3509 "expects a value of type t, but this argument is an incompatible value of type t").** Two parametric types that refer to each other (`edge(t)` holds a `node(t)`, `node(t)` holds `[]edge(t)`) are rejected. Nesting without a cycle is fine.
- Fixes for mutual recursion: fold the second type into parallel arrays on the first (`OutTargets:[]node(t)`, `OutCosts:[]float`), or make one side refer to a parametric interface that the other implements.
- **Mutable data (3552 "An implicit type parameter … used in the type of mutable data … may not be used in the type of a function").** A function with `where t:type` cannot mention, in a parameter or result, a type with a `var` field whose type involves `t` — directly, in a container, or through another type. Extension methods count.
- Fixes for 3552: make the operation a member of the class (members are exempt); or take the type explicitly — `Depth(t:type, S:stack(t))`, called `Depth(int, S)`; or drop `var`. A `var` field that does not mention `t` is harmless.
- A member cannot add a constraint such as `t:subtype(comparable)`. Pass the capability in instead: `Contains(Item:t, Equal:type{_(:t, :t)<transacts><decides>:void})`.
- **Unused type variable (3503).** Each `where` variable must occur in a parameter in a position that *yields* a `t`: `X:t`, `[]t`, `?t`, or a parametric type that produces `t` in a field or method result. An extension method's receiver counts as a parameter.
- It is 3503 when `t` appears only in the result, only as a parameter of a function-typed parameter, or only through a parametric type that merely consumes `t` (method parameters) or ignores it.
- Fixes for 3503: add a `t`-typed parameter, take `t` explicitly (`EmptyOf(t:type):[]t`), or make the function a member.
- [BPVM] A `where` type variable cannot be passed on as a type value — `Inner(t)` inside `Outer(X:t where t:type)` is rejected when the project is built: 9001 "Type variables introduced by `where` cannot yet be used as values."
- [BPVM] A generic function that builds a parametric object from an argument typed `t->t`, and higher-order generic functions over generic functions, are rejected with 3502 when the project is built. A function-typed field with `t` only in its parameters, filled with a named function at construction, works.

### Type aliases

- `name := type-expression` at module scope names a type: `player_id := int`, `score_table := [string]int`, `on_hit := type{_(:unit):void}`, parametric `lookup(t:type) := [string]t`.
- An alias is not a new type. `player_id` and `int` are interchangeable, and overloads on both collide (3532). For a distinct type, define a struct or class.
- An alias of a class constructs, casts and serves as a type value like the class itself. An alias of a structural type is not a constructor (`maybe_int{}` is 3545).
- Structural type definitions exist only at module scope: inside a class or function, `maybe_int := ?int` is 3502.
- An alias may not be more accessible than the type it names (3593). Access specifiers: `modules-access.md`.
- Define an alias above its uses: an alias named in another alias or in a class field before its own definition is 3502 "Can't access a type alias from a preceding expression."

### Metatypes

- **`subtype(t)`** is the type of type values that are `t` or a subtype: `Kind:subtype(unit) = tank`. It is covariant (`subtype(tank) <: subtype(unit)`), accepts any `t` including `int`, and is a subtype of `type`, the type of all type values. Its values cannot be compared or used as map keys (3509). `subtype(unit)` itself is a type, not a value (3509).
- **`concrete_subtype(t)`** holds a `<concrete>` class under `t` and can construct it: `EnemyType{}`. Only the empty archetype is allowed — `EnemyType{Hp := 10}` is 3552 — so the class's defaults are the configuration. The bound `t` may be abstract. Assigning a class that is not `<concrete>` is 3509.
- The head of `T{}` must be a name or field path. `MaybePrefab?{}` is rejected (3512); bind first: `Chosen := MaybePrefab?`, then `Chosen{}`. Constructing through a plain `subtype(t)` value is 3545 ("… is not a macro").
- UEFN 44.10 reports the same 3545 when the head is a *parameter* of type `concrete_subtype(t)`. Fields, `for` variables and bindings unwrapped from a `?concrete_subtype(t)` do construct; a parameter is first given a typed local: `Kind:concrete_subtype(enemy) = EnemyType`, then `Kind{}`. Or declare the parameter as an option and unwrap it: `EnemyType:?concrete_subtype(enemy)`, then `if (Kind := EnemyType?) { Kind{} }`.
- **`castable_subtype(t)`** holds a class or interface under `t` that is `<castable>` (declared or inherited) and can be a cast target: `PartType[Part]`. For a class without `<castable>` UEFN 44.10 reports 3509 ("…castable_subtype(part), but … type(wheel, wheel)"). This is the one place `<castable>` matters; a cast to a named class needs no specifier (`classes.md`).
- A function result may name a type-valued parameter: `FindPart(…, PartType:castable_subtype(part))<decides>:PartType` returns the type the caller passed.
- **`castable_concrete_subtype(t)`** requires both and allows both `T[X]` and `T{}`.
- The bound of the castable and concrete forms cannot be a primitive or container type (`castable_subtype(int)` is 3509), and metatypes do not nest (`castable_subtype(subtype(part))` is 3509).
- Scene Graph queries take a type value and return that type: `Entity.GetComponent[my_component]` is declared `GetComponent(component_type:castable_subtype(component))<decides><reads><predicts>:component_type`; `FindDescendantComponents(my_component)` yields `generator(my_component)`; tag queries take `castable_subtype(tag)`.
- Prefab references are type values: engine fields such as `EntityType:castable_concrete_subtype(entity)` hold a prefab class, and your own `Prefab:concrete_subtype(entity)` field is spawned with `Prefab{}`. An `@editable` array of them works too: each element of `Items:[]castable_concrete_subtype(entity)` both constructs (`ItemClass{}`) and casts (`ItemClass[Other]`). Details: `../apis/scene-graph.md`.
- **`classifiable_subset(t)`** (`/Verse.org/Verse`) is an immutable set that answers "is anything of this type present?" with inheritance respected: `MakeClassifiableSubset(array{…})`, `Set.Contains[kind]`, `ContainsAll[…]`, `ContainsAny[…]`, `FilterByType(kind)`, `+`. It is experimental: every use is warning 2304 and blocks publishing. See `verse-org.md`.

### Function types

- `type{_(:t1, :t2)<effects>:result}` is the type of a function; `t1->result` is the same type with no specifiers. Writing and calling function values, what can be one, and the effect rules: `functions.md`, `effects.md`.
- Variance: parameters are contravariant, the result is covariant, and a function fits a type that allows at least its effects (Subtyping and variance, above).
- `type{…}` holds exactly one function signature or one refinement: a body (`= …`) or a field (`type{X:int}`) is 3552.

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `X:persistable = …`, `F(D:persistable)` | 3552; the parameter accepts nothing (3509) | The concrete persistable type |
| `A = B` with `A`, `B` typed `any` | 3509 | Type them `comparable` |
| `Targets:[]damageable = array{Crate, Barrel}` (classes sharing 2+ interfaces) | 3509 "…incompatible value of type []any" | `First:damageable = Crate`, `Second:damageable = Barrel`, `array{First, Second}` |
| `StartWave(N)` with `N:int` and a refined parameter | 3509 | `if (W := wave_number[N]). StartWave(W)` |
| `type{_X:int where _X <> 0}`, `where _X <= MaxWave` | 3502 | Literal range bounds only; test other conditions in a `<decides>` function |
| `slot(string)` in a field or signature above `slot(t:type) := class` | 3502 "Can't access a function from a preceding type." | Define parametric types first |
| `edge(t)` and `node(t)` referring to each other | 3509 "…type t, but…type t" | One self-recursive type with parallel arrays, or an interface on one side |
| `IsEmpty(S:stack(t) where t:type)` where `stack` has `var Items:[]t` | 3552 | Member `S.IsEmpty()`, or `IsEmpty(t:type, S:stack(t))` |
| `Flush(S:sink(t) where t:type)` (`sink` only consumes `t`); `EmptyOf(N:int where t:type):[]t` | 3503 | Add `Item:t`; or `EmptyOf(t:type):[]t`; or a member |
| `F(X:t where t:subtype(comparable), t:subtype(named))` | 3588 | One constraint; pass the other capability as a function parameter |
| `box(int)[Base]` | 3502 | `int_box := class(box(int))`, then `int_box[Base]` |
| `my_component(t:type) := class(component)` | 3678 | Ordinary component with a `box(int)` field |
| `Kind:castable_subtype(part) = wheel`, no `<castable>` on `part` or `wheel` | 3509 | `part := class<castable>` |
| `EnemyType{Hp := 10}` through `concrete_subtype(enemy)` | 3552 | `EnemyType{}`; put defaults in the class |
| `MaybePrefab?{}` | 3512 | `Chosen := MaybePrefab?`, then `Chosen{}` |
| `EnemyType{}` where `EnemyType:concrete_subtype(enemy)` is a parameter | 3545 on UEFN 44.10 | `Kind:concrete_subtype(enemy) = EnemyType`, then `Kind{}`; or an option parameter `EnemyType:?concrete_subtype(enemy)`, `Kind := EnemyType?`, then `Kind{}` |
| Passing a `<transacts>` function as `type{_(:int)<computes>:int}`, or an unannotated one as a `<transacts>` type | 3509 | Give the function no more effects than the type allows |
| `Use(Show)` where `Show` is overloaded | 3502 | `ShowInt(X:int):void = Show(X)`, then `Use(ShowInt)` |

## Not available to creators

- Mutable type sets (`classifiable_subset_var`, `classifiable_subset_key`, `MakeClassifiableSubsetVar`) and `GetCastableFinalSuperClass` / `GetCastableFinalSuperClassFromType`: described in the Verse book, absent from the 44.10 digests.
- More than one constraint on a single type variable (`where t:subtype(a), t:subtype(b)`): described in the Verse book as not yet supported.
