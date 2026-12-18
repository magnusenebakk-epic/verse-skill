# Effects

Effect specifiers (`<computes>`, `<reads>`, `<transacts>`, `<decides>`, `<suspends>`, `<predicts>`), the default effect of an unannotated function, and what each context lets you call. Failure semantics and rollback: `failure.md`. Coroutines, `spawn`, events: `concurrency.md`. Construction and field defaults: `classes.md`.

## Mental model

An **effect** is something code may do beyond computing a value from its arguments. Verse tracks six independent families, and every function signature fixes one setting in each:

| Family | Effects | With no specifier | Specifiers |
|---|---|---|---|
| Heap | `reads`, `writes`, `allocates` | all three | `<computes>` (none), `<reads>`, `<writes>`, `<allocates>` (those written), `<transacts>` (all three) |
| Rollback | `no_rollback` | **present** | none of its own; **any heap specifier removes it** |
| Failure | `decides` | absent | `<decides>` adds it |
| Suspension | `suspends` | absent | `<suspends>` adds it |
| Prediction | `dictates` (needs server authority) | present | `<predicts>` removes it |
| Divergence | may not terminate | present | `<converges>`, which creators cannot write on a function body |

Three ideas predict nearly every effect error:

1. **Effects are declared, never inferred.** A function's effect set is what its signature says. `Double(X:int):int = X * 2` has the full default set although its body is pure.
2. **A call compiles when the callee's effects are a subset of what the context allows.** A function body allows the function's declared effects, so a caller must declare whatever its callees need: effects propagate up the call chain. Some constructs change the allowed set. A failure context (`if` condition, `for`/`first` header, `option{}`, …) adds `decides` and removes `no_rollback` and `suspends`; `spawn` accepts `suspends` and hides it.
3. **The default is the widest heap set plus `no_rollback`, not "no effects".** In C++, Python or Rust an unannotated function is the ordinary, callable-anywhere kind; in Verse it means "may do anything to the heap and cannot be undone". Verse implements failure by undoing work (`failure.md`), so code that cannot be undone is banned wherever an undo might be needed: every failure context and every body that promised to be undoable by writing a heap specifier. Writing `<computes>`, `<reads>` or `<transacts>` is how a function promises "everything I do can be rolled back".

Why track all this: failure-driven control flow needs speculative execution that can be reverted; `<suspends>` marks code that takes simulation time; `<predicts>` marks code the engine may also run speculatively on a client; and the effect set is part of a published function's contract (`persistence-evolution.md`).

## Core forms

The everyday heap levels, and `<decides>` paired with one of them:

```verse
inventory := class:
    Capacity:int = 20
    var Items:[]int = array{}

# Pure: parameters, immutable fields, arithmetic, comparisons.
ClampDamage(Raw:int, Cap:int)<computes>:int =
    if (Raw > Cap) then Cap else Raw

# Reads mutable state, changes nothing.
FreeSlots(Inv:inventory)<reads>:int =
    Inv.Capacity - Inv.Items.Length

# Mutates: any `set` needs <transacts>.
AddItem(Inv:inventory, Item:int)<transacts>:void =
    set Inv.Items += array{Item}

# Failable query: <decides> plus the heap specifier the body needs.
HasRoom(Inv:inventory)<decides><reads>:void =
    FreeSlots(Inv) > 0

# Failable mutation: if it fails, the caller sees no change.
TryAdd(Inv:inventory, Item:int)<decides><transacts>:void =
    AddItem(Inv, Item)
    Inv.Items.Length <= Inv.Capacity
```

An unannotated function is the place for calls that cannot be rolled back; it reaches annotated code freely:

```verse
loot_handler := class:
    Inv:inventory = inventory{}
    PickedUpEvent:event(int) = event(int){}

    # No specifier: may call anything that neither fails nor suspends, including no_rollback APIs.
    OnPickup(Item:int):void =
        if (TryAdd[Inv, Item]):           # failure context: rollback-capable callees only
            PickedUpEvent.Signal(Item)    # Signal has no specifier (no_rollback): fine in the branch
            Print("Picked up")
```

A transactional core plus an unannotated wrapper that signals. The core composes inside other `<decides><transacts>` code; the wrapper is the no_rollback frontier:

```verse
wallet := class:
    var Gold:int = 0
    SpentEvent:event(int) = event(int){}

    # Transactional core: composes inside other <decides><transacts> code and rolls back with it.
    Spend(Cost:int)<decides><transacts>:void =
        Gold >= Cost
        set Gold -= Cost

    # no_rollback frontier: runs the core in an `if`, then signals. Returns logic; it cannot be <decides>.
    TrySpend(Cost:int):logic =
        if (Spend[Cost]):
            SpentEvent.Signal(Cost)
            true
        else:
            false
```

Hoisting: a no_rollback call may not sit inside a condition, so call first and test the result:

```verse
Checkout(Buyer:wallet, Price:int):void =
    Paid := Buyer.TrySpend(Price)         # no_rollback call hoisted out of the condition
    if (Paid?):
        Print("Sold")
```

A coroutine carries `<suspends>` and nothing else; `spawn` hides it from the caller:

```verse
# A coroutine carries <suspends> and no heap specifier: Sleep and Await have none either.
DrainUpkeep(Owner:wallet, Ticks:int)<suspends>:void =
    for (Tick := 1..Ticks):
        Sleep(1.0)
        Paid := Owner.TrySpend(1)
        if (not Paid?):
            Print("Upkeep unpaid")

# spawn hides <suspends>: the caller needs no specifier.
StartUpkeep(Owner:wallet):void =
    spawn{DrainUpkeep(Owner, 10)}
```

Effects on a class apply to constructing it; a `<constructor>` function declares its own:

```verse
# class<computes>: constructible from <computes> code; all fields immutable.
damage_info := class<computes>:
    Amount:int = 0
    Critical:logic = false

MakeCrit<constructor>(Base:int)<computes> := damage_info:
    Amount := Base * 2
    Critical := true

CritFor(Base:int)<computes>:damage_info = MakeCrit(Base)
```

A function-typed parameter states the most a callback may do:

```verse
# The parameter type states the most a callback may do; pass anything with fewer effects.
CountMatching(Items:[]int, Pred(:int)<decides><computes>:void)<computes>:int =
    Matches := for (Item : Items, Pred[Item]) { Item }
    Matches.Length

IsRare(Item:int)<decides><computes>:void = Item >= 100
RareCount(Items:[]int)<computes>:int = CountMatching(Items, IsRare)
```

A `<predicts>` handler with the data it touches and its server-only part, subscribed from ordinary server-side code (`input_events`: `../apis/input.md`):

```verse
charge_blaster := class:
    MaxCharge<predicts>:int = 3           # immutable data needs the mark too
    var Charge<predicts>:int = 0
    var Overheated<predicts>:logic = false
    var ShotsFired:int = 0                # unmarked: server only

    NextCharge()<predicts><reads>:int =
        if (Charge < MaxCharge) then Charge + 1 else MaxCharge

    # Runs on the server, and may also run on a client ahead of it.
    OnFire(Player:player, Pressed:logic)<predicts><transacts>:void =
        set Charge = NextCharge()
        if (Charge = MaxCharge):
            set Overheated = true
        dictate:
            set ShotsFired += 1           # server only: unmarked fields, devices, spawning

    # Server-side setup, ordinary effects: subscribing is not <predicts>.
    Bind(Events:input_events(logic)):void =
        Events.TriggerActivationEvent.Subscribe(OnFire)
```

## Rules and edge cases

### Specifiers and how they combine

- Specifiers go after the parameter list and before `:type`: `F(X:int)<decides><transacts>:int`. Order is irrelevant.
- On the name (`F<computes>():int`) a specifier is 3596; after the return type (`F():int<computes>`) it is syntax error 3101.
- `<computes>`, `<reads>`, `<writes>`, `<allocates>` are additive: the function gets exactly the heap effects written. `<computes><reads>` equals `<reads>`; `<reads><writes><allocates>` equals `<transacts>`.
- `<transacts>` is exclusive: with `<computes>`, `<reads>`, `<writes>` or `<allocates>` it is 3565 "Effect attribute … cannot be combined with …".
- Repeating a specifier is 3565 "Redundant effect attribute". Both are errors, never warnings.
- `<suspends>` with `<decides>` is 3656 on any function or function type.
- Heap effect sets are ordered by inclusion, `<computes>` at the bottom and `<transacts>` at the top. A function is usable where another is expected when it has no effect the expected one lacks, across all families. `<writes>` is not above `<reads>`; they are independent.

### The default effect and the pairing rules

**An unannotated function has `reads` + `writes` + `allocates` + `no_rollback`.** `<decides>`, `<suspends>` and `<predicts>` change other families only, so `F()<decides>:t`, `F()<suspends>:t` and `F()<predicts>:t` are still `no_rollback`. Only a heap specifier removes it.

The same default applies to methods, extension methods, `<constructor>` functions, bodiless interface and abstract methods, native engine functions in the digests, and function types (`type{_(:int):void}`, `int->void`).

Where each non-failing, non-suspending callee may be called (✗ is error 3512):

| Callee | Unannotated body | `<transacts>` body | `<reads>` body | `<computes>` body | Failure context in an unannotated or `<transacts>` function |
|---|---|---|---|---|---|
| `F():t` | ✓ | ✗ | ✗ | ✗ | ✗ |
| `F()<computes>:t` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `F()<reads>:t` | ✓ | ✓ | ✓ | ✗ | ✓ |
| `F()<transacts>:t`, `<writes>`, `<allocates>` | ✓ | ✓ | ✗ | ✗ | ✓ |

- "Failure context" means an `if` condition, a `for` or `first` header, `option{}`, `logic{}`, the operand of `not`, the left operand of `or`, and any argument or index expression nested in one. It allows `decides` plus the enclosing function's heap effects, and never `no_rollback` or `suspends`. In a `<computes>` function it accepts only `<computes>` callees.
- `then`/`else` branches and `for` bodies are not failure contexts: they allow exactly what the function body allows.
- A `<transacts>`, `<reads>` or `<computes>` body rejects every `no_rollback` callee, with or without `<decides>` or `<suspends>` on the caller. The message reads "…has the 'no_rollback' effect, which is not allowed by its context", or lists `transacts no_rollback` when the caller is `<computes>`.
- **Bare `F()<decides>:t` is useless.** It may be called only from another bare-`<decides>` body. Every construct that could handle its failure (`if`, `for`, `option{}`, `logic{}`, `not`, `or`) and every `<decides><transacts>`/`<decides><computes>` body rejects it with 3512.
- `F()<decides><computes>:t` is callable in any failure context or `<decides>` body. `<decides><reads>` needs an enclosing function with `reads` (no heap specifier, `<reads>` or `<transacts>`); `<decides><transacts>` needs one with no heap specifier or `<transacts>`.
- Bare `F()<suspends>:t` is callable only from a bare `<suspends>` body or as the operand of `spawn`. `<suspends><transacts>` and `<suspends><computes>` bodies reject it (3512, no_rollback). No `<suspends>` call is allowed in a failure context.
- A bare `<suspends>` or bare `<decides>` body may call unannotated functions; an unannotated body may call every non-failing, non-suspending function.

**The pairing rules:**

1. **Every `<decides>` function also carries `<computes>`, `<reads>` or `<transacts>`.**
2. **Every function called from a `<computes>`/`<reads>`/`<transacts>` body or from any failure context carries a heap specifier**, even if it never fails. This includes helpers a `for` iterates over.
3. **A coroutine is `<suspends>` with no heap specifier.** Every `<suspends>` API in the 44.10 digests (`Sleep`, `Await`, …) has no heap specifier, so `<suspends><transacts>` code cannot call any of them.
4. **A function that calls something `no_rollback` stays unannotated.** It cannot take a heap specifier, so by rule 1 it cannot be `<decides>`; it reports its outcome as `logic` or `?t`.

### Choosing a specifier from the body

| The body… | Needs |
|---|---|
| uses parameters, immutable fields, literals, arithmetic, comparisons, indexing, comprehensions, recursion, `struct<computes>`/`class<computes>` construction | `<computes>` |
| reads a `var` (field or local); calls a `<reads>` API such as `Sqrt`, `Sin`, `Pow`, `Lerp`, `Floor[]`, `Round[]`, `Localize`, `ToString(:float)` (which `"{MyFloat}"` uses) | `<reads>` |
| declares a local `var` | `allocates` |
| uses `set` on anything | all three: `<transacts>` |
| constructs a class or struct declared without an effect | `<transacts>` |
| calls `Print`, `GetRandomInt`, `Subscribe`, or other `<transacts>` APIs | `<transacts>` |
| contains an unhandled failable expression | add `<decides>` |
| calls a `<suspends>` function | `<suspends>`, no heap specifier |
| calls an unannotated function, `Signal`, `spawn`, `branch`, a parameterized `<localizes>` function | no heap specifier |

- **A local `var` rules out `<computes>`.** `<computes>` means no heap effects at all, and a function's own mutable locals count: `var Acc:int = 0` is `allocates`, reading `Acc` is `reads`, and `set` needs all three. An accumulator loop in a `<computes>` function fails with three 3512 errors.
- To stay `<computes>`, use recursion or a `for` comprehension; otherwise write `<transacts>`.
- `set` needs `reads`, `writes` and `allocates` together. `<writes>` alone, `<reads><writes>` and `<allocates><writes>` all reject it (3512), so `<writes>` has no practical use by itself.
- `<allocates>` alone fits a factory for a `class<allocates>` or `class<unique><allocates>`.
- Reading an immutable field is `<computes>`; reading a `var` field is `reads` (3512 "This mutable data read has the 'reads' effect").
- A failable expression in a function without `<decides>` is 3512 "…can fail, but `F` does not have the `<decides>` effect". See `failure.md`.

### What carries no_rollback

- Every function, method, `<constructor>` function and function-typed value declared without a heap specifier.
- Engine APIs with no specifier in the digest: the Scene Graph lifecycle methods (`OnAddedToScene`, `OnBeginSimulation`, `OnSimulate`, `OnEndSimulation`, `OnRemovingFromScene`, `OnReceive`), `Signal` on events, mutators such as `AddEntities`, `AddComponents` and `RemoveFromParent`, and every `<suspends>` API.
- `spawn{…}` and `branch{…}` expressions: 3512 "This 'spawn' macro has the 'no_rollback' effect" inside a `<transacts>` body or a failure context.
- A parameterized `<localizes>` function always has the default effects; specifiers written on it are dropped. It is 3512 from `<computes>`/`<transacts>` code and from failure contexts.
- "no_rollback" restricts where code may be called. It does not switch off rollback inside the function: an `if` condition in an unannotated function is still a transaction, and heap changes made by a failed condition are undone.
- An override may not add effects, so lifecycle overrides cannot be `<decides>`, and only `OnSimulate` is `<suspends>`. Leave the others unannotated: narrowing one to `<transacts>` compiles, but then the required `(super:)` call is 3512.

### Rollback contexts: the mirror rule

- Failure contexts are rollback contexts, so a no_rollback function cannot be called there even when it never fails and you only test its result. `if (Buyer.TrySpend(5)?)` is 3512.
- Fix on the caller side: hoist. `Paid := Buyer.TrySpend(5)`, then `if (Paid?)`.
- `for (O : Ownables())` is 3512 when `Ownables` is unannotated. Hoist (`All := Ownables()`, then `for (O : All)`) or give `Ownables` a heap specifier.
- Fix on the callee side: split a transactional core (`Spend[]`, `<decides><transacts>`) from the unannotated wrapper that signals afterwards.
- The body of a `<decides><transacts>` function is a rollback context throughout, including its `then` branches and `for` bodies.
- A class `block` clause runs with the class's constructor effects. In a class declared without an effect it may call `<transacts>` functions and rejects unannotated ones (3512).

### Constructs that hide effects

| Construct | Hides | Result |
|---|---|---|
| `if (E)`, a `for` filter, `E or D`, `not E` | `decides` of `E` | branches, filters, or supplies a default |
| `option{E}` | `decides` | `?t` |
| `logic{E}` | `decides` | `logic` |
| `spawn{F()}` | `suspends` | `task(t)`; the caller needs no `<suspends>` |

- `sync`, `race`, `rush` and `branch` hide nothing: outside a `<suspends>` function they are 3512 "…has the 'suspends' effect".
- `defer` allows neither `suspends` nor failure in its body (3512). A `loop` body is not a failure context (3512 for a failable expression).
- To fail and then suspend, hide the failure first: `Found := option{Lookup[Key]}`, then `Sleep(…)`, then `if (V := Found?)`.
- A `<suspends>` call inside a condition is 3512 (`suspends`, `no_rollback`). Hoist it: `R := AwaitChoice()`, then `if (V := R?)`.

### Classes, structs and constructors

- An effect specifier on `class`, `struct` or `interface` is the effect of constructing an instance. Without one, construction is `transacts`: allowed in unannotated and `<transacts>` code and in failure contexts, 3512 in `<computes>`, `<reads>` and `<allocates>` code. This holds for a plain `struct` too. What `class<computes>` forbids in return: `classes.md`.
- A `<constructor>` function follows the function rules: unannotated it is no_rollback (3512 when called from `<transacts>` code). Write `<transacts>` or `<computes>` on it, and pair `<decides>` as for any function.
- Field defaults and module-level definitions cannot call your functions, whatever their effects: 3582 "Divergent calls…" (`classes.md`).
- A module-level definition cannot construct a class or struct declared without an effect: `Config:config = config{}` is 3512. Declare the type `<computes>`.

### Overrides and interfaces

- An override or interface implementation may have fewer effects than the declaration it overrides, never more. `<transacts>` → `<computes>`, dropping `<decides>`, dropping `<suspends>`, and adding `<predicts>` all compile.
- Adding an effect makes the override stop matching its parent: 3532 plus 3523 "has an `<override>` attribute, but could not find a parent function to override", and 3591 when the parent is abstract. Cases: unannotated over `<transacts>` (adds no_rollback), `<reads>` over `<computes>`, `<decides>` or `<suspends>` over a parent without it.
- Consequence: an interface method declared `<transacts>`, such as `cancelable.Cancel`, cannot be implemented by a method that signals an event.

### Function types

- A function type states the most its values may do; without specifiers it has the default effects, so a `type{_():void}` value cannot be called from `<transacts>` code or a failure context (3512). Which functions fit which type: `functions.md`.
- `Subscribe(Callback:type{_(:t):void})` therefore accepts unannotated, `<computes>`, `<reads>`, `<transacts>` and `<predicts>` handlers, and rejects `<decides>` and `<suspends>` ones (3509).

### `<converges>`, `<varies>`, `no_rollback`

- `<converges>` on a function with a body is 3565 "The 'converges' effect is only allowed on native functions"; on a class it is 3565 as well. In the digests it marks native functions that field defaults are allowed to call.
- It is accepted on a bodiless abstract method and inside `type{…}`, but no creator function can then implement or convert to it (3532/3523, 3509).
- `<varies>` is 3565 "The `<varies>` effect has been removed. It can be replaced with `<reads><allocates>`."
- `no_rollback` has no specifier: `<no_rollback>` is 3506, as is `<dictates>`. It exists only inside the default, so source code can remove it (write a heap specifier) and never request it. The Verse book lists it as an internal effect to be deprecated; design around which calls must be undoable, not around a function "being no_rollback".

### `<predicts>`

- **Meaning.** Verse gameplay is server-authoritative, and by default every function requires that authority (`dictates`). `<predicts>` drops the requirement: the function still runs on the server, and when it is subscribed to an input event or a component tick the engine also runs it on clients, ahead of the server's result, and then brings the client in line with the server. Supported events, what a client can affect, limits and a full component: `../apis/client-prediction.md`.
- It is not "client-only", and calling a `<predicts>` function on the server does not invoke it on clients.
- **Where it goes.** In the effect list of a function, method, extension method, or bodiless interface/abstract method; on a class or interface field or struct member (`X<predicts>:t`, `var X<predicts>:t`, also on an `@editable` field); on a struct definition (`struct<computes><predicts>`).
- **A `<predicts>` body may** use its parameters and locals (including local `var`, `set` and local strings), literals, operators, indexing, `if`/`for`/`case`/`loop`, `option{}`; call `<predicts>` methods and module-level `<predicts>` functions; read `<predicts>` fields and module-level constants; `set` a `var` field marked `<predicts>`; construct a `struct<predicts>`.
- **It may not** (each is 3512; call and data errors name `'dictates'` or `'transacts'`):
  - call a function without `<predicts>`, even a `<computes>` one, a method of its own class, or a function-typed value whose type lacks it;
  - read a field that is not marked, immutable fields included, also through a `<predicts>` reference (`A.Y` needs `Y` marked);
  - write an unmarked `var`, with `=` or a compound operator;
  - read or write a module-scoped `var`;
  - construct any class, or a struct not declared `<predicts>`;
  - use `spawn`.
- **`dictate` does those things on the server.** `dictate:` (or `dictate { … }`) is a block that runs only on the server and does nothing on a client. Inside it the list above does not apply: the block may call functions that are not `<predicts>`, read and write unmarked fields and module-scoped `var`s, construct classes, and `spawn`.
  - Its type is `void`, so it hands nothing back: `X:int = dictate { 3 }` is 3509.
  - Do not `set` a local inside it. That compiles, and client and server then compute different results (Epic docs). Keep the shared math outside the block and only the server-only action inside.
  - It lifts the prediction rule only; the function's other effects still apply inside it. In a `<predicts><transacts>` function the block may call `<transacts>` code and still rejects an unannotated function (3512), so a handler whose `dictate` block calls unannotated code, such as a device function, is bare `<predicts>`.
- **Other code is unrestricted**: unannotated and `<transacts>` code calls `<predicts>` functions and reads and writes `<predicts>` fields as usual.
- **Function types and overrides.** A `<predicts>` function fits a function type without it, which is how a `<predicts>` handler is passed to `Subscribe`; the reverse is 3509. An override may add `<predicts>`; an override that drops it is 3532/3523.
- **Combining.** `<predicts>` changes only the prediction family. Bare `F()<predicts>:t` is still no_rollback: 3512 from `<transacts>` code and failure contexts. Write `<predicts><transacts>`, `<predicts><reads>`, `<predicts><computes>`, and pair `<decides>` as usual. `<predicts><suspends>` compiles, and a `<suspends>` call compiles inside a `dictate` block; outside `dictate`, no `<suspends>` API in the 44.10 digests (`Sleep`, `Await`) carries `<predicts>`.
- **Field types.** Accepted: `int`, `float`, `logic`, enums, class and struct types, and `?` of those. Rejected with 3502 "`<predicts>` data members of type … are not supported yet": `string`, `char`, `rational`, arrays, maps, tuples, `weak_map`, function types, `subtype(…)` values, a type parameter of the enclosing class.
- **Generic code.** On 44.10 (`CL-61568780`), `<predicts>` is a compile error (3502) on your own parametric function, on a parametric struct/type, and on a field, method, or override of a parametric class or interface (even a field whose type is `int`). Calling the engine's generic `<predicts>` functions, such as `GetComponent[…]` and `FindDescendantComponents(…)`, is unaffected.
- **Other rejections.** `<predicts>` on a local or a module-level definition: 3604. On a class or interface definition: 3565 "only allowed on structs". On a function's name: 3596. Repeated: 3565. Restated on an overriding field: 3523 (it is inherited).
- **Struct members.** A member of a struct held in a `<predicts>` `var` is assigned like any field when the member is marked: `set S.Count = V` and `set S.Count += 1` both compile. With an unmarked member both are 3512.
- **Reading it on engine APIs.** On a function it means "callable from `<predicts>` code"; on a field or event, "readable from `<predicts>` code". Nothing changes for ordinary callers.
- **What is marked in the 44.10 digests** (build `CL-61568780`). Calling or reading anything in the right-hand column from predicted code outside `dictate` is 3512:

| Need | `<predicts>` | Not `<predicts>` |
|---|---|---|
| Math, text, logging | `Print(string\|message)`, `log.Print(string)` (`<computes><predicts>`), `ToDiagnostic`, `Err`, `Join` on strings, `Easing.Linear`, math and string helpers, `/Verse.org/SpatialMath` (all except `ToString` on `rotation`/`transform`), `color`/`color_alpha` fields, `/UnrealEngine.com/Temporary/UI` `vector2`/`vector2i` + ops | `Print(diagnostic)`, `log.Print(diagnostic)`/`PrintCallStack`, `Join` on messages, `GetRandomInt`, `GetRandomFloat`, `Shuffle`, the array helpers (`Find`, `Slice`, …) |
| Time | none | `Sleep`, `GetSimulationElapsedTime`, `GetSecondsSinceEpoch` |
| Components and hierarchy | `component.Entity`, `GetComponent[]`, `GetComponents`, `IsInScene[]`, `FindDescendantComponents`, `FindAncestorComponents` | `GetParent[]`, `GetEntities`, `GetSimulationEntity[]`, `FindDescendantEntities`, `FindAncestorEntities`, the `…WithTag` queries |
| Transforms | `GetGlobalTransform`, `SetGlobalTransform` | `GetLocalTransform`, `SetLocalTransform`, `keyframed_movement_component` |
| Spawning and removing | none | `AddEntities`, `AddComponents`, `RemoveFromParent`, `RemoveFromEntity` |
| View and aim | none | `GetFortCharacter[]`, `GetGlobalViewTransform`, `GetViewLocation`, `GetViewRotation`, `DeprojectViewportToWorld`, `ProjectWorldToViewport[]` |
| Collision | none | every `FindSweepHits` and `FindOverlapHits` overload, `overlap_hit.TargetComponent`, `sweep_hit.TargetComponent`/`ContactPosition`, `collision_volume`/`collision_element`/`collision_sphere`, mesh `EntityEnteredEvent`/`EntityExitedEvent` |
| Sound, VFX, visibility | `Play`/`Stop` on `sound_component` and `particle_system_component` | `vfx_spawner_device.Restart`, `mesh_component.Visible`, `Enable`/`Disable`, `SetPresentableToPlayers` |
| Devices and characters | none | everything in the Fortnite digest: every device function and event (`@predicts_compatible` on `creative_device` does not mark its methods `<predicts>`), every `fort_character` function |
| Events and input | the five `input_events` fields (readable only) | `Subscribe`, `Await`, `Signal`, `GetPlayerInput[]`, `GetInputEvents`, `TickEvents` |

- `Play` and `Stop` are bare `<predicts>`, so they are no_rollback: a `<predicts><transacts>` function cannot call them (3512). Declare the caller `<predicts>` alone. `GetGlobalTransform`, `SetGlobalTransform`, `FindDescendantComponents`, `FindAncestorComponents` and `Print` are `<transacts><predicts>` and fit either.
- `GetParent[]` is not marked: walk up the hierarchy with `FindAncestorComponents`.
- `Subscribe` and `TickEvents` are not marked, so subscribing happens in ordinary server code. The handler passed to `Subscribe` is what carries `<predicts>`.
- Write every predicted function to be correct when only the server runs it and harmless when a client runs it more than once: the digest's notes on `GetGlobalTransform` mention resimulation, and a client run is never guaranteed (`../apis/client-prediction.md`).

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `Helper():void = …` called from a `<transacts>` or `<decides><transacts>` body | 3512 "…has the 'no_rollback' effect" | `Helper()<transacts>:void` (or `<computes>`/`<reads>`) |
| `Check(X:int)<decides>:void = X > 0`, then `if (Check[X])` | 3512, bare `<decides>` is no_rollback | `Check(X:int)<decides><computes>:void` |
| `if (Buyer.TrySpend(5)?)` where `TrySpend` signals | 3512 | `Paid := Buyer.TrySpend(5)`, then `if (Paid?)` |
| `for (O : Ownables())` with unannotated `Ownables` | 3512 | `Ownables()<reads>:[]t`, or hoist into a local |
| `Spend()<decides><transacts>` that calls `Event.Signal(…)` | 3512 | transactional `Spend[]` plus unannotated `TrySpend():logic` that signals |
| `Sum(A:[]int)<computes>:int` with `var Acc` and `set Acc += X` | 3512 ×3 (the `var`, the `set`, the read) | `<transacts>`, or recursion / a comprehension |
| `Calc(X:int)<computes>:int` with a debug `Print(…)` | 3512 "…has the 'transacts' effect" | remove the `Print`, or widen to `<transacts>` |
| `F(C:c)<writes>:void = set C.V = 1` | 3512 "This assignment has the 'transacts' effect" | `<transacts>` |
| `F()<computes>:c = c{}` for a class or struct without an effect | 3512 "…constructs a class that has the 'transacts' effect" | `class<computes>` / `struct<computes>`, or `<transacts>` on `F` |
| `Tick()<suspends><transacts>:void = Sleep(1.0)` | 3512 no_rollback | `Tick()<suspends>:void` |
| `Load()<suspends><decides>:t` | 3656 | `<suspends>` returning `?t`, with `option{…}` inside |
| `if (V := AwaitChoice()?)` in a coroutine | 3512 (`suspends`, `no_rollback`) | `R := AwaitChoice()`, then `if (V := R?)` |
| `G()<transacts>:void = spawn{Work()}` | 3512 "This 'spawn' macro has the 'no_rollback' effect" | spawn from an unannotated function |
| `F()<transacts><reads>:t`, `F()<transacts><transacts>:t` | 3565 | one specifier |
| `F()<converges>:int = 0` | 3565 | `<computes>` |
| `OnBeginSimulation<override>()<decides><transacts>:void` | 3532, 3523 | keep the override unannotated; do failable work in an `if` |
| `Cancel<override>():void` for an interface's `Cancel()<transacts>:void` | 3532, 3523, 3591 | `Cancel<override>()<transacts>:void` |
| `Callback:type{_():void}` invoked from `<transacts>` code | 3512 | `Callback:type{_()<transacts>:void}` |
| `MakeC<constructor>(N:int) := c:` called from `<transacts>` code | 3512 | `MakeC<constructor>(N:int)<transacts> := c:` |
| `V:int = Compute()` as a field default | 3582 | a literal, or initialize in a factory function |
| `OnInput()<predicts>:void` calling `Helper()<computes>:int` | 3512 "…has the 'dictates' effect" | mark `Helper` `<predicts>` too |
| `<predicts>` method reading `MaxCharge:float` | 3512 "This data read has the 'dictates' effect" | `MaxCharge<predicts>:float` |
| `Hits<predicts>:[]int` | 3502 | `int`/`float`/`logic`/enum/struct/class fields |
| `OnInput()<predicts>:void` called from `<transacts>` code | 3512 no_rollback | `OnInput()<predicts><transacts>:void` |
| `OnInput()<predicts><transacts>:void` calling `Play()` on a sound or particle component | 3512 no_rollback: `Play` is bare `<predicts>` | `OnInput()<predicts>:void` |
| `<predicts>` handler calling `GetFortCharacter[]`, `FindSweepHits`, `AddEntities` or a device function | 3512 naming `'transacts'` or `'dictates'`: the API is not `<predicts>` | put the call in a `dictate:` block: it then runs on the server only |
| `OnInput()<predicts><transacts>:void` with `dictate: Granter.GrantItem(Player)` | 3512 no_rollback: `dictate` does not lift the function's other effects | `OnInput()<predicts>:void` |
| `var Speed:float = 500.0`, then `dictate { set Speed = 900.0 }` | compiles; the client skips the block, so client and server disagree | compute `Speed` outside the block; keep only server-only actions inside |
| `Loop()<predicts><suspends>:void` calling `Sleep` to tick on a client | 3512: `Sleep` is not `<predicts>` on 44.10 | a `<predicts>` handler subscribed to `TickEvents.PrePhysics` (`../apis/client-prediction.md`) |

## Not available to creators

- `<converges>` on your own function bodies and classes: native code only.
- `<varies>`: removed from the language.
- `<no_rollback>` and `<dictates>`: fundamental effects without a specifier.
- `<predicts>` on class and interface definitions (3565), and the `@predicts_compatible` and `@predicts_extern` attributes seen on engine types in the digest (3593).
