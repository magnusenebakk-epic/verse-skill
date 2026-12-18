# Classes, interfaces, structs and enums

Defining, constructing and using your own types: classes and their specifiers, constructor functions, inheritance and overrides, field defaults, interfaces, casts, identity, structs and enums. Neighbours: `var`/`set` and the no-shadowing rule in `mutability.md`; variance, parametric types and `subtype`/`castable_subtype`/`concrete_subtype` in `types.md`; access specifiers in full in `modules-access.md`; `case` in `control-flow.md`; persistable types in `persistence-evolution.md`; Scene Graph components in `../apis/scene-graph.md`.

## Mental model

Verse has four kinds of user type. A **class** is a reference type with fields, methods, single inheritance and interface implementation. An **interface** is a contract that may also carry fields and method bodies. A **struct** is an immutable value made of fields only. An **enum** is a set of named values. All four are defined at module scope as a constant bound to a macro call: `unit := class<final>(base):`. Specifiers that describe the *type* go on the macro; the name takes only access specifiers.

Objects are not built by running a constructor. They are described: an **archetype** `unit{Name := "Grunt"}` lists field values and every other field takes its default. A field without a default is therefore a required argument, and there is no null and no half-initialized object. Code that must run at creation lives in `block:` clauses of the class body, and a "constructor function" is only a module-level function whose body is an archetype.

Three consequences of this design explain most compile errors:

- **Construction is an effect.** Creating an instance of an ordinary class or struct has the `<transacts>` effect, so it is rejected in `<computes>` code and at module scope unless the type declares a smaller effect such as `<computes>`.
- **Field defaults are evaluated with no object to look at.** A default cannot use `Self`, call your functions or read sibling fields — except earlier `<final>` fields, whose value is the same on every instance.
- **Fields are immutable unless `var`.** Class values are shared references, struct values are copies. A class instance has no equality at all unless its class is `<unique>`, which gives it identity.

Inheritance is explicit and checked for substitutability. A class has at most one superclass and any number of interfaces. Replacing an inherited member requires `<override>` on the name, and the override must be usable wherever the original was: same or narrower result, same or wider parameters, same or fewer effects, same accessibility. Dispatch is always dynamic. Because Verse has no shadowing, member names also collide with parameters, locals and module-level names.

The only runtime type test is the failable cast `t[Value]`, which accepts any class or interface as its target.

## Core forms

A class with required, defaulted and mutable fields, methods, and a `block:` initializer:

```verse
NextTicket()<transacts>:int = 7       # stands in for any <transacts> helper

crate := class:
    Label:string                      # no default: required at construction
    Capacity:int = 10                 # default: optional at construction
    var Count:int = 0                 # mutable
    var Ticket:int = 0
    IsFull()<decides><reads>:void =   # reading a var field needs <reads>
        Count >= Capacity
    Add(N:int)<transacts>:void =      # setting a var field needs <transacts>
        set Count += N
    block:                            # runs for every new instance, after its fields have values
        set Ticket = NextTicket()
```

Construction with an archetype, inline and multi-line:

```verse
MakeCrates()<transacts>:[]crate =
    Small := crate{Label := "small"}
    Big := crate:
        Label := "big"
        Capacity := 50
    array{Small, Big}
```

A hierarchy: an interface, an abstract base, overrides and `(super:)`:

```verse
damageable := interface:
    TakeDamage(Amount:int)<transacts>:void           # no body: abstract
    IsAlive()<reads>:logic

unit := class<abstract>(damageable):
    Name:string
    MaxHealth:int = 100
    var Health:int = 100
    Speed()<computes>:float                           # abstract method
    Describe()<computes>:string = Name
    TakeDamage<override>(Amount:int)<transacts>:void =
        set Health = if (Amount < Health) then Health - Amount else 0
    IsAlive<override>()<reads>:logic = logic{Health > 0}

grunt := class(unit):
    Speed<override>()<computes>:float = 3.5

boss := class<final>(unit):
    MaxHealth<override>:int = 500                     # field override: new default
    var Health<override>:int = 500                    # a var override keeps `var` and the exact type
    Speed<override>()<computes>:float = 1.5
    Describe<override>()<computes>:string = (super:)Describe() + " (boss)"
    TakeDamage<override>(Amount:int)<transacts>:void =
        (super:)TakeDamage(if (Amount > 50) then 50 else Amount)

SpawnWave()<transacts>:[]unit =
    array{boss{Name := "Warden"}, grunt{Name := "Grunt", Health := 40}}

DamageAll(Targets:[]damageable, Amount:int)<transacts>:void =
    for (Target : Targets):
        Target.TakeDamage(Amount)                     # runs the most-derived override
```

Casts: failable downcast with `[]`, total upcast with `()` or a type annotation:

```verse
BossesOnly(Units:[]unit):[]boss =
    for (U : Units, B := boss[U]):                    # the cast filters
        B

Threat(U:unit)<computes>:int =
    if (boss[U]) then 2 else 1

AsUnit(G:grunt):unit = unit(G)                        # same as `Result:unit = G`
```

Constructor functions: plain, failable, delegating, and with `let:`:

```verse
item := class:
    Name:string
    Weight:float = 1.0

weapon := class(item):
    Damage:int

MakeItem<constructor>(InName:string, InWeight:float)<transacts> := item:
    Name := InName
    Weight := InWeight

MakeWeapon<constructor>(InName:string, InDamage:int)<transacts><decides> := weapon:
    Damage := block:
        InDamage > 0                                  # failure here fails the whole constructor
        InDamage
    MakeItem<constructor>(InName, 2.5)                # delegate to the superclass constructor: last entry

MakeCrateOf<constructor>(Kind:string, Rows:int)<transacts> := crate:
    let:
        Slots := Rows * 4                             # local to this archetype
    Label := Kind
    Capacity := Slots

Arm()<transacts>:?weapon =
    if (W := MakeWeapon["Sword", 12]) then option{W} else false
```

An interface with fields and a default method, and two interfaces that share a member name:

```verse
scorable := interface:
    var Score:int = 0                                 # implementers inherit field and default
    Tier:int                                          # no default: the implementer supplies it
    AddScore(N:int)<transacts>:void = set Score += N  # default implementation

toggle_a := interface:
    Enable()<transacts>:void
toggle_b := interface:
    Enable()<transacts>:void

panel := class(scorable, toggle_a, toggle_b):
    Tier<override>:int = 1
    var Enabled:int = 0
    (toggle_a:)Enable<override>()<transacts>:void = set Enabled += 1
    (toggle_b:)Enable<override>()<transacts>:void = set Enabled += 10

UsePanel(P:panel)<transacts>:void =
    P.AddScore(5)
    P.(toggle_a:)Enable()                             # qualified: P.Enable() is ambiguous
    B:toggle_b = P
    B.Enable()
```

Identity with `<unique>`:

```verse
team := class<unique>:
    Name:string

SameTeam(A:team, B:team)<decides><computes>:void =
    A = B                                             # identity, not field values

ScoreOf(Scores:[team]int, T:team)<computes>:int =
    Scores[T] or 0                                    # unique classes can be map keys
```

A struct (declared `<computes>` so it can be built in pure code and updated in place):

```verse
grid_pos := struct<computes>:
    X:int = 0
    Y:int = 0

Step(P:grid_pos, DX:int, DY:int)<computes>:grid_pos =
    grid_pos{X := P.X + DX, Y := P.Y + DY}

SamePos(A:grid_pos, B:grid_pos)<decides><computes>:void =
    A = B                                             # field by field

MoveRight()<transacts>:grid_pos =
    var P:grid_pos = grid_pos{}
    set P.X += 1                                      # changes this variable's copy only
    P
```

Enums used in `case`, closed and open:

```verse
alert_level := enum:
    Calm
    Suspicious
    Hostile

Escalate(Level:alert_level)<computes>:alert_level =
    case (Level):                                     # closed enum: every value covered, no `_`
        alert_level.Calm => alert_level.Suspicious
        alert_level.Suspicious => alert_level.Hostile
        alert_level.Hostile => alert_level.Hostile

item_kind := enum<open>:
    Gear
    Consumable

KindLabel(Kind:item_kind)<computes>:string =
    case (Kind):
        item_kind.Gear => "gear"
        item_kind.Consumable => "consumable"
        _ => "unknown"                                # required for an open enum
```

Member access specifiers on fields and methods:

```verse
wallet := class:
    var<private> Coins<public>:int = 0                # readable anywhere, settable only inside wallet
    Deposit<public>(N:int)<transacts>:void = set Coins += N
    Audit<private>()<reads>:logic = logic{Coins >= 0}
```

## Rules and edge cases

### Class definitions

- Classes, interfaces, structs and enums are defined at module scope only. A type defined inside a class, another type or a function is 3502.
- A class body holds field definitions, methods and `block:` clauses. Any other expression is 3560; a field without a type (`X := 2`) is 3547.
- Members may appear in any order: a method can use a field declared below it, and a field's type can be a class or struct defined later.
- A field without `var` can never be reassigned (`set Obj.F = V` is 3509). If it holds a class instance, that instance's own `var` fields can still be set through it (`set Obj.Inner.N = 5`).
- A method that reads a `var` field needs `<reads>` and one that sets it needs `<transacts>`; under `<computes>` both are 3512. An unannotated method has both (see `effects.md`).
- A method without a body is abstract. It is allowed only in a `class<abstract>` or an interface (3591 otherwise). `<abstract>` is not a method specifier (3596).
- Methods can be overloaded by parameter types.
- No shadowing: a parameter or local named like a field or method of its class, inherited ones included, is 3532. So is a method named like a module-level function. Rename one (see `mutability.md`).
- A class can have a field of its own type (`Next:?node = false`). Immutable cycles cannot be built because an object does not exist until its fields have values; close a cycle through a `var` field or an option set later.

### `block:` initializers

- A `block:` in the class body runs every time an instance is created, whether by an archetype or a constructor function. Several blocks run in source order.
- A block can read every field of the instance — including values supplied by the archetype and fields declared below it — `set` its `var` fields, and use `Self`.
- A block is limited to the class's construction effect, `<transacts>` by default. It can call `<transacts>`, `<reads>` and `<computes>` functions. Calling an unannotated function, a `<suspends>` function, `spawn`, or a failable expression outside an `if` is 3512.
- `block:` is not allowed in interfaces or structs (3610).
- Async or failable setup belongs in a method called after construction (for components, the lifecycle methods in `../apis/scene-graph.md`) or in a failable constructor function.

### Archetypes

- `t{F := V, G := W}` and the multi-line `t:` with one `F := V` per line are equivalent. Entries name fields by bare identifier, in any order, with `:=`.
- Every field without a default must be given, including inherited and interface fields (3600). An unknown field is 3506, a duplicate 3532.
- Wrong shapes: `t{F = V}` and positional `t{V}` are 3552; `t(V)` is read as a type conversion and is 3509; `set` in an entry is 3552; `var` in an entry is 3546.
- An entry cannot read another field of the object being built (3506). Bind a local first or use `let:`.
- Entries are evaluated in the order written, not in declaration order. A failable expression in an entry needs a failure context around the archetype.
- A default is not evaluated when the archetype supplies that field. Otherwise it is evaluated afresh for each instance, so two objects never share a default-constructed sub-object.
- A `<final>` field cannot be set in an archetype (3568) and must have a default (3673).
- Instantiating a `class<abstract>` is 3571; instantiating an interface is 3502.
- Constructing a class or struct has that type's construction effect. With the default `<transacts>`, an archetype in a `<computes>` function is 3512, and so is a module-scope `Default:t = t{}`.

### Constructor functions

- Form: `MakeX<constructor>(Params)<effects> := x:` followed by archetype entries (or `:= x{...}`). It is called like any function, can be overloaded, can take named `?` parameters and can be stored as a value. Parameters may reuse field names (`Name := Name`).
- Only module-level functions may be constructors (3604 inside a class). They declare no return type (3542), their body must be an archetype (3572), and they exist for classes only: not structs (3502), not abstract classes (3571).
- No effect is implied. An unannotated constructor has the default effect, so calling it from `<transacts>` code or a failure context is 3512; write `<transacts>`. `<computes>` is accepted only for a `class<computes>` (3512 otherwise). `<suspends>` is 3604.
- `<transacts><decides>` makes the constructor failable: fail inside an entry and call it with `[]` (parentheses are 3511).
- `let:` inside an archetype introduces definitions visible to the entries after it. `block:` inside an archetype runs statements at that point. Both also work in a plain archetype expression; `let` anywhere else is 3502.
- Delegation: one entry `MakeBase<constructor>(Args)` (`[Args]` when failable) runs a constructor of the same class or of the direct superclass. It must be the last entry, after every field initializer (3690), and there can be only one (3631).
- A constructor of a grandparent or unrelated class is 3635. Applying `<constructor>` to a function that is not a constructor, or writing `F<constructor>(…)` outside an archetype, is 3627.
- When both the delegating constructor and the delegate initialize the same field, the delegating constructor's value wins.
- A plain factory `MakeX(...)<transacts>:x = x{...}` is just as valid; it cannot be delegated to.

### Construction order

- Archetype entries — initializers, `let:`, `block:` and a delegated constructor's entries — are evaluated in written order. The instance then exists with its final field values, and the class-body `block:`s run.
- [BPVM] Class-body blocks of a superclass run before those of its subclasses. Other Verse runtimes can run them subclass-first, so do not let one class's block depend on side effects of another's.

### Class specifiers

Type specifiers go on the `class` macro, before the parent list: `foo := class<abstract><unique>(base):`. On the name they are 3596 (the name takes only access specifiers); after the parent list (`class(base)<final>`) they are 3604. Their order does not matter.

| Specifier | Meaning | Rules |
|---|---|---|
| `<abstract>` | Cannot be instantiated (3571); may declare bodiless methods | A non-abstract subclass must implement every abstract method (3591) |
| `<final>` | Cannot be subclassed (3569) | On a method or field: cannot be overridden (3568) |
| `<concrete>` | Every field, inherited and interface fields included, has a default (3519), so `t{}` is valid | Not with `<abstract>` (3632); subclasses need not be concrete; see `types.md` for `concrete_subtype` |
| `<unique>` | Instances have identity and are comparable | See Identity and equality |
| `<castable>` | The type may be passed where a `castable_subtype(t)` is required; inherited by subclasses | Not needed for `t[X]` casts; not on parametric classes (3678) or structs (3596); see `types.md` |
| `<final_super>` | Fixes the class as a direct child of its parent | Needs a parent (3679); required on a class deriving directly from `component` (`../apis/scene-graph.md`) |
| `<persistable>` | Instances can be stored in persistent data | Must be `<final>` (3663), not `<unique>` (3664), no superclass (3665), no `var` fields (3662); see `persistence-evolution.md` |
| `<computes>`, `<reads>`, `<allocates>`, `<transacts>` | The construction effect | See below |
| `<public>`, `<internal>`, … | Who may construct instances | See Member access |

- On other macros: `interface` accepts `<unique>`, `<castable>` and effect specifiers but not `<final>` or `<abstract>` (3596). `struct` accepts `<concrete>`, `<persistable>` and effect specifiers but not `<final>`, `<unique>` or `<castable>` (3596). `enum` accepts `<open>`, `<closed>` and `<persistable>`.

### Construction effect

- A class or struct without an effect specifier has the `<transacts>` construction effect.
- `class<computes>` can be constructed in `<computes>` functions and at module scope. In return it cannot have `var` fields or be `<unique>`, its superclass and interfaces must be `<computes>` too, and its defaults and blocks cannot construct `<transacts>` types or call `<transacts>` functions (3512 each).
- A subclass does not inherit the specifier: `d := class(c)` over a `class<computes>` is `<transacts>` again.
- `<decides>` and `<suspends>` are not class effects (3512); `<converges>` is 3565.
- `<decides>` and `<suspends>` are 3512 on a `struct` or `interface` as well.
- The 3512 messages name the effect: `allocates` for a `var` field or `<unique>` in a `class<computes>`, and "This class's super-class has the 'transacts' effect" for a superclass declared without `<computes>`.

### Inheritance and `<override>`

- The parent list takes at most one class (3589) and any number of interfaces. Anything else — struct, enum, `int` — is 3590. A class that inherits from itself, directly or through a cycle, is 3557.
- A subclass or implementing-class value is accepted wherever the parent type is expected.
- Redefining an inherited member requires `<override>` on the name: a method without it is 3523, a field 3532. `<override>` after the parentheses is 3596 (plus 3523). `<override>` with nothing to override is 3523.
- A method override may return a subtype, accept supertypes as parameters, rename parameters and drop effects — `<transacts>` to `<computes>`, unannotated to `<transacts>`, and even `<decides>` or `<suspends>`.
- A method override may not widen the return type, narrow a parameter or add an effect. The compiler then treats it as a new, colliding method: 3532 with 3523.
- A field override `F<override>:t = V` must have the same type or a subtype (3602). `var` must match the original, and a `var` override keeps the exact type (3602). Leaving out the default makes the field required again in the subclass.
- The new default is an ordinary field default (Field defaults, below). A field that holds objects is re-defaulted with archetypes, nested as deep as needed: `Kit<override>:loadout = loadout{Items := array{sword{}, shield{Armor := 2}}}`, or the indented `loadout:` form. This is how a subclass carries a preset for an inherited object-valued field (`@editable` component fields: `../apis/scene-graph.md`).
- An override takes no access specifier, `var<…>` included (3650): accessibility is inherited.
- A `<final>` member cannot be overridden (3568). `F<override><final>()` overrides and seals.
- Dispatch is dynamic everywhere: a call through a base-typed value, or from a base-class method, runs the most-derived override, and a base method reading an overridden field sees the subclass's default.

### `(super:)` and `Self`

- `(super:)F(Args)` inside an override of `F` calls the implementation being overridden — a superclass method or an interface's default method. Its result has the parent's declared type.
- It can only name the method being overridden. Another method, a field, a use in a non-overriding method or in a `block:`, or an abstract parent method is 3612.
- `super` alone names the superclass *type*, so `super.F()` is 3506.
- `Self` is the current instance inside methods and `block:`s; pass it, return it, or write `Self.Field`. Members are in scope without it. It is unavailable in field defaults (3502) and outside a class (3548). `self` and `this` do not exist (3506).

### Field defaults

- Allowed in a default: literals, `array{}`, `map{}`, `option{}`, tuples, enum values, module-level constants, archetypes of classes and structs, `+ - *`, float `/`, string and array `+`, `if` expressions, and failable expressions wrapped in `logic{}`, `option{}` or `or`.
- A default may call only functions whose signature carries `<converges>`. You cannot declare that effect (3565), so every function and method you write, whatever its effects, and every `<constructor>` function is 3582 "Divergent calls…".
- Library functions follow the same rule: usable only when the digest shows `<converges>` (for example `MakeColorFromHex`). `Min`, `Max`, `Clamp`, `Sqrt` and `ToString` do not have it, and string interpolation calls `ToString`, so `"{X}"` is rejected too.
- `set` in a default is 3582; a `var` local inside one is 3512; a failable expression outside a failure context is 3512.
- A default may read a sibling field only if that field is declared earlier in the same class body, is `<final>` and has a default. Every other reference is 3502: a non-final field, a later field, an inherited field, the field itself, `Self.F`, a method (also 3582), or an `@editable` field even when `<final>`.
- The same rule holds for interface fields. A struct field's default cannot read sibling fields at all (3502).
- A default cannot construct an instance of its own class or of a subclass (3502).
- So no helper can assemble a default, an `<override>` default included. Presets that share a base repeat it in each class's default, or are built at run time. A shared module-level constant serves only for values a module-scope initializer can hold (`class<computes>` and struct values: `modules-access.md`).
- Workarounds: compute in a `block:` and `set` a `var` field; pass the value in through a constructor or factory function; or keep the field as `?t = false` and fill it on first use.

### Interfaces

- An interface body holds abstract methods, methods with a default implementation, and fields — `var` or not, with or without a default. It has no `block:` (3610) and cannot be instantiated (3502).
- An implementing class lists the interface among its parents and must `<override>` every abstract method (3591 if one is missing and the class is not abstract; 3523 if `<override>` is left off). It inherits default methods and fields.
- An interface field without a default becomes a required field of the class, unless the class overrides it with a default.
- The override rules above apply. In particular an implementation cannot have more effects than the interface declares: an unannotated `Cancel<override>()` cannot implement `Cancel()<transacts>`.
- An interface can extend other interfaces (`interface(a, b)`) but not a class (3599), and it cannot `<override>` a parent interface's member (3523). Only classes override.
- Naming the same interface twice in one parent list is 3592. Reaching it along two paths (a diamond) is fine: its fields exist once and each method is implemented once.
- Same-named members from different interfaces, or from the superclass and an interface, stay separate. Each abstract one needs its own qualified override, `(a:)Enable<override>()`; a single unqualified override is 3609.
- To use them, go through an interface-typed value or qualify: `X.(a:)Enable()`, `(a:)Power`. Unqualified, a method call is 3518 and a field read 3588. Same-named fields cannot be told apart in an archetype (qualified entries are 3552).
- An array literal of instances whose classes share two or more interfaces and no superclass is inferred as `[]any`, so using it as `[]i` is 3509. Give the elements the interface type first (`A:i = c{}`); joins are explained in `types.md`.

### Casting

- `t[X]` succeeds when X's runtime class is `t`, derives from it or implements it, and yields X typed as `t`. It is failable, so outside a failure context it is 3512.
- No `<castable>` is needed, and the static types need not be related: class to subclass, class to interface, interface to class and interface to interface all compile and are decided at run time.
- The target must be a class or interface: a struct, enum, `logic` or option target is 3552.
- The value must be class- or interface-typed: an `int`, a struct, `any`, or an option (unwrap it: `t[Opt?]`) is 3509.
- A parametric target such as `box(int)[X]` is not supported; cast to a non-parametric subclass (`int_box := class(box(int))`) instead.
- Upcasts need no syntax. The explicit form `base(X)` is total and compiles only when X is statically a subtype, so `derived(B)` is not a downcast (3509).

### Identity and equality

- Class instances can be compared with `=` and `<>` only when the class is `<unique>`, inherits from a `<unique>` class or implements a `<unique>` interface. Comparison is by identity: two instances with equal fields are different.
- Comparing instances of any other class is 3509, and such a class cannot be a map key (3509).
- A `<unique>` instance created by a field default is distinct for every containing object.
- Struct values are comparable when all their fields are, and compare field by field. Enum values are always comparable.

### Structs

- A struct has fields only: no methods (3603), no `var` fields (3607), no parent list (3595), no `block:` (3610). Put behaviour in functions or extension methods (`functions.md`).
- Fields are public. `<public>` may be written; any other access specifier on a struct field is 3594.
- A struct cannot contain itself, directly or through an array, option or tuple (3583). A class-typed field is fine.
- Construction uses archetypes exactly as for classes: required fields (3600), `let:` and `block:` entries, and `struct<concrete>` requiring every default (3519).
- A plain `struct` has the `<transacts>` construction effect like a class: building one in a `<computes>` function or at module scope is 3512. Declare `struct<computes>` for pure value types.
- Struct values are copied on assignment, argument passing and storage in containers; copies are independent.
- Fields of a plain struct cannot be `set` (3509): build a new value. For a `struct<computes>` held in a `var`, `set P.X = 1` is allowed and changes only that variable — also through a `var` class field or a `var` array element.
- A struct whose fields are all comparable can be compared and used as a map key.

### Enums

- `e := enum{A, B}` or the multi-line form. Values are always written `e.A`; a bare `A` is 3506. The type itself is not a value (3509).
- Enums are closed by default. `enum<open>` may gain enumerators after publishing (`persistence-evolution.md`). Writing both `<open>` and `<closed>` is 3604.
- A `case` over a closed enum that misses a value and has no `_` is 3512 outside a failure context. Covering every value and adding `_` is warning 2302. An open enum needs `_` even when every current value is covered (3512 outside a failure context). Full `case` rules: `control-flow.md`.
- Enum values support only `=` and `<>` and can be map keys. There is no ordering (`<` is 3509), no conversion to `int` (3509), no iteration over the type (3524) and no explicit numeric values (3546). Map to other data with a `case` function.
- An enumerator named like a module-level definition (yours or the library's: `enum{Wall, Floor}` collides with the built-in `Floor`), a built-in type or a specifier word (`public`, `final`, `int`, …) is 3532, for some words with 3514 as well. Qualify the declaration, `(e:)public`, and use it as `e.public`; this also admits keywords such as `(e:)for`. The same enumerator name in two different enums is fine; a duplicate within one enum is 3532.
- [BPVM] An enum is limited to 256 enumerators (3552 when the project is built).

### Member access

- Members are `<internal>` by default: usable anywhere in the defining module. `<public>`, `<protected>` (the class and its subclasses) and `<private>` (the class only) go on the member name; a use outside the allowed scope is 3593.
- `var<private> Coins<public>:int` separates write access (on `var`) from read access (on the name).
- On a class definition, an access specifier on the name sets where the type is visible and one on the macro sets who can construct it: `c<public> := class<internal>:` is a public type constructible only in its own module (3593 elsewhere).
- A field without a default must be at least as accessible as the constructor (3593), otherwise some callers could never build the class.
- Everything else — `<scoped>`, module-level rules, what a public definition may expose — is in `modules-access.md`.

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `foo<final> := class:` | 3596: type specifiers do not go on the name | `foo := class<final>:` |
| `Area()<override>:float = …` | 3596 and 3523: that slot is for effects | `Area<override>():float = …` |
| `Hp:int = 5` in a subclass that inherits `Hp` | 3532 | `Hp<override>:int = 5` |
| `F<override><public>():void` | 3650 | `F<override>():void` |
| `F<override>():void` over `F()<transacts>:void` | 3532 and 3523: the override adds effects | `F<override>()<transacts>:void` |
| `unit("Bob")` or `unit{Name = "Bob"}` | 3509 / 3552 | `unit{Name := "Bob"}` |
| `unit{}` when `Name` has no default | 3600 | Supply the field or give it a default |
| `Make()<computes>:unit = unit{}` | 3512: construction is `<transacts>` | `<transacts>` on the function, or `class<computes>` |
| `Origin:point = point{}` at module scope | 3512 | `struct<computes>` / `class<computes>`, or build it in a function |
| `B:int = A + 1` where `A` is an ordinary field | 3502 | Make `A` `<final>` with a default, or compute in `block:` |
| `Start:state = MakeState()` as a field default | 3582 | Pass it at construction: `game{Start := MakeState()}` |
| `block:` calling an unannotated function, `Sleep` or `Arr[0]` | 3512 | `<transacts>` helpers; `if (V := Arr[0])`; async work in a method |
| `MakeX<constructor>(…):x = x{…}` | 3542 | `MakeX<constructor>(…)<transacts> := x{…}` |
| Unannotated `MakeX<constructor>` called in a failure context | 3512 | Declare it `<transacts>` |
| `MakeBase<constructor>(N)` before field initializers | 3690 | Put the delegation last |
| `D := derived[B]` as a statement | 3512 | `if (D := derived[B]):` |
| `derived(B)` to downcast | 3509 | `derived[B]` |
| `if (A = B)` on ordinary class instances | 3509 | `class<unique>`, or compare a field |
| `self.Hp`, `this.Hp` | 3506 | `Hp` or `Self.Hp` |
| `super.F()` or `(super:)Other()` | 3506 / 3612 | `(super:)F()` inside the override of `F` |
| One `Enable<override>()` for two interfaces declaring `Enable` | 3609 | `(a:)Enable<override>()` and `(b:)Enable<override>()` |
| `set P.X = 1` on a plain struct | 3509 | `struct<computes>`, or `set P = point{X := 1, Y := P.Y}` |
| Method or `var` field in a struct | 3603 / 3607 | A function taking the struct; rebuild the value |
| `Reset(Count:int)` in a class that has a `Count` field | 3532 | Rename the parameter |
| `_ =>` arm on a fully covered closed enum | Warning 2302 | Drop the `_` arm |
| `dir.North < dir.South` or `int(D)` | 3509 | A `case` function returning the rank |

## Not available to creators

- Field accessors (`<getter(…)>`, `<setter(…)>` with `= external{}`): 3593.
- `<final_super_base>` and `<native>` on your own classes: 3593.
- Declaring `<converges>` on your own functions or classes (3565); see `effects.md`.
