# Functions

Defining and calling functions: parameters, named and default arguments, overloading, extension methods, generic functions (basics), function types and values, and what replaces closures. `return` is in `control-flow.md`; `[]` calls and failure contexts in `failure.md`; what each effect means in `effects.md`; methods, overriding and `<constructor>` functions in `classes.md`; type parameters in depth in `types.md`.

## Mental model

**Every function is a named definition.** `Name(Params)<effects>:result = body` exists only at module scope or inside a class or interface. There are no function literals and no functions inside functions, so there are no closures. A function *value* is always a reference to a named function, optionally bound to one object (`Obj.Method`). Whatever a closure would capture has to live in an object: fields hold the captured values, a method is the body, and constructing the object is the capture.

**A parameter list is one tuple pattern, and a call passes one value.** `F(1, 2)` passes the tuple `(1, 2)`; named parameters are named elements of that tuple. This is why a tuple variable can stand in for several arguments, why a parameter can destructure a tuple, and why every argument error (wrong count, wrong type, missing `?Name`) is the same 3509 mismatch against a type printed as `tuple(int,?Delay:float = ...)`.

**The signature is the whole contract.** The result type is mandatory and the effects are written between `)` and `:`. Effects are part of the function's type: they decide where the function may be called, whether a call is written `F(…)` or `F[…]`, and which function-typed parameters accept it. The body is an expression, and its last expression is the result.

**Overloads must be disjoint, and that is proven at the definition.** Two functions may share a name only if no argument could ever match both. The compiler checks this when the functions are defined, not when they are called. "A different type" is therefore not enough: `[]int` and `[]float` share the empty array, `?t` and `logic` share `false`, and a class and an interface can share an instance. The result type and the effects never take part.

**Names never shadow.** A parameter that has the name of a field, a method or a module-scope function is an error, not a new binding (`mutability.md`).

## Core forms

A definition: the last expression is the result. A `<decides>` function is defined with `()` and called with `[]` inside a failure context.

```verse
DamageAfterArmor(Damage:int, Armor:int):int =
    Reduced := Damage - Armor
    if (Reduced < 1) then 1 else Reduced

ValidSlot(Index:int, SlotCount:int)<computes><decides>:int =
    Index >= 0
    Index < SlotCount
    Index

SlotLabel(Index:int):string =
    if (ValidSlot[Index, 5]):
        "slot"
    else:
        "no slot"
```

Named parameters: `?Name:t = Default` is optional, `?Name:t` is required, and both are passed only as `?Name := Value`, in any order, after the positional arguments.

```verse
SpawnWave(Count:int, ?Delay:float = 1.0, ?Elite:logic = false, ?Label:string):string =
    if (Elite?) then "elite " + Label else Label

StartWaves():void =
    SpawnWave(5, ?Label := "scouts")
    SpawnWave(8, ?Elite := true, ?Label := "guards")
    SpawnWave(3, ?Label := "boss", ?Delay := 4.0, ?Elite := true)
```

Tuples and parameter lists convert into each other: a tuple supplies several positional parameters, and a parameter can destructure a tuple argument.

```verse
Reach(X:int, Y:int):int = Abs(X) + Abs(Y)

Offset(Origin:tuple(int, int), (DX:int, DY:int)):tuple(int, int) =
    (Origin(0) + DX, Origin(1) + DY)

FarthestReach():int =
    Cell := (3, -4)
    Moved := Offset(Cell, (1, 1))
    Reach(Cell) + Reach(Moved)       # each tuple fills X and Y
```

Overloads: one name, parameter lists that no argument can match twice.

```verse
Describe(Value:int):string = "int"
Describe(Value:float):string = "float"
Describe(Value:string):string = "string"
Describe(Left:int, Right:int):string = "two ints"

Labels():[]string = array{Describe(1), Describe(1.0), Describe("one"), Describe(1, 2)}
```

Extension methods: `(Receiver:type).Name(Params)` adds a method-call spelling to any type.

```verse
(Value:int).Clamped(Low:int, High:int)<computes>:int =
    if (Value < Low) then Low else if (Value > High) then High else Value

(Text:string).IsBlank()<computes><decides>:void =
    Text.Length = 0

(Scores:[]int).Total()<transacts>:int =
    var Sum:int = 0
    for (Score : Scores):
        set Sum += Score
    Sum

Summary(Name:string, Scores:[]int)<transacts>:int =
    if (Name.IsBlank[]) then 0 else Scores.Total().Clamped(0, 999)
```

Generic functions: type variables are declared in a `where` clause after the last parameter and inferred from the arguments.

```verse
FirstOr(Items:[]t, Default:t where t:type):t =
    if (Item := Items[0]) then Item else Default

CountOf(Items:[]t, Target:t where t:subtype(comparable))<computes>:int =
    Matches := for (Item : Items, Item = Target) { Item }
    Matches.Length

Lookups():int = FirstOr(array{4, 5}, 0) + CountOf(array{"a", "b", "a"}, "a")
```

Function types: `type{_(:t)<effects>:u}` names the type of a function; a module function is passed by name and a method as `Obj.Method`, which keeps its object.

```verse
damage_rule := type{_(:int)<transacts>:int}

Armored(Damage:int)<transacts>:int = Damage - 5
Critical(Damage:int)<transacts>:int = Damage * 2

ApplyRules(Damage:int, Rules:[]damage_rule)<transacts>:int =
    var Result:int = Damage
    for (Rule : Rules):
        set Result = Rule(Result)
    Result

score_tracker := class:
    var Earned:int = 0
    Add(Points:int)<transacts>:void =
        set Earned += Points

RewardAll(Award(:int)<transacts>:void, Kills:[]int)<transacts>:void =
    for (Points : Kills):
        Award(Points)

Demo()<transacts>:int =
    Tracker := score_tracker{}
    RewardAll(Tracker.Add, array{10, 25})          # bound method
    Tracker.Earned + ApplyRules(40, array{Armored, Critical})
```

Subscribing a handler is the same thing: the argument is a bound method whose type must be the event's `type{_(:t):void}`.

```verse
using { /Fortnite.com/Devices }
using { /Verse.org/Simulation }

door_controller := class(creative_device):
    @editable
    Button:button_device = button_device{}

    var Presses:int = 0

    OnBegin<override>()<suspends>:void =
        Button.InteractedWithEvent.Subscribe(OnPressed)

    OnPressed(Agent:agent):void =
        set Presses += 1
```

Instead of a closure, a class whose fields hold the captured values. Construction is the capture; a `var` field is captured mutable state.

```verse
# JS: makeScaler = k => x => x * k
scaler := class:
    Factor:int
    Apply(Value:int)<computes>:int = Value * Factor

# JS: a closure over a mutable `readyAt`
cooldown := class:
    Duration:float
    var ReadyAt:float = 0.0
    TryUse(Now:float)<transacts><decides>:void =
        Now >= ReadyAt
        set ReadyAt = Now + Duration

UseCaptured()<transacts>:int =
    Triple := scaler{Factor := 3}
    Step := Triple.Apply                 # type{_(:int)<computes>:int}, Factor travels with it
    Dash := cooldown{Duration := 2.5}
    if (Dash.TryUse[10.0]) then Step(5) else 0
```

Instead of passing a lambda as behavior, a strategy interface: one method, one class per behavior, configuration in fields.

```verse
target_scorer := interface:
    Score(Distance:float, Health:float)<computes>:float

prefer_close := class(target_scorer):
    Score<override>(Distance:float, Health:float)<computes>:float = -Distance

prefer_weak := class(target_scorer):
    Bias:float = 1.0
    Score<override>(Distance:float, Health:float)<computes>:float = -Health * Bias

Better(Scorer:target_scorer, A:tuple(float, float), B:tuple(float, float))<computes>:tuple(float, float) =
    if (Scorer.Score(A) >= Scorer.Score(B)) then A else B

PickTarget()<transacts>:tuple(float, float) =
    Better(prefer_weak{Bias := 2.0}, (30.0, 80.0), (55.0, 10.0))
```

Comparator injection: the capability a constraint cannot express (ordering) is passed in as a named function.

```verse
fighter := class:
    Name:string
    Health:int

ByHealth(A:fighter, B:fighter)<computes><decides>:void =
    A.Health < B.Health

InsertSorted(Sorted:[]t, Item:t, Less(:t, :t)<computes><decides>:void where t:type)<computes>:[]t =
    Before := for (Other : Sorted, not Less[Item, Other]) { Other }
    After := for (Other : Sorted, Less[Item, Other]) { Other }
    Before + array{Item} + After

Recruit(Roster:[]fighter, Rookie:fighter)<computes>:[]fighter =
    InsertSorted(Roster, Rookie, ByHealth)
```

## Rules and edge cases

### Definitions and bodies

- The form is `Name(Params)<effects>:result = body`, with any block form for the body (`syntax.md`). The result type is required: `F(X:int) = X + 1` is 3560, `F(X:int) := X + 1` is 3542.
- The last expression of the body is the result and must be a subtype of the declared type (3510). A `:void` function accepts any body and discards its value. For early exit see `return` in `control-flow.md`.
- Every parameter needs a type (`F(X)` is 3540). A parameter may be unnamed: `OnHit(:int, Damage:int)` ignores its first argument. Two parameters with the same name are 3532.
- Parameters are immutable. `set X = …` on a parameter is 3509 ("not declared with `var`") and `var X:int` in a parameter list is 3502. Copy into a local `var`.
- Definition order is free: a function may call one defined later in the file or module, so mutual recursion needs no forward declaration.
- No attributes or specifiers on parameters (3596).
- A refinement cannot be written inline on a parameter: `F(D:int where D > 0)` is 3624, because `where` in a parameter list declares type variables. Name the type first, `positive := type{X:int where X > 0}`, then `F(D:positive)` (`types.md`).

### Calls

- `F(…)` calls a function without `<decides>`; `F[…]` calls one with it, in a failure context. The wrong bracket is 3511 either way (`failure.md`).
- An argument must be a subtype of the parameter's type. Nothing converts `int` to `float`: `F(1)` for `F(X:float)` is 3509 (`primitives.md`).
- A wrong argument count is also 3509: "expects a value of type tuple(int,int), but this argument is an incompatible value of type type{1}". A literal prints as `type{5}`, a defaulted named parameter as `?Delay:float = ...`.
- With several overloads and no match: 3509 "No overload of the function `F` matches the provided arguments (…). Could be any of: …".

### Named and default parameters

- `?X:t = D` is optional; `?X:t` is required, still by name. Either is passed only as `?X := V`. Passing it positionally, omitting a required one, writing `X := V` without the `?`, or using a name the function does not have are all 3509.
- Named parameters come after all positional ones in the definition (3629). At the call, named arguments come after the positional ones (3629 with 3509) and may be in any order. The same name twice is 3628.
- A default on a parameter without `?` is 3625. There are no positional optional parameters.
- A positional parameter cannot be passed by name: `F(?A := 1)` for `F(A:int)` is 3509. `F(A := 1)` does compile, but it is a definition used as the argument: it creates a local `A` in the caller and passes its value by position, and the name is never matched against the parameter.
- Inside the body the parameter is plain `X`; `?X` there is 3630.
- A default is evaluated at each call that omits the argument, in the callee's scope. It may use module-scope definitions, earlier parameters (a later one is 3502) and, in a method, the instance's members, so a subclass override of a field changes the default.
- A default may not fail, suspend, or call a function that has no effect specifier (3512), and its effects must fit the function's own: a `<transacts>` call in the default of a `<computes>` function is 3512. A default of the wrong type is 3509.
- Arguments are evaluated positional first, left to right, then the named ones in the order written at the call, not in parameter order. Do not rely on when a default's side effects run relative to the supplied arguments.

### Tuples as arguments

- A tuple supplies all positional parameters (`Reach(Cell)`), and several arguments fill one tuple parameter (`F(P:tuple(int, int))` called as `F(3, 5)`). Nested patterns work: `F(A:int, (B:int, C:int))` accepts `F(1, (2, 3))`, `F(1, Pair)` and `F(Whole)`.
- A single array parameter also accepts several arguments: `Total(Xs:[]int)` can be called as `Total(1, 2, 3)`. Exactly one argument is not a tuple: `Total(1)` is 3509; write `Total(array{1})`.
- A tuple variable cannot be combined with named arguments: `F(Args, ?C := 5)` is 3509. Spell the positional arguments out.
- `F(X:tuple())` is called as `F()` or `F(())`.
- A tuple parameter made only of named parameters, `F(Base:int, (?W:int = 1, ?H:int = 2))`, needs an explicit `()` when all are defaulted (`F(5)` is 3509) and cannot be given exactly one: `(?H := 3)` is a parenthesized named value, not a tuple (3509). Pass none or at least two.

### Effects in a signature

- Effect specifiers go after `)` and before `:`. Access specifiers and `<override>` go on the name: `Heal<public>(Amount:int)<transacts>:void`. An effect on the name is 3596 ("Attribute computes cannot be used with names.").
- A function with no effect specifier has the default effect and cannot be called from a failure context or from `<transacts>`/`<computes>` code (3512). Rules and combinations are in `effects.md`.

### Overloading

- Overloads are told apart by parameters only. The same parameters with a different result type or different effects are 3532: "The function (/…:)F(:int) in package … is ambiguous with this definition: …".
- Distinct: a different number of positional parameters; `int`, `float`, `char`, enums, structs and unrelated classes against each other; any of those against `logic`, `string`, an array, an option or a map (`F(X:int)` with `F(Xs:[]int)`); refinement types whose ranges do not overlap.
- Indistinct (3532), because one value fits both:
  - `logic`, `string` and every array, option and map type, in any pairing: `[]int`/`[]float`, `string`/`[]int`, `?int`/`?float`, `logic`/`?t`, `[]t`/`[k]v`;
  - `int` and `rational`; a class and its subclass; an interface and any class, even an unrelated or `<final>` one; two interfaces;
  - `any`, `void` or `comparable` against a type they include;
  - two function types, whatever their signatures;
  - a type variable against anything: `F(X:t where t:type)` and `F(X:int)`;
  - overlapping refinements, or a refinement and its base type;
  - `F(P:tuple(int, int))`, `F(X:int, Y:int)` and `F(Xs:[]int)`: one call fits all three.
- Named parameters count by name and type: `F(?X:int)` and `F(?Y:int)` are distinct, and so are `F(?X:int)` and `F(X:int)`. Reordering the named parameters or adding a default changes nothing (3532), and two overloads that can both be called with no named arguments are indistinct: `F()` with `F(?X:int = 1)`, or `F(?X:int = 1)` with `F(?Y:int = 1)`.
- One hole: `F(V:int)` and `F(V:int, ?Opt:string = "")` are accepted, but `F(1)` is then 3518 "Multiple overloads of the function match the provided arguments". Give the overloads different names.
- A function and a non-function with the same name collide (3532). So does a method that has the name and parameter types of a module-scope function visible from the class; with different parameters the two coexist as overloads.
- A subclass may add an overload of an inherited method. Repeating the same parameters is an override and needs `<override>` (`classes.md`).

### Extension methods

- `(Receiver:t).Name(Params)<effects>:result = body`, called as `Value.Name(…)`, or `Value.Name[…]` with `<decides>`. The receiver type can be anything: `int`, `string`, arrays, maps, options, tuples (`(P:tuple(int, int)).Norm()`), structs, enums, classes, interfaces, or generic (`(Items:[]t where t:type).LastOr(Default:t)`). The API uses them widely: `Agent.GetFortCharacter[]`, `Array.Slice[…]`.
- An extension method is an ordinary function with a receiver. It sees only what any outside code sees (a `<private>` member is 3593), is resolved from the static type of the receiver, and cannot be overridden.
- It never competes with a class's own method. Same name and parameters as a method of the receiver's class is 3532 at the definition; with different parameters it is one more overload.
- Receivers follow the overload rules: `(A:[]int).Total()` with `(A:[]float).Total()` is 3532, and so is the same name on a class and on its subclass. Use different names.
- An extension method's name is visible as a bare identifier, and inside a class or interface body a bare name may also be an extension method called on `Self`. So there, every bare use of a field, parameter, local, `for` variable or `if` binding that has the name of any visible extension method, on any receiver type, is 3588 "Ambiguous identifier; could be …Last, (/Verse.org/Verse:)operator'.Last', …". The definition itself is accepted; a name that is never used gives no error.
  - Always visible: the array methods `Last`, `Find`, `Slice`, `Insert`, `Remove` (and `RemoveElement`, `ReplaceAll` and their variants). `Length` joins them in a file that imports a SpatialMath module, which declares `(V:vector3).Length()`; without that import a local `Length` compiles. Your own extension methods count as well.
  - Rename the local or parameter (`LastIndex`, `SweepLength`). Read a field as `Self.Length`, or rename it.
  - Module-level functions, the bodies of extension methods included, are not affected: `Last := 3` compiles and is usable there.
- It must be called with a receiver and cannot be used as a value: `5.Doubled` is 3506 ("Unknown member"), `Doubled(5)` is 3506.
- With two or more named-only parameters and no positional one, passing exactly one named argument is 3509: `"ab".Repeat(?Times := 3)` for `(Text:string).Repeat(?Times:int = 2, ?Sep:string = "")`. Passing none or two works. Make the first parameter positional, or use a plain function.
- Defined inside a class, an extension method can use the class's members and is callable only from that class's code. An extension on a class can be called from inside that class without `Self.`.
- The receiver cannot be a destructured tuple: `(X:int, Y:int).Sum()` is 3101.

### Generic functions

- Type variables are declared after the last parameter, inside the parentheses: `F(A:t, B:u where t:type, u:type)`. A `where` before another parameter is 3502.
- Constraints are `t:type` (any type) and `t:subtype(base)`. With `subtype(base)` the body can use the members of `base`, and a result typed `t` keeps the caller's own type. `=` and `<>` on `t` need `t:subtype(comparable)` (3509 otherwise).
- Type arguments are always inferred. Every type variable must appear in a parameter: used only in the result type it is 3503.
- [BPVM] Generic functions that take other generic functions as arguments can be rejected when the project is built (3502). Keep generic higher-order helpers one level deep (`types.md`).

### Function types and values

- `type{_(:t1, :t2)<effects>:result}` is a function type; `_` stands for the name and the result type is required. Parameter names are optional (`type{_(Left:int, Right:int):int}`). Name it with `alias := type{…}`; `callback(t:type) := type{_(:t):void}` is a parametric alias.
- A name may be written in place of `_`: `type{Callback(:int):void}`.
- In a parameter list `F(:t):u` is shorthand for `F:type{_(:t):u}`.
- Function types work for parameters, results, locals, `var`s, fields, array elements, map values and options. They are not comparable: no `=`, and not usable as a map key (3509).
- What can be a value: a module-scope function (`Armored`, `Module.Function`), a method bound to an instance (`Obj.Method`, or the bare method name inside its class, which binds `Self`), and a generic function where a concrete function type is expected.
- A bound method keeps the object it was taken from, even if the variable it was read through is reassigned afterwards.
- A function value is called like a function, and by its type's effects: `Rule(X)`, or `Test[X]` in a failure context when the type has `<decides>` (3511 for the wrong bracket). A call result can be called directly: `Pick()(1, 2)`.
- A function type without specifiers has the default effect, exactly like a function. A parameter typed `F(:int):int` cannot be called from `<transacts>` code or a failure context (3512); declare `F(:int)<transacts>:int` for that.
- A function is accepted where a different function type is expected if it does less: fewer effects (`<computes>` for `<transacts>`; `<computes>` or `<transacts>` for an unannotated type; no `<decides>` for `<decides>`), wider parameter types, a narrower result type.
- The reverse is 3509: a function without specifiers for a `<transacts>` type, `<decides>` for a type without it, `<suspends>` for a type without it (a `<suspends>` handler passed to `Subscribe`).
- Named parameters are part of a function type by name, defaults are not: a function `(Target:int, ?Power:int = 1)` fits `type{_(:int):int}` and `type{_(:int, ?Power:int):int}`, but not `type{_(:int, ?Force:int):int}` (3509).
- [BPVM] That conversion happens only where the function is named directly: `Run(Pure)`, `F:t = Obj.Method`. A function already held in a variable, parameter or field, or chosen by an `if` between functions of different types, must have exactly the expected type; otherwise 3502 "Using a value of type … as a value of type … is not yet implemented."
- [BPVM] A method inherited from a class defined outside your project cannot be converted at all, and passing one to a parametric event's `Subscribe` already needs a conversion: 3502 "Coercing the function … is unsupported". Wrap it in a method of your own class. The safe habit is to give every callback exactly the declared type.
- Diagnostics print a function type without specifiers as an arrow: `int->int`, `tuple(int,int)->int`. The arrow is also accepted as a type (`F:int->int`), but it cannot carry effects; use `type{}`.

### No closures

- A function defined inside a function or method is 3502 "Functions declared at this scope are not supported."
- A function literal, `(X:int) => X * 2`, is 3502 "Function literals are not yet implemented." `=>` only pairs a key with a value in `map{}`.
- A class, struct, interface or enum defined inside a function is 3502 "Type definitions are not yet implemented outside of a module scope."
- `var F():int = …` (a reassignable function) is 3502. Use a `var` field or local of a function type.
- The replacements (Core forms): a module-scope helper with extra parameters for what it needs; a class whose fields are the captured values; a strategy interface; a function-typed parameter or field given a named function.

### Names that cannot be values

- An overloaded name, including an overloaded method: 3502 "Referencing an overloaded function without immediately calling it is not yet implemented". This covers the built-ins with several signatures: `Abs`, `Min`, `Max`, `Clamp`, `Floor`, `Ceil`, `ToString`, `Print`, `ArcTan`.
- Extension methods (3506), operators, and a class name used as a constructor (`G:type{_():unit} = unit` is 3509). There are no unbound methods: `unit.Hp` is 3506.
- Fix for all of them: a one-line named wrapper, `AbsInt(X:int):int = Abs(X)`, then pass `AbsInt`.
- Library functions with a single signature are ordinary values: `Sqrt`, `Sin`, `Mod`, `Quotient` and `Round` can be passed as they are.

### Recursion

- Direct and mutual recursion are allowed at module scope and in methods, with any effects (a recursive `<computes>` function is fine).
- [BPVM] Depth is limited to about 120 nested Verse calls, counting every call in progress, not just the recursive function. Exceeding it is a runtime error that no failure context catches: "Infinite script recursion (120 calls) detected". Other runtime limits are in `concurrency.md`.
- Recurse only where depth is small by construction (tree height, halving); iterate with `for` or `loop` when depth grows with the data.

### Module-scope functions versus methods

- A module-scope function has no `Self`. It is called by name where it is in scope or as `Module.Name(…)`, and is `<internal>` unless marked `<public>`; `<private>` at module scope is 3594 (`modules-access.md`).
- A method lives in a class or interface, sees the instance's members directly or through `Self`, and calls sibling methods by bare name. It needs an instance: `turret.Fire()` on the class is 3506. There are no static methods; write a module-scope function.
- Only methods dispatch on the object's runtime class (`<override>`). Module-scope functions and extension methods are chosen at compile time.
- Constructor functions, `MakeUnit<constructor>(…) := unit{…}`, are in `classes.md`.
- Operator functions, `operator'+'(L:vec, R:vec):vec`, are in `operators.md`.

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `SpawnWave(5, 0.5)` for `(Count:int, ?Delay:float = 1.0)` | 3509 "expects … tuple(int,?Delay:float = ...), but this argument is … tuple(type{5},type{0.500000})" | `SpawnWave(5, ?Delay := 0.5)` |
| `Damage(5)` for `(Amount:int, ?Source:string)` | 3509: `?Source` has no default | `Damage(5, ?Source := "Trap")` |
| `Bad(X:int = 1):int` | 3625: a default needs a named parameter | `Bad(?X:int = 1):int` |
| `F(?B := 1, 2)` | 3629 and 3509 | `F(2, ?B := 1)` |
| `F(?A:int = Compute())` where `Compute` has no effect specifier | 3512 "…has the 'no_rollback' effect" | `Compute()<computes>:int`, or compute in the body |
| `Hit(X:int):int` and `Hit(X:int)<transacts><decides>:int` | 3532: effects do not distinguish overloads | Two names: `Hit`, `TryHit` |
| `Sum(Xs:[]int)` and `Sum(Xs:[]float)` | 3532: every array type includes the empty array | `SumInts`, `SumFloats` |
| `Apply(X:base)` and `Apply(X:derived)` | 3532: a `derived` is a `base` | One function, cast inside (`classes.md`) |
| `Outer():int =` with `Inner(Y:int):int = Y * 2` in its body | 3502 "Functions declared at this scope are not supported." | Module-scope `Inner`, extra parameters for what it used |
| `Apply((X:int) => X * 2, 1)` | 3502 "Function literals are not yet implemented." | `Double(X:int):int = X * 2`, then `Apply(Double, 1)` |
| `Op := Abs` or `Apply(Min)` | 3502 "Referencing an overloaded function without immediately calling it…" | `AbsInt(X:int):int = Abs(X)`, pass `AbsInt` |
| `Handler := 5.Doubled` (extension method) | 3506 "Unknown member `Doubled`" | A plain function as the value |
| `Test(3)` where `Test:type{_(:int)<computes><decides>:void}` | 3511 | `if (Test[3])` |
| `Run(F(:int):int)<transacts>:int = F(1)` | 3512: the unannotated function type is no_rollback | `Run(F(:int)<transacts>:int)<transacts>:int` |
| `Run(Plain)` where `Plain` has no specifier and `Run` wants `F(:int)<transacts>:int` | 3509 "…incompatible value of type int->int" | `Plain(X:int)<transacts>:int` |
| `Event.Subscribe(OnHit)` with `OnHit(X:int)<suspends>:void` | 3509: a `<suspends>` function is not a `type{_(:int):void}` | Non-suspending handler that does `spawn{ Work(X) }` |
| `SetDamage(Damage:int)` in a class with a field `Damage` | 3532 on the parameter, 3588 at its uses | Rename: `NewDamage` |
| `F<computes>(X:int):int` | 3596 "Attribute computes cannot be used with names." | `F(X:int)<computes>:int` |

## Not available to creators

- Nested functions and closures over local variables (described in the Verse book as unreleased).
- Function literals written with `=>`.
- Transparent functions without a declared result type, `F(X:int) := X + 1` (announced in the book for a future version).
