# Failure

Success and failure in place of booleans and exceptions: failable expressions, failure contexts, `[]` versus `()`, `<decides>` functions, rollback, `option{}`/`logic{}`/`?`/`not`/`or`, `Err` and `result`. Effect specifiers and the no_rollback rules are in `effects.md`; `if`/`for`/`first`/`return` in `control-flow.md`; option values in `containers.md`.

## Mental model

An expression either **succeeds** with a value or **fails** with no value. Control flow asks "did this succeed?", never "is this true?". `logic` is plain data: `if (Flag)` is rejected, because a `logic` value cannot fail. A comparison is not a boolean either: `X > 0` succeeds with `X`, or fails.

The reason is that the test and the use become one expression. `if (W := Loadout[Slot])` checks the index and delivers the element in the same step, so there is no unchecked access, no null, and no gap between checking and using. The compiler enforces it: every failable expression must sit where something says what its failure means.

Failure is not an exception. It does not unwind to a distant handler. It travels to the nearest enclosing construct that consumes it, and both ends are visible in the source: failure starts at `[]`, `?`, a comparison or an integer `/`, and ends at an `if`, `for`, `first`, `or`, `not`, `option{}` or `logic{}`. It is ordinary control flow: "no such key" is an outcome, not an error. Bugs have a separate mechanism, `Err`.

Failure is transactional. A failure context is a transaction: when it fails, every write made inside it is undone. Code can therefore write first and validate afterwards, and a half-finished update never leaks. Two restrictions follow:

- Only code that can be undone may run inside a failure context. Calling a default-effect function, signalling an event, spawning and suspending are compile errors there (`effects.md`).
- Some positions cannot hold a failable expression at all, because nothing there would give its failure a meaning.

To predict a case this file does not list, ask which enclosing construct decides what the failure means. Every position is one of three kinds. It **consumes** failure (turns it into a branch, a skipped iteration or a value), it **passes failure on** to whatever encloses it (a `<decides>` function passes it to its caller), or it **forbids** failure (3512). Brackets mark where failure can start: `F[X]` and `A[I]` can fail, `F(X)` cannot.

The style rule follows from the model. Failure composes and rolls back; data (`logic`, `?t`, `result`) does neither. The Rust or TypeScript habit of returning an option from every lookup is therefore the wrong default: keep failure as failure up to the place where the program really decides what to do, and convert only at a boundary that needs a value.

## Core forms

Test and bind in one step.

```verse
weapon := struct:
    Name:string = "Fists"
    Damage:int = 1

DamageInSlot(Loadout:[]weapon, Slot:int):int =
    if (Equipped := Loadout[Slot]):
        Equipped.Damage              # Equipped exists only in this branch
    else:
        0
```

A `<decides>` function: every line is a condition, and the last expression is the result.

```verse
ValidBet(Amount:int, Gold:int)<decides><computes>:int =
    Amount > 0
    Amount <= Gold                   # a comparison succeeds with its left operand: Amount
```

A chain of failable lookups, as a function and inline.

```verse
team := class:
    Captain:string
    Scores:[string]int = map{}

# Two lookups and a test. The first line that fails ends the function; later lines do not run.
CaptainScore(Teams:[string]team, TeamName:string)<decides><computes>:int =
    Team := Teams[TeamName]              # fails: no such team
    Score := Team.Scores[Team.Captain]   # fails: the captain has no score
    Score > 0                            # fails: nothing scored yet

# Clauses run in order, later ones see earlier bindings, and all must succeed.
LeadingTeam(Teams:[string]team, A:string, B:string):string =
    if:
        ScoreA := CaptainScore[Teams, A]
        ScoreB := CaptainScore[Teams, B]
        ScoreA > ScoreB
    then:
        A
    else:
        B
```

Alternatives and defaults with `or`; `not` to require absence.

```verse
SpawnSlot(Preferred:[]int, Fallback:[]int)<decides><computes>:int =
    Preferred[0] or Fallback[0]          # still failable: both sides can fail

SpawnSlotOrZero(Preferred:[]int, Fallback:[]int)<computes>:int =
    Preferred[0] or Fallback[0] or 0     # cannot fail: the last alternative always succeeds

CanJoin(Roster:[string]int, Name:string, MaxPlayers:int)<decides><computes>:void =
    not Roster[Name]                     # succeeds only when the name is absent
    Roster.Length < MaxPlayers
```

Failure to data and back, at a storage boundary.

```verse
loadout := class:
    var Primary:?weapon = false                  # stored state must be a value

    Equip(Weapons:[]weapon, Slot:int):void =
        set Primary = option{Weapons[Slot]}      # failure becomes the empty option

    PrimaryDamage()<decides><reads>:int =
        Primary?.Damage                          # the empty option becomes failure again

    HasPrimary()<reads>:logic =
        logic{Primary?}                          # failure becomes false
```

A purchase that rolls back when a later check fails.

```verse
shop := class:
    var Gold:int = 100
    var Stock:[string]int = map{"Potion" => 2, "Elixir" => 0}
    var Bag:[]string = array{}
    BagSlots:int = 2

    # Write first, validate after. A failing line undoes every `set` above it.
    Buy(Item:string, Price:int)<decides><transacts>:void =
        Left := Stock[Item]              # fails: not sold here
        set Stock[Item] = Left - 1
        set Gold -= Price
        set Bag += array{Item}
        Left > 0                         # fails: sold out
        Gold >= 0                        # fails: cannot afford
        Bag.Length <= BagSlots           # fails: bag is full

    # The condition is the transaction; the branches run after it has committed or rolled back.
    BuyOrRefuse(Item:string, Price:int):string =
        if (Buy[Item, Price]):
            "Sold"
        else:
            "Refused"                    # Gold, Stock and Bag are exactly as before
```

A signalling `TryX():logic` wrapper around a failable transactional core (the effect rules behind it: `effects.md`).

```verse
wallet := class:
    var Gold:int = 0
    SpentEvent:event(int) = event(int){}

    # Core: no signalling, so it composes inside any failure context.
    Spend(Amount:int)<decides><transacts>:void =
        Amount > 0
        set Gold -= Amount
        Gold >= 0

    # Boundary: `Signal` cannot be undone, so this method cannot be `<decides>`.
    # It consumes the failure, signals after the commit, and reports the outcome as data.
    TrySpend(Amount:int):logic =
        if (Spend[Amount]):
            SpentEvent.Signal(Amount)
            true
        else:
            false

# Transactional callers use the core: both wallets change or neither does.
Transfer(From:wallet, To:wallet, Amount:int)<decides><transacts>:void =
    From.Spend[Amount]
    set To.Gold += Amount
    To.Gold <= 1000

# Callers of the wrapper call it first and test the value afterwards.
PayEntryFee(Wallet:wallet, Fee:int, EnteredEvent:event(int)):void =
    Paid := Wallet.TrySpend(Fee)         # `if (Wallet.TrySpend(Fee)?)` is 3512
    if (Paid?):
        EnteredEvent.Signal(Fee)
```

A typed error with `result`, for a caller that must learn why.

```verse
craft_error := enum:
    UnknownRecipe
    NotEnoughWood

# Called with `()`: it always produces a result value.
Craft(Recipes:[string]int, Wood:int, Name:string)<computes>:result(int, craft_error) =
    if (Cost := Recipes[Name]):
        if (Wood >= Cost):
            MakeSuccess(Wood - Cost)
        else:
            MakeError(craft_error.NotEnoughWood)
    else:
        MakeError(craft_error.UnknownRecipe)

CraftMessage(Recipes:[string]int, Wood:int, Name:string):string =
    Outcome := Craft(Recipes, Wood, Name)
    if (Outcome.GetSuccess[]):
        "Crafted"
    else if (Outcome.GetError[] = craft_error.UnknownRecipe):
        "No such recipe"
    else:
        "Not enough wood"
```

`Err` for a state that only a bug can produce.

```verse
# Slot comes from our own code and is always 0..2.
SlotName(Slot:int):string =
    case (Slot):
        0 => "Head"
        1 => "Chest"
        2 => "Feet"
        _ => Err("SlotName: slot out of range")
```

## Rules and edge cases

### Failable expressions

| Expression | Fails when | Succeeds with |
|---|---|---|
| `Arr[I]`, `Str[I]` | index out of range | the element |
| `Map[K]` | key absent | the value |
| `A = B`, `A <> B`, `A < B`, `<=`, `>`, `>=` | the comparison does not hold | `A`, the left operand |
| `Opt?` | the option is empty | the wrapped value |
| `Flag?` | `Flag` is `false` | |
| `Opt?.Member` | the option is empty | the member |
| `A / B` on `int` | `B` is `0` | a `rational` (`operators.md`) |
| `type[Value]` | `Value` is not an instance of that class or interface | `Value` as `type` (`classes.md`) |
| `F[Args]` | the body of the `<decides>` function `F` fails | the result of `F` |
| `first (…) {…}` | no iteration succeeds | the first body value (`control-flow.md`) |
| `set Arr[I] = V` | index out of range | |
| `set Map[K] = V` | not at run time for a map held in a `var` or field (it inserts or replaces), but it is typed as failable | |

- A failed expression produces nothing. A definition or `set` that takes its value does not happen, and the rest of the enclosing context is not evaluated.
- API functions declared `<decides>` fail on arguments outside their domain: `Mod[A, 0]`, `Floor[F]` for a `NaN` or infinite float (`primitives.md`).
- Float division does not fail: `1.0 / 0.0` is `Inf`.

### Failure contexts

**Consume.** The construct defines what failure means and runs the listed part as a transaction.

| Position | A failure there means |
|---|---|
| `if` condition, every clause | the `else` branch runs, or nothing |
| `for` and `first` header clauses | this iteration is skipped |
| `option{E}` | the result is the empty option, `false` |
| `logic{E}` | the result is `false` |
| operand of `not` | `not` succeeds |
| left operand of `or` | the right operand is evaluated |

**Pass on.** A failable expression is legal here exactly when the enclosing position accepts failure.

- The body of a `<decides>` function: the failure goes to the caller's context.
- The right operand of `or`, both operands of `and`, `if` branches, `case` arms, `block`, call arguments.
- A `for` body. Inside a `<decides>` function a failing body fails the whole `for` and the function; it does not skip the iteration. A test in the header filters; a test in the body requires every element to pass.

**Forbid** (3512). Nothing gives the failure a meaning, or the code cannot be undone.

- The body of a function without `<decides>`. That includes every `<suspends>` function: `<suspends><decides>` is 3656, because a computation that has suspended cannot be rolled back.
- A `loop` body, even inside a `<decides>` function. The body is not a failure context, which is also why `break` is legal in it. Test with `if` and leave with `break`.
- A `defer` body, which runs on the way out of its scope.
- `spawn` and `branch` bodies, and `sync`/`race`/`rush` arms: concurrent, suspending code.
- Field defaults and module-level definitions.
- In each of these a consumer can still be opened: `First:int = Table[0] or 0`, an `if` inside a `loop`.

**Inside any failure context** these are errors:

- A call to a function with default effects, including API functions declared without specifiers, such as `event.Signal`: 3512 "has the 'no_rollback' effect". Annotate your own helper (`effects.md`), or call the function before the condition and test its value.
- A `<suspends>` call or a `spawn`: 3512.
- `return`, except in the tail position of a `<decides>` body (3535), and `break` (3658).

`if`, `or`, `not` and `logic{}` require an expression that can fail: `if (Flag)`, `Total or 0`, `not Count` and `logic{42}` are 3513. `option{42}` is fine.

### `[]` versus `()`

- `F(Args)` promises that the call cannot fail. It compiles only when `F` has no `<decides>`.
- `F[Args]` says that the call can fail. It compiles only when `F` has `<decides>`, and only in a failure context.
- The wrong pair is 3511 in both directions. The brackets are therefore not a choice: they repeat the callee's effect at the call site, where the reader needs it.
- The rule is the same for methods (`Obj.F[X]`), extension methods and function-typed values (`Pred[X]` for `Pred:type{_(:int)<decides><computes>:void}`). No arguments is `F[]`; named arguments go inside the brackets (`F[X, ?Bonus := 2]`).
- `()` does not mean pure or immediate. The callee may write, suspend or raise a runtime error. It means only that the call always produces its value.
- Indexing: arrays, maps and strings use `[]`, because the index or key is checked at run time. Tuples use `()`, because the index is an integer literal checked at compile time: `Pair(0)` (`containers.md`). `Pair[0]` and `Arr(0)` are 3511.
- Casts: `type[Value]` is a run-time downcast and can fail. `type(Value)` compiles only when the static type of `Value` already conforms (an upcast); otherwise 3509.
- One name can have both forms as overloads: `Floor[F]` takes a `float` and can fail, `Floor(R)` takes a `rational` and cannot.
- Brackets in types (`[]int`, `[string]int`) are type syntax and say nothing about failure.

### `<decides>` functions

- Write `<decides>` together with a heap effect: `<decides><computes>` (pure), `<decides><reads>` or `<decides><transacts>` (writes). A bare `<decides>` function compiles, but calling it from an `if` or from an annotated function is 3512; see `effects.md`.
- The body passes failure to the caller. Each expression statement is a condition, the value of the last expression is the result, and a `:void` function may end in any expression.
- Return the useful value (`FindWeapon[Name]:weapon`), or `void` for a predicate (`IsAlive[P]`). Do not return `logic` from a `<decides>` function: `if (IsBig[5])` takes the `then` branch when the function succeeds with `false`.
- `<decides>:?t` has two layers: the call failed, or it succeeded with an empty option. Use it only when the two mean different things.

### Binding inside a condition

- `X := E` in a condition clause defines `X` for the later clauses and for the `then` branch. In `else` and after the `if` it is undefined (3506): on that path the expression failed, so there is no value.
- Clauses are separated by `,`, `;` or, in the `if:` … `then:` form, newlines. They run in order and stop at the first failure.
- A name defined inside an operand of `and`, `or` or `not`, or inside `option{}`/`logic{}`, is not visible outside it (3506). To use the value, bind it in a clause of its own.
- In `for (X : Arr, Y := F[X])`, `Y` is visible in the body.
- No shadowing (`mutability.md`): a condition cannot reuse a name that is already visible, and code after the `if` in the same function cannot reuse the condition's name (3532). Separate conditions may each define the same name.
- `set` works as a clause: `if (set Gold -= Cost, Gold >= 0)`.

### `option{}`, `logic{}`, `?`, `not`, `or`, `and`

- `option{E}` has type `?t`: the value of `E`, or `false` when `E` fails.
- `logic{E}` is `true` when `E` succeeds and `false` when it fails.
- `X?` is defined for `?t` and `logic` only (3509 for other types). `if (Flag?)` is how a `logic` enters control flow; `not Flag?` tests for `false`.
- A lookup that yields a `logic` succeeds whenever the entry exists, whatever its value. `if (Flags[Name])` takes the `then` branch for a stored `false`; write `if (Flags[Name]?)`.
- `not E` succeeds when `E` fails. The value and the writes of `E` are discarded in both cases, so `not not E` asks whether `E` would succeed without performing it.
- `A or B` is the value of `A`, or else `B`; `B` is not evaluated when `A` succeeds. When `B` cannot fail, the whole expression cannot fail: this is how a default is supplied. Its type is the common supertype of both operands, so `Arr[0] or "none"` is not an `int` (3510).
- `A and B` needs both and has the value of `B`. Separate clauses or lines do the same and keep bindings visible.

### Rollback

- A failure undoes every write made since the consuming context began: local `var`s, object fields, array elements, map entries (changed and added) and nested values such as struct fields. It reaches through any depth of `<decides>` and `<transacts>` calls.
- The unit is the consuming position: an `if` condition (not its branches), one `for` iteration, the body of `option{}` or `logic{}`, the left operand of `or`, the operand of `not`.
- Success commits. When a condition succeeds its writes stay. The branches of an `if` in an ordinary function are outside the transaction.
- `for` treats each iteration separately: a failed iteration is undone and skipped, and earlier iterations keep their writes.
- Nesting: an inner context that fails restores only its own writes, and the outer one continues. An inner context that succeeds becomes part of the outer one and is undone if the outer one fails later.
- `not` always undoes its operand, also when the operand succeeded. A call made for its effect therefore cannot be tested through `not`: `if (not Char.TeleportTo[Position, Rotation]) { ReportBlocked() }` never moves the character, because a teleport that succeeds makes `not` fail and is rolled back (measured on a 44.10 Launch Session; `fort_character.TeleportTo` is `<transacts><decides>`). A `<decides>` wrapper called under `not` behaves the same. Test the call itself and handle failure in `else`: `if (Char.TeleportTo[Position, Rotation]) {} else { ReportBlocked() }`.
- Not undone: anything written before the context began or outside a failure context. In an ordinary function, `set Gold -= Cost` followed by `if (Gold < 0)` leaves `Gold` negative. Put the write inside the condition or in a `<decides><transacts>` function.
- An effect that cannot be undone never enters a failure context: the compiler reports 3512 instead of skipping the rollback. Which functions and engine callbacks carry no_rollback is listed in `effects.md`.
- A `defer` registered in a context that then fails does not run (`control-flow.md`).

### Propagate or convert

- Default: propagate. Helpers stay `<decides>` and return the useful value. Failure is consumed once, by an `if` or `or` at the place where the program decides what to do.
- Converting early (`option{}`, `logic{}`, `or Sentinel`, a helper that returns `logic`) has costs. Every caller must unwrap and test again. A write made earlier is no longer undone when a later step turns out empty. A sentinel can be mistaken for a real value.
- Convert at a boundary that forces a value:
  - Stored state (a field, a `var`, a container element): `?t` or `logic`.
  - Before suspending: `Found := option{Lookup[Key]}`, then the wait, then `Found?`.
  - The no_rollback frontier: a method that signals an event, spawns or calls a default-effect API cannot be `<decides><transacts>` (3512). Wrap a `<decides><transacts>` core, as `TrySpend` does.
  - An API parameter or return type that is `logic`, `?t` or `result`.
  - A default that is a correct answer in its own right: `Scores[Name] or 0`.
- Do not test before an operation that already fails by itself. `if (I < Arr.Length, X := Arr[I])` is `if (X := Arr[I])`.

### `Err` and `result`

- `Err(Message:string)` raises a runtime error. No failure context handles it (`option{Err("x")}` still raises); the code after it does not run, and neither does the rest of its callers. Its result type is `false`, a subtype of every type, so the call fits any position.
- `Err` is not limited to the current task: it also ends the tasks running alongside it.
- The test for choosing: can a correct program reach this state through the public interface? If yes, it is a fact about the data (missing key, not enough gold, wrong type): fail. If only a bug produces it: `Err`.
- The wrong choice hurts both ways. A bug reported as failure is absorbed by a caller's `or Default` and shows up as an ordinary "not found". An expected condition reported with `Err` ends the running code on normal input.
- Put the diagnosis in the `Err` message. Do not rely on a `Print` just before it.
- `result(success_type, error_type)` carries an outcome and a reason as a value. Build it with `MakeSuccess(Value)` or `MakeError(Error)` (`MakeSuccess()` for a `void` success). Read it with `R.GetSuccess[]` and `R.GetError[]`; exactly one of them succeeds.
- Use `result` when the caller must know why, or when the function cannot be `<decides>` because it suspends or signals. Many API functions return it; call them with `()`.
- Returning an error result undoes nothing. Validate before writing, or keep the writes in a `<decides><transacts>` core and convert its failure.

### `return` in a `<decides>` body

- `return` is allowed only in tail position: the last expression, or the last expression of each branch of a final `if`. Anywhere else in a `<decides>` body, in an `if` condition and in a `for` header it is 3535, "Explicit return out of a failure context is not allowed".
- Write the body as an expression. An early exit becomes an `if`/`else` branch or an `or`. Details: `control-flow.md`.

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `if (Flag)` with `Flag:logic` | 3513: nothing in the condition can fail | `if (Flag?)` |
| `X := Arr[0]` in a function without `<decides>` | 3512 | `if (X := Arr[0])`, `Arr[0] or Default`, or make the function `<decides>` |
| `IsReady(P)` for a `<decides>` function; `Twice[X]` for a total one | 3511 | `IsReady[P]`; `Twice(X)` |
| `Pair[0]` on a tuple | 3511 | `Pair(0)` |
| `Check(X:int)<decides>:void`, then `if (Check[X])` | 3512: no_rollback | `Check(X:int)<decides><computes>:void` |
| `if (Helper(X) > 0)` with an unannotated `Helper` | 3512: no_rollback | Annotate `Helper` with `<computes>`, `<reads>` or `<transacts>` |
| `if (Wallet.TrySpend(Fee)?)` where `TrySpend` signals | 3512: no_rollback | `Paid := Wallet.TrySpend(Fee)`, then `if (Paid?)` |
| `set Scores[Name] = V` as a statement in a function without `<decides>` | 3512: the map access can fail | `if (set Scores[Name] = V) {}` |
| Using `X` in `else` or after `if (X := Arr[0])` | 3506 | `X := Arr[0] or Default` before the `if`, or do the work in `then` |
| `if ((Id := Ids[0]) and (Name := Names[Id])): Name` | 3506: bindings under `and` stay inside it | `if (Id := Ids[0], Name := Names[Id]):` |
| `return` in the middle of a `<decides>` body | 3535 | `if`/`else` branches whose last expressions are the results |
| `else: false?` in a branch that must yield a `string` | 3510: `false?` has type `logic` | End with a real check and then the value: `Score >= 500` then `"Silver"` |
| `if (Flags[Name])` with `Flags:[string]logic` | Compiles; `then` runs for a stored `false` | `if (Flags[Name]?)` |
| `for (X : Arr) { X > 0 }` as a filter | In a `<decides>` function one failing element fails everything; otherwise 3512 | `for (X : Arr, X > 0) { X }` |
| A failable expression directly in a `loop` body | 3512, even in a `<decides>` function | `if (X := Arr[I]) { … } else { break }` |
| `set Gold -= Cost`, then `if (Gold < 0)` in an ordinary function | Compiles; nothing is undone | `if (set Gold -= Cost, Gold >= 0)` |
| `if (not Char.TeleportTo[Position, Rotation]) { ReportBlocked() }` to act and catch the failure | Compiles; the character never moves: `not` undoes the call when it succeeds | `if (Char.TeleportTo[Position, Rotation]) {} else { ReportBlocked() }` |
| `F()<suspends><decides>` | 3656 | `Found := option{Lookup[Key]}` before suspending, `Found?` after |
| `Err` for a missing key or an empty inventory | An unrecoverable runtime error on normal input | `<decides>`, or `result` when the caller needs the reason |
