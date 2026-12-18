# Control flow

`if`, `for`, `loop`/`break`, `case`, `first`, `block`, `defer`, `return` and `profile`. Failure semantics (`[]` vs `()`, rollback, `option{}`, `or`) are in `failure.md`; `sync`/`race`/`rush`/`branch`/`spawn` are in `concurrency.md`; block syntax (`.`, `:` + newline, `{}`) is in `syntax.md`.

## Mental model

Verse has no statements. `if`, `for`, `case`, `block`, `first` and `loop` are expressions, and a function's result is its last expression. The idiomatic shape is therefore "the construct is the value" (bind an `if`, end a function with a `for`), not "declare a variable and assign it in every branch".

Decisions are made by success or failure, not by booleans. The condition of an `if` and the header of a `for` or `first` are failure contexts: their clauses run in order, and when one fails, everything that attempt changed is rolled back and that path is dropped. `if` goes to `else`, `for` skips the iteration, `first` tries the next candidate. Three consequences:

- A condition that cannot fail decides nothing, so it is rejected (3513). A `logic` value is data; query it with `?`.
- Only code that can be rolled back may run there. A call to a function without effect specifiers, or to a `<suspends>` function, inside a condition or header is 3512. Compute first, test afterwards.
- A name bound in a condition exists only where the condition succeeded: in later clauses and in the success body, never in `else`.

Header and body are different places. The header of a `for` or `first` filters; the body is ordinary code. A failing expression in a body is not a skip. It fails the whole `for`, which is legal only when the `for` itself sits in a failure context. The bodies of `loop` and `defer` never allow failure.

There are exactly three ways to leave early: `return` (leaves the function), `break` (leaves the innermost `loop`, and nothing else) and failure. There is no `continue`, no `while`, and no `break` out of a `for`. A jump may not leave a failure context (`return`: 3535, `break`: 3658), because that context must end in either commit or rollback. So a search with early exit is `first`, skipping an element is a filter, and iteration that carries state to an exit point is `loop` plus a `var`.

Every block and header opens a scope: nothing bound inside is visible after it, and no name may duplicate one that is already visible (`mutability.md`). Evaluation order is always textual, left to right and top to bottom.

## Core forms

`if`: the multi-line form puts one clause per line; every clause must succeed, and names bound in the condition are visible in `then` only.

```verse
weapon := class:
    Damage:int = 10
    var Ammo:int = 0

slot := class:
    Equipped:?weapon = false

FireSlot(Slots:[]slot, Index:int)<transacts>:int =
    if:
        Slot := Slots[Index]         # fails when Index is out of range
        Weapon := Slot.Equipped?     # fails when the slot is empty
        Weapon.Ammo > 0
    then:
        set Weapon.Ammo -= 1
        Weapon.Damage
    else:
        0                            # Slot and Weapon do not exist here
```

`if` with a parenthesized condition: an `else if` chain, and the two inline forms used as values.

```verse
Medal(Score:int):string =
    if (Score >= 90):
        "gold"
    else if (Score >= 50):
        "silver"
    else:
        "bronze"

Clamp01(X:float):float = if (X < 0.0) then 0.0 else if (X > 1.0) then 1.0 else X

Status(Health:int):string = if (Health > 50). "Healthy" else. "Wounded"
```

`for`: a collection source uses `:`, a range source uses `:=`; the value is the array of body values.

```verse
Doubled(Scores:[]int):[]int =
    for (Score : Scores):                         # array elements, in order
        Score * 2

Squares(Count:int):[]int =
    for (I := 0..Count - 1):                      # int range, both ends inclusive
        I * I

Podium(Names:[]string):[]tuple(int, string) =
    for (Rank -> Name : Names, Rank < 3):         # index binder, then a filter
        (Rank + 1, Name)

RichPlayers(Gold:[string]int, Threshold:int):[]string =
    for (Name -> Amount : Gold, Amount >= Threshold):   # map: key -> value, insertion order
        Name
```

`for:` / `do:` with several sources: later sources nest inside earlier ones and the result is flat (a flat-map). Prefer this form once a header has more than two clauses; `if:` / `then:` likewise.

```verse
chest := struct:
    Items:[]string = array{}
    Locked:logic = false

LootNames(Chests:[]chest):[]string =
    for:
        Chest : Chests
        not Chest.Locked?        # filter: skips the whole chest
        Item : Chest.Items       # inner source, may use Chest
        Item.Length > 0          # filter: skips this item
    do:
        Item
```

`loop` repeats until `break` or `return`; in a `<suspends>` function it may instead run forever, yielding at each suspending call.

```verse
HitsToBreak(Shield:int, Damage:int):int =
    var Remaining:int = Shield
    var Hits:int = 0
    loop:
        if (Remaining <= 0 or Damage <= 0):
            break
        set Remaining -= Damage
        set Hits += 1
    Hits

round_clock := class:
    var Seconds:int = 0

RunClock(Clock:round_clock)<suspends>:void =
    loop:
        Sleep(1.0)
        set Clock.Seconds += 1
```

`case` selects an arm by comparing one value against literals or enumerators.

```verse
rarity := enum:
    Common
    Rare
    Epic

SellPrice(Rarity:rarity):int =
    case (Rarity):                  # closed enum, every enumerator listed: no `_` arm
        rarity.Common => 10
        rarity.Rare => 50
        rarity.Epic => 250

AmmoFor(Weapon:string):int =
    case (Weapon):
        "bow" => 30
        "rifle" => 120
        _ => 0                      # required: strings cannot be listed exhaustively
```

`first` has the header of a `for` but evaluates the body once, for the first iteration that passes every clause, and fails when there is none.

```verse
FirstAffordable(Prices:[]int, Budget:int)<decides><transacts>:int =
    first (Index -> Price : Prices, Price <= Budget):
        Index

FirstAffordableOr(Prices:[]int, Budget:int, Default:int):int =
    first (Index -> Price : Prices, Price <= Budget) { Index } or Default

FirstOver(Values:generator(int), Threshold:int)<decides><transacts>:int =
    first (Value : Values, Value > Threshold) { Value }

AnyValue(Values:generator(int))<decides><transacts>:int =
    first{Value : Values}           # brace-only form: the first element
```

`defer`, `block` and `profile` in one function: cleanup on every exit, a scoped sub-computation, and a timed region.

```verse
trial := class:
    var Running:logic = false

RunTrial(Trial:trial, Rolls:[]int)<transacts>:int =
    set Trial.Running = true
    defer:
        set Trial.Running = false       # runs on fall-through and on `return`
    if (Rolls.Length = 0):
        return 0
    Total := block:                     # Sum is not visible after the block
        var Sum:int = 0
        for (Roll : Rolls). set Sum += Roll
        Sum
    profile("Trial scoring"):           # logs the elapsed time; its value is the body's value
        Total * Rolls.Length
```

### Idioms

Map and filter with the `for` itself; keep an accumulator `var` only for bodies that are not one value per iteration.

```verse
fighter := class:
    Name:string = ""
    var Health:int = 100

# Not: var Names:[]string = array{}, then `set Names += array{...}` inside an `if` inside the `for`.
AliveNames(Fighters:[]fighter):[]string =
    for (Fighter : Fighters, Fighter.Health > 0):
        Fighter.Name
```

Search with `first` in place of a loop that returns early; decide what "not found" means at the call site.

```verse
fighter := class:
    Name:string = ""
    var Health:int = 100

FindFighter(Fighters:[]fighter, Name:string)<decides><transacts>:fighter =
    first (Fighter : Fighters, Fighter.Name = Name):
        Fighter

HealthOf(Fighters:[]fighter, Name:string):int =
    if (Fighter := FindFighter[Fighters, Name]) then Fighter.Health else 0
```

`loop` with `var`s when iteration must stop on accumulated state; this is also the shape that replaces `while`. The `if` both tests and guards the failable index.

```verse
TakeWhileAffordable(Prices:[]int, Budget:int):[]int =
    var Taken:[]int = array{}
    var Spent:int = 0
    var Index:int = 0
    loop:
        if (Price := Prices[Index], Spent + Price <= Budget):
            set Taken += array{Price}
            set Spent += Price
            set Index += 1
        else:
            break                       # end of array, or over budget
    Taken
```

In place of `continue`, filter in the header or wrap the rest of the body in `if`; in place of a descending range, iterate ascending and mirror the index.

```verse
fighter := class:
    Name:string = ""
    var Health:int = 100

HealWounded(Fighters:[]fighter)<transacts>:void =
    for (Fighter : Fighters, Fighter.Health > 0):      # dead fighters are skipped
        if (Fighter.Health < 100):
            set Fighter.Health += 10

Reversed(Items:[]int):[]int =
    for (I := 0..Items.Length - 1, Item := Items[Items.Length - 1 - I]):
        Item
```

Filter to skip bad elements; put the failable call in the body when every element must succeed.

```verse
ParseDigit(Text:string)<decides><transacts>:int =
    case (Text):
        "0" => 0
        "1" => 1

ParseValid(Texts:[]string):[]int =                       # unknown texts are dropped
    for (Text : Texts, Digit := ParseDigit[Text]):
        Digit

ParseAll(Texts:[]string)<decides><transacts>:[]int =     # one unknown text fails the call
    for (Text : Texts):
        ParseDigit[Text]
```

## Rules and edge cases

### `if`

- Forms: `if (C): … else: …`, `if (C) { … } else { … }`, `if (C) then A else B`, `if (C). A else. B`, and `if:` / `then:` / `else:`. A bare expression after the parentheses needs `then`: `if (C) A else B` is a parse error (3100).
- Clauses are separated by `,` or `;` inside parentheses and by newlines under `if:`. They run in order and all must succeed; when one fails, every effect made in the condition is rolled back (`failure.md`).
- The condition must contain an expression that can fail, else 3513. Rejected: a `logic` value without `?`, `logic{…}`, arithmetic, a lone definition `X := F()`, an empty `()`, and a `for` whose body cannot fail.
- A call in the condition to a function without effect specifiers, or to a `<suspends>` function, is 3512. Bind the result before the `if`, or declare the function `<computes>`, `<reads>` or `<transacts>` (`effects.md`).
- Names bound in the condition are visible in later clauses and in `then`; in `else` or after the `if` they are 3506. An `else if` condition binds for its own branch. Sibling `if`s may reuse a name; reusing one visible from an enclosing scope is 3532.
- With `else`, the value is the taken branch's value, typed as the nearest common supertype of the branches (`int` and `string` give `comparable`; unrelated types give `any`). Without a final `else` the type is `void`: 3509 as an initializer, 3510 as a function result.
- A bare `false` branch counts as `logic` unless an option type is expected at the `if`: `Found := if (C?) then option{X} else false` is typed `comparable` (`any` when `X` is not comparable), so `Found?` is 3509 and returning `Found` as `?t` is 3510. State the type where the `if` is written: `Found:?t = if …`, the function's declared result, a parameter, a `set` target or a field.
- A branch may be empty: `if (TryStep[]) {} else { OnFail() }`.
- The result of `if`, `case`, `block` or `profile` is a value, not a variable: `set (if (C?) then A else B) = V` is 3509.

### `for`

- Header clauses are sources, definitions and filters, separated by `,` or `;`, or by newlines under `for:` with the body under `do:`. Each clause sees the names bound by earlier ones.
- `X : Source` iterates an array, a map (its values), a string (its `char`s) or a `generator(t)`; tuples and options are 3524. `I := Lo..Hi` iterates an `int` range. The forms do not swap: `for (I : 0..3)` is 3552 with 3524, and `for (X := Items)` only binds the array, leaving no source (3524).
- `Index -> Value : Array`, `Key -> Value : Map` and `Index -> Char : String` bind both. A range has no index binder (3546).
- A range `Lo..Hi` is valid only as a `for`/`first` source bound with `:=`; both ends are included and it is empty when `Lo > Hi` (`operators.md`). Bounds are evaluated once, lower first.
- Order: arrays by index, maps in insertion order (overwriting a key keeps its position), strings by character, ranges ascending. The source is read once: changing a `var` array in the body does not change what is iterated.
- Sources nest left to right: the first is the outer loop, and a later source may use earlier names (`Row : Rows, Cell : Row`). Independent sources give the cartesian product: `for (X := 1..2, Y := 1..3)` yields 6 values, `X` varying slowest.
- A definition clause (`Y := X * 2`) binds. A failable clause filters: when it fails, that iteration is skipped and its header effects are rolled back. `V := Opt?` does both.
- A non-failable filter is not reliably rejected. `for (X : Xs, IsBig(X))`, with `IsBig` returning `logic`, compiles and keeps every element. Write `IsBig(X)?`.
- The whole header is a failure context, including the source expression and range bounds. `for (X : GetItems())` is 3512 when `GetItems` has no effect specifiers; so is a `<suspends>` call. Bind before the `for`.
- The value is the array of body values in iteration order; `char` bodies give a `string`. An empty or fully filtered source gives `array{}`.
- The body is not a failure context. A failable expression there is 3512, unless the `for` is itself inside a failure context (`<decides>` function, `if` condition). Then a body failure fails the entire `for`; it does not skip.
- The body may suspend (in a `<suspends>` function) and may contain `defer`, `sync`, `race` and `spawn`. `rush` or `branch` lexically inside a `for` or `loop` body is 3552 (`concurrency.md`).
- `return` in the body leaves the function. It is 3534 when the `for` is the result expression of a non-`void` function, and 3535 in the header or anywhere in a `for` of a `<decides>` function.
- `break` in a `for` exits an enclosing `loop`; with none it is 3581.
- Header names are not visible after the `for` (3506); sibling `for`s may reuse them.
- [BPVM] In a `for` or `first` with several sources, effects of a filter placed before an inner source can survive an outer iteration in which nothing reached the body. Keep filters between sources free of side effects.
- Long uninterrupted iteration is killed at runtime; limits and slicing are in `concurrency.md`.

### `loop` and `break`

- `loop` runs its body repeatedly. It ends by `break`, by `return`, or when the suspended task running it is cancelled.
- A `loop` must contain a `break` or `return` that leaves it, or a suspending call; otherwise 3579. A `break` that belongs to a nested `loop` does not count, nor does `spawn{…}`, and `loop {}` is rejected.
- The body is never a failure context, even in a `<decides>` function. A failable expression directly in it is 3512 ("failure is not allowed in the body of a `loop`"). Wrap it in `if`.
- `break` exits the innermost enclosing `loop`, passing through `if`, `case`, `block` and `for`. Outside any `loop` it is 3581.
- `break` takes no value (`break 1`, `break(1)`: 3508) and a `loop` yields none (3509 when bound to a typed variable). Carry results out in a `var`, or `return` them.
- `break` cannot leave a `defer` (3566) or a `sync`/`race` arm (3581), and it is 3658 inside an `if` condition or a `for` filter.
- `break` and `return` fit any type, so they can be one branch of a value: `set Size = if (Size > Limit) { break } else { 2 * Size }`.
- Code after `break` or `return` in the same block is warning 2000 (unreachable).

### `case`

- `case (Value):` is followed by arms `Pattern => Result`; the brace form is `case (Value) { A => X; _ => Y }`. Its value is the chosen arm's result, typed as the nearest common supertype of the arms.
- A pattern is one literal (`int`, `logic`, `char`, `string`) or one qualified enumerator. The value may have an `int` refinement type.
- `float` literals, tuples, class instances, named constants and computed expressions as patterns are 3617. A pattern of another type than the value is 3618. Several patterns in one arm (`1, 2 => …`) are 3620.
- Enumerators must be qualified: `rarity.Rare => …`. A bare `Rare` is 3506.
- `_` matches everything and must be the last arm (3616).
- A closed enum with every enumerator listed is exhaustive. Adding `_` then is warning 2302; listing an enumerator twice is 3616.
- Everything else can fail to match: a closed enum with enumerators missing, an open enum, and `int`, `char`, `string` or `logic` values (even with both `true` and `false` listed). Without `_` that is 3512 outside a failure context; inside one, an unmatched value fails.
- An arm's result is one expression after `=>` or an indented block below it. It may `return`, `break` or suspend. A failable result needs a failure context (3512).
- The scrutinee is an ordinary expression: a failable one (`case (Items[0]):`) needs a failure context, as anywhere else.

### `first`

- The header follows the `for` rules: sources, index binders, definitions, filters, several sources, `first:` / `do:`. The body takes the `{ }`, `.` and `:` forms.
- The value is the body's value for the first iteration that passes every clause; iteration stops there. The body need not return the element: an index, a field or a tuple works.
- `first` fails when no iteration reaches the body, so it always needs a failure context, even with no filter: 3512 otherwise. Usual wrappers: `if (X := first …)`, `first … or Default`, `option{first …}`.
- A body that fails does not move on to the next candidate; the whole `first` fails. Conditions that select the element belong in the header.
- A body is required: `first (X : Xs, X > 0)` alone is 3502. The exception is the brace-only form `first{X : Xs}`, the first element. With filters, use the parenthesized form.
- `first` over a `generator(t)` stops at the first match without building an array. Scene Graph `Find…` queries return generators (`containers.md`).

### `block`

- `block:` runs its expressions in a nested scope and has the value of the last one.
- Names defined inside are not visible after it (3506). Sibling blocks may reuse a name; a name still visible from outside may not be reused (3532).
- Use it where one expression is expected but several are needed: an initializer, a condition clause, an arm of `sync`/`race` (`concurrency.md`).
- `block` in a class body is construction code: see `classes.md`.

### `defer`

- `defer:` registers its body to run when the enclosing block is left. That is the nearest enclosing block: a function body, a `block`, an `if` branch, one iteration of a `for` or `loop` body.
- It runs when the block ends normally, on `return`, on `break`, and when a suspended function is cancelled, but only if execution reached the `defer` line. Several defers in one block run in reverse order of registration.
- It does not run when the block is left by failure, including a failure absorbed further out by `or`, `not` or `option{…}`: the scope's changes are rolled back, so there is nothing to clean up.
- A `defer` in an `if` condition runs after the `then` branch completes, and not at all when the condition fails.
- The body may not contain `return` or `break` (3566), a failable expression outside an `if` (3512), a suspending call or `branch` (3512). `spawn{…}` is allowed.
- `defer` is a statement that needs code after it: as the last expression of a function body, or used as a value, it is 3567. An empty `defer` is warning 2001.
- [BPVM] A losing `race` arm that was running when the race resolved (for example, it signalled the event the winner awaited) can have its defers dropped. Do not make critical cleanup depend on defers in cancelled arms (`concurrency.md`).

### `return`

- `return Value` leaves the function with that result; bare `return` is for `void` functions. The last expression is already the result, so `return` is only for early exits.
- Bare `return` in a non-`void` function is 3510. `return Value` in a `void` function is warning 2002; the value is discarded.
- `return` may not leave a failure context: in an `if` condition, a `for`/`first` header or `option{…}` it is 3535.
- In a `<decides>` function `return` is allowed only in tail position: the last expression, or both branches of a final `if`/`else`. Anywhere else, including inside a `for` or `loop` body, it is 3535.
- `return` inside an expression that is itself the function's result is 3534: the result `for`, an operand, an array element. Bind that expression to a name and end the function with the name.
- `return` cannot leave `defer` (3566), `spawn` (3551) or `branch` (3556). Inside a `sync`, `race` or `rush` arm it compiles and returns from the enclosing function (`concurrency.md`).

### `profile`

- `profile("Label"): Body` or `profile: Body` runs the body and evaluates to the body's value (intended to time the block; its output has not been observed in a session — see `../uefn/debugging.md` → profile).
- The label must be a `string` expression (3540) and the body must not be empty (3544).
- The body cannot contain a suspending call (3512). `return` inside it is fine.
- `profile` is allowed only inside functions; in a field initializer it is 3675.

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `if (IsReady)` with `IsReady:logic` | 3513: nothing in the condition can fail | `if (IsReady?)` |
| `if (X > 0): Go()` on one line | 3100 parse error; `:` needs a newline (`syntax.md`) | `if (X > 0). Go()` or `if (X > 0) { Go() }` |
| `if (IsValid(X)?)`, `IsValid` declared without effect specifiers | 3512: no_rollback call in a failure context | `Ok := IsValid(X)` then `if (Ok?)`, or declare `IsValid` `<computes>` |
| `Found := if (C?) then option{X} else false`, then `Found?` | 3509: `Found` is `comparable` or `any`, not `?t` | `Found:?t = if (C?) then option{X} else false` |
| `for (I : 0..Count)` | 3552 and 3524 | `for (I := 0..Count)` |
| `for (I := Count..0)` to count down | Compiles; zero iterations | `for (I := 0..Count) { Use(Count - I) }` |
| `break` inside a `for` to stop early | 3581 (or it exits an enclosing `loop`) | `first`, a header filter, or `loop` with an index |
| `continue` | 3101 parse error; the whole file fails to compile | A header filter, or `if` around the rest of the body |
| `while (Cond) { … }` | 3506: unknown identifier `while` | `loop:` starting with `if (not Cond) { break }` |
| `for (X : Xs, IsBig(X))`, `IsBig` returns `logic` | Compiles; nothing is filtered | `for (X : Xs, IsBig(X)?)` |
| `for (X : Xs) { Parse[X] }` in a function without `<decides>` | 3512: the body is not a failure context | Filter: `for (X : Xs, V := Parse[X]) { V }` |
| `for (A : Args, V := Eval[A]) { V }` when a bad argument must be an error | Bad arguments are silently dropped | `for (A : Args) { Eval[A] }` inside a failure context |
| `Items[Index]` directly in a `loop` body | 3512: failure is not allowed in a `loop` body | `if (Item := Items[Index]) { … } else { break }` |
| `loop:` with no `break`, `return` or suspending call | 3579 | Add the exit, or a suspending call such as `Sleep` |
| `break Result` | 3508 | `set Found = Result` then `break` |
| `case (Flag):` with arms `true => A` and `false => B` | 3512: a `logic` is not treated as exhaustive | `if (Flag?) then A else B`, or add `_ =>` |
| `X := first (I : Items, I > 0) { I }` in a function without `<decides>` | 3512: `first` can fail | `if (X := first …)` or `first … or Default` |
| `return X` in the middle of a `<decides>` function | 3535 | Make it the tail: `if (C) { A } else { B }` as the last expression |

## Not available to creators

- `continue` and `yield`: reserved words with no implementation; using either is a parse error (3101).
