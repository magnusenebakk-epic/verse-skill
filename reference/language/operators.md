# Operators

Precedence, arithmetic and numeric mixing, comparison, `and`/`or`/`not`, `?`, `..`, compound assignment and operator overloading. Failure contexts and `[]` vs `()` are in `failure.md`, literals and the `Floor`/`Ceil`/`Round`/`Int` conversion table in `primitives.md`, `var`/`set` in `mutability.md`, layout rules in `syntax.md`.

## Mental model

**Operators are overloaded functions, and nothing converts implicitly.** `A + B` is a call to `operator'+'`, resolved by the operand types like any overloaded function. "Which operators mix `int` and `float`" therefore just means "which overloads exist": `*` has `(int,float)` and `(float,int)`, nothing else does. That is why the error is 3509 "No overload of the function `operator'+'` matches the provided arguments (:int,:float)", and why the fix is always to make the operands the same type yourself.

**Integer math stays exact.** `int / int` does not truncate; it yields a `rational` (an exact fraction), and because the divisor may be zero the division can fail. You choose the rounding explicitly with `Floor` or `Ceil`.

**Comparison and logic work on success and failure, not booleans.** `A < B` either succeeds, with the value of `A`, or fails. `and` means "both succeed", `or` means "the first that succeeds", `not` means "succeeds when the operand fails". No `true`/`false` is produced unless you ask for one with `logic{…}`. Because a successful comparison yields its left operand, `0 <= X <= 100` works without special rules: `X <= 100` yields `X`, which is then compared with `0`.

**Failed attempts leave no trace.** The operand of `not` and the left operand of `or` are tried speculatively: if they fail, everything they changed is rolled back before execution continues. `not` discards its operand's effects even when the operand succeeds, since it only asks a question.

**`=` is comparison.** It defines or assigns only after a type annotation (`X:int = 5`) or inside `set X = V`. Everywhere else `X = Y` tests equality, and the compound forms (`+=`) exist only after `set`.

## Core forms

Arithmetic: only `*` mixes `int` and `float`; integer division is an exact, failable `rational`:

```verse
ScaledDamage(Base:int, Multiplier:float)<computes>:float =
    Base * Multiplier

AverageScore(Total:int, Count:int)<computes>:float =
    if (Count > 0) then (1.0 * Total) / (1.0 * Count) else 0.0

SplitLoot(Gold:int, Players:int)<computes>:int =
    Floor(Gold / Players) or 0         # the division fails when Players = 0; then the result is 0
```

Comparison succeeds with its left operand, chains, and becomes data through `logic{}`:

```verse
ValidLevel(Level:int)<computes><decides>:int =
    1 <= Level <= 50                   # fails outside 1..50; on success the chain's value is the leftmost operand, 1
    Level

InRange(Distance:float, Limit:float)<computes>:logic =
    logic{0.0 <= Distance < Limit}

SameSquad(A:string, B:string)<computes>:logic =
    logic{A = B}
```

`and`, `or`, `not` combine success and failure; `?` tests a `logic` or unwraps an option:

```verse
CanFire(Ammo:int, Jammed:logic, Cooldown:?float)<computes>:logic =
    logic{Ammo > 0 and not Jammed? and not Cooldown?}

SpawnDelay(Override:?float, Presets:[]float)<computes>:float =
    Override? or Presets[0] or 3.0     # first operand that succeeds

Leader(Squad:[]string)<computes>:string =
    if (Name := Squad[0], Name <> "") then Name else "nobody"
```

Ranges exist only as an iteration source, bound with `:=`:

```verse
Countdown(From:int)<computes>:[]int =
    for (I := 0..From-1). From - I     # From, From-1, …, 1
```

Compound assignment needs `set` and operands of one type:

```verse
ApplyHit(Damage:float, Level:int)<transacts>:float =
    var Health:float = 100.0
    var Hits:int = 0
    var Events:[]string = array{}
    set Health -= Damage
    set Health *= 1.0 * Level          # int to float first: *= does not mix
    set Hits += 1
    set Events += array{"hit"}
    Health
```

Operator overloading: module-scope functions named `operator'+'`, `operator'-'`, `operator'*'`, `operator'/'` and `prefix'-'`:

```verse
grid_pos := struct<computes>:
    Col:int = 0
    Row:int = 0

operator'+'(L:grid_pos, R:grid_pos)<computes>:grid_pos =
    grid_pos{Col := L.Col + R.Col, Row := L.Row + R.Row}

operator'*'(P:grid_pos, Scale:int)<computes>:grid_pos =
    grid_pos{Col := P.Col * Scale, Row := P.Row * Scale}

operator'*'(Scale:int, P:grid_pos)<computes>:grid_pos = P * Scale   # the flipped order is a separate overload

prefix'-'(P:grid_pos)<computes>:grid_pos =
    grid_pos{Col := -P.Col, Row := -P.Row}

Advance(From:grid_pos, Dir:grid_pos)<computes>:grid_pos = From + 2 * Dir
Retreat(From:grid_pos, Dir:grid_pos)<computes>:grid_pos = From + -Dir
```

## Rules and edge cases

### Precedence

Tightest first. Binary operators on one row group left to right unless noted.

| Level | Operators | Notes |
|---|---|---|
| Postfix | `X.Name` `F(…)` `F[…]` `t{…}` `X?` | `-Opt?` is `-(Opt?)` |
| Prefix | `-X` `+X` | `-A * B` is `(-A) * B` |
| Multiplicative | `*` `/` | |
| Additive | `+` `-` | |
| Range | `..` | `0..N-1` is `0..(N-1)` |
| Ordering | `>` `>=`, then `<` `<=` | group right to left; see Comparison |
| Inequality | `<>` | `A < B <> C` is `(A < B) <> C` |
| Equality | `=` | `A < B = C` is `(A < B) = C` |
| Negation | `not` | `not A = B` is `not (A = B)` |
| Conjunction | `and` | `not A and B` is `(not A) and B` |
| Disjunction | `or` | `A and B or C and D` is `(A and B) or (C and D)` |
| Definition | `:=`, `X:t = V`, `set X = V`, `set X += V`, `return` | right to left; the right side extends over `or`: `X := A? or B` |
| Pair | `=>` | map entries, `case` arms |
| Separators | `,` then `;` and newline | |

- `not` cannot be the operand of a tighter operator: `A = not B?` and `1 + not B?` are 3100. Wrap it: `A = logic{not B?}`.
- `<` followed later by `>` is read as a specifier `<…>`, not as two comparisons: `A < B > C` and `A < B+1 > C` are 3100, `A < B >= C` is 3604. `if (A < B and C > D)` is fine, because `B and C` cannot be a specifier.
- `=` is the equality comparison except directly after a type annotation or in `set X = V`. `Health = 100` on a `var` is a comparison: 3512 outside a failure context, and inside one it compiles and silently tests instead of assigning.
- Operators Verse does not have, with what the compiler says: `==` 3100 "Use a=b for comparison, not a==b"; `!=` 3100 (write `<>`); `!`, `&&`, `||` 3100 "Verse uses 'and', 'or', 'not'…"; `%` 3100 (`Mod[A, B]`); `**` 3101 and `^` 3100 (`Pow(X, Y)` on floats); `&`, `|` 3101; `<<`, `>>`, `~` 3100; `X++` 3100; `C ? A : B` 3100 (`if (C) then A else B`).

### Arithmetic and numeric mixing

- The built-in overloads are: `+` on `(int,int)`, `(float,float)`, `([]t,[]t)`; `-` on `(int,int)`, `(float,float)`; `*` on `(int,int)`, `(float,float)`, `(int,float)`, `(float,int)`; `/` on `(int,int)`, `(float,float)`; prefix `-` and `+` on `int` and `float`.
- **Only `*` mixes.** `N * 0.5` and `0.5 * N` are `float`. `+`, `-` and `/` with one `int` and one `float`, in either order, are 3509. A literal of the wrong type shows in the message as `:type{10.000000}` or `:type{1}`.
- Convert `int` to `float` by multiplying: `1.0 * N`. Converting `float` to `int` is in `primitives.md`.
- `int / int` is a `rational` and is failable: it fails when the divisor is zero. Outside a failure context it is 3512 "This … can fail…", also inside `Floor(…)`: `Mid := Floor(N / 2)` needs `or`, an `if`, or a `<decides>` function.
- A `rational` has no arithmetic and no ordering (3509); it supports `=`/`<>`, `Floor` and `Ceil`, and an `int` is accepted where one is expected (`primitives.md`).
- For integer division that stays in `int` use `Quotient[A, B]` and `Mod[A, B]`; both fail on a zero divisor (`verse-org.md`).
- `float / float` never fails; dividing by `0.0` gives `Inf`. `NaN` behavior is in `primitives.md`.
- `+` concatenates two strings or two arrays (a tuple is accepted as an array: `Xs + (5, 6)`). `"Score: " + 5` and `Name + 'x'` are 3509; use interpolation `"Score: {N}"`.
- Bit operations are functions, not operators: `BitAnd(A, B)`, `BitOr(A, B)`, `BitXor(A, B)`, `BitNot(A)`, and the failable shifts `BitShiftLeft[A, N]`, `BitShiftRight[A, N]`.
- [BPVM] `int` is 64-bit and overflow is a runtime error, not a failure (`primitives.md`).

### Comparison

- `< <= > >= = <>` are all failable and yield their **left** operand on success: `X := (0 < 10)` makes `X` 0. Outside a failure context they are 3512 "This … can fail…".
- Ordering exists only for `int` with `int` and `float` with `float`. `string`, `char`, `rational`, `logic`, enums and arrays have no ordering, and `int` against `float` has none either: all 3509 "No overload of the function `operator'<'`".
- Equality works between any two `comparable` values: numbers, `logic`, `char`, `string`, enums, and options, arrays, maps, tuples and structs built from comparable parts; classes only when `<unique>` (identity). A plain class, or a struct containing one, is 3509 "…expects a value of type tuple(comparable,comparable)".
- Equality across types compiles and then never matches: `1 = 1.0` and `"5" = 5` always fail, `1 <> 1.0` always succeeds. Convert first. Which values are equal across types: `primitives.md`.
- **Chains** group from the right: `0 <= V <= 100` is `0 <= (V <= 100)`. Both comparisons must hold, and the value is the leftmost operand. Grouping the other way changes the meaning: `(1 < 3) < 2` succeeds, because it compares 1 with 2.
- Chain only in one direction. `A > B > C` and `A <= B < C` behave as expected. `A > B < C` is `(A > B) < C`, which compares `A` with `C`. `A <= B > C` is 3100.
- `A <> B < C` is 3100; `A = B = C` is valid.

### `and`, `or`, `not`

- `P and Q` succeeds when both do and yields `Q`'s value; `Q` is not evaluated when `P` fails. `and` is not a failure context: outside one it is 3512 "This … can fail…".
- `P or Q` yields `P`'s value if `P` succeeds, otherwise `Q`'s; `Q` is evaluated only when `P` fails. The left operand runs in its own failure context: if it fails its effects are rolled back before `Q` runs, if it succeeds they are kept. With a `Q` that cannot fail, the whole expression cannot fail, so `First := Arr[0] or 0` is valid anywhere.
- `not P` succeeds exactly when `P` fails. `P`'s effects are rolled back in both cases. `not` itself is failable (3512 outside a failure context).
- `not not P` succeeds exactly when `P` does, without keeping `P`'s effects: a test with no side effects.
- The tested operand must be able to fail: `not N`, `N or 0` and `N and X` with a plain value `N` are 3513 "Expected an expression that can fail in the operand of 'not'" (or "…left operand of 'or'"/"'and'"). A `logic` is a plain value: write `not Ready?`, not `not Ready`. The right operand of `and` may be a plain value.
- Prefix `-` hides its operand's failability from that check: `-Arr[0] or 0` and `if (N := -Opt?)` are 3513. Write `0 - Arr[0] or 0`, or bind first and negate afterwards.
- Because the operand of `not` and the left operand of `or` are rollback contexts, they cannot call a function that cannot roll back, which includes every unannotated function: 3512 "…has the 'no_rollback' effect". The right operand of `or` is ordinary code. See `effects.md`.
- In an `if` condition, a failing right operand of `and` rolls back what the left operand did along with the rest of the condition (`failure.md`).
- The type of `P or Q` is the join of both operand types: `Arr[0] or 0.5` is `comparable`, not a number. Keep both sides the same type.
- Names defined inside an operand of `and`, `or` or `not` are not visible afterwards: `if ((X := A[0]) and (Y := A[1]))` leaves `X` and `Y` unknown in the body (3506). Use comma-separated clauses: `if (X := A[0], Y := A[1])`.

### `?`

- `Opt?` on a `?t` yields the contained value or fails. `Flag?` on a `logic` succeeds when it is `true`.
- On any other type it is 3509 "No overload of the function `operator'?'`"; outside a failure context it is 3512 "This … can fail…".
- `?` is not a general "make this failable" marker. Comparisons, indexing and `<decides>` calls already fail on their own.
- `Opt?.Field` continues only when the option has a value, and chains: `Unit.Buddy?.Buddy?.Hp`.
- A condition must be failable: `if (Flag)` with `Flag:logic` is 3513 "Expected an expression that can fail in the 'if' condition clause". Write `if (Flag?)`.

### Ranges

- `A..B` produces the integers from `A` to `B`, both included, ascending. If `B < A` it is empty (`5..1` iterates zero times); `4..4` iterates once.
- A range is valid only as the source of a `for` or `first`, bound with `:=`: `for (I := 0..N-1)`. Storing it, passing it or writing `array{1..3}` is 3552 "Ranges only supported as iterated expression…"; `for (I : 1..5)` is 3552 with 3524.
- Bounds are `int` expressions; `1.0..5.0` is 3552 "Non-integer ranges are not supported".
- To count down, map the index: `for (I := 0..N-1). N - 1 - I`.

### `[]`, `()`, `of`, `at`

- `F(X)` calls a function that cannot fail and `F[X]` one that can; arrays and maps are indexed with `[]`, tuple elements with `()`. Using the wrong pair is 3511; the rule's home is `failure.md`.
- `F of X` is `F(X)` and `F at X` is `F[X]` (same 3511 rule). The argument is everything to the right: `Twice of N + 1` is `Twice(N + 1)`. They are rare; the one practical use is passing a block-form argument, e.g. `Sum of array:` followed by one element per indented line.

### Compound assignment

- `set X += V`, `-=`, `*=`, `/=`. They exist only after `set`: a bare `Score += 1` is 3100 "Use 'set' before "+=" to update variables". There is no `++` or `--`.
- Overloads: `+=` for `int`, `float` and arrays (`set Xs += array{V}`, so also `string += string`; a tuple is accepted as an array); `-=` and `*=` for `int` and `float`; `/=` for `float` only.
- `set I /= 2` on an `int` is 3509 "…expects a value of type tuple(ref float,float)…", in a failure context too. Write `set I = Floor(I / 2) or I`, or `set I = Quotient[I, 2] or I`.
- `/=` has no `int` form because integer `/` is failable and yields a `rational`.
- Both sides must have the same numeric type: `set F *= N`, `set F += N` and `set I += 0.5` are 3509. Unlike `*`, `*=` does not mix.
- `set Xs += Elem` with a single element is 3509; wrap it: `array{Elem}`.
- The appended array's element type must be a subtype of the variable's: `set Scouts += array{Unit}` with `Scouts:[]scout` and `Unit:base_unit` is 3509 "No overload of the function `operator'+='`". Change the variable's type; no operator can be defined for it.
- The target is evaluated once: `set Arr[Next()] += 1` calls `Next()` one time.
- An element target is failable: `set M[K] += V` fails when `K` is absent, `set Arr[I] -= V` when `I` is out of range; both need a failure context (3512).
- A compound assignment is an expression whose value is the new value.
- It never uses a user-defined `operator'+'`: `set Pos += Delta` on your own type is 3509. Write `set Pos = Pos + Delta`.
- The target must be a `var` and the function needs heap effects; see `mutability.md`.

### Operator overloading

- You may define `operator'+'`, `operator'-'`, `operator'*'`, `operator'/'` (two parameters) and `prefix'-'` (one parameter). `A + B` and `-A` then resolve by argument types among all visible overloads.
- Every other operator name is reserved, 3514 "Cannot use reserved identifier `operator'<'` as definition name": the comparisons (`operator'<'`, `'<='`, `'>'`, `'>='`, `'='`, `'<>'`), the compound assignments, `prefix'+'`, `prefix'not'`, `operator'()'`, `operator'..'`, and invented names such as `operator'dot'`. There are no user-defined infix words; write an ordinary function.
- The definition must be a module-scope function visible at the use site. A method named `operator'+'` inside a class is not used by `A + B` (3509), and one defined in another module needs that module's `using`.
- The parameter types must differ from every existing overload: redefining `operator'+'(:int,:int)` is 3532.
- Operand order is part of the signature. For `2 * P` and `P * 2` define both overloads.
- The operator carries the effects you declare, as for any call. A `<decides>` operator makes `A + B` failable (3512 outside a failure context; `A / B or A` handles it), and a `<transacts>` operator used from `<computes>` code is 3512.
- The function can also be called by name: `operator'+'(A, B)`.
- Equality cannot be customized. A type gets `=`/`<>` by being `comparable` (`types.md`).

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `Count / 10.0` with `Count:int` | 3509 "No overload of the function `operator'/'` matches … (:int,:type{10.000000})" | `(1.0 * Count) / 10.0` |
| `Speed + 1` with `Speed:float` | 3509 | `Speed + 1.0` |
| `Mid := (Lo + Hi) / 2` then `Arr[Mid]` | 3512 on the division; `Mid` is a `rational`, so the index is 3509 | `Mid := Floor((Lo + Hi) / 2) or Lo` |
| `set Ammo /= 2` with `Ammo:int` | 3509 | `set Ammo = Floor(Ammo / 2) or Ammo` |
| `set Speed *= Level` (`float`, `int`) | 3509: `*=` does not mix | `set Speed *= 1.0 * Level` |
| `if (Count = 1.0)` with `Count:int` | Compiles; never succeeds | `if (Count = 1)` |
| `if (IsReady)`, `not IsReady` (`logic`) | 3513 "Expected an expression that can fail…" | `if (IsReady?)`, `not IsReady?` |
| `A == B`, `A != B`, `A && B`, `!A` | 3100 | `A = B`, `A <> B`, `A and B`, `not A` |
| `Score += 10` | 3100 "Use 'set' before "+="…" | `set Score += 10` |
| `Health = 100` to assign | A comparison: 3512, or a silent test inside a failure context | `set Health = 100` |
| `NameA < NameB` (strings) | 3509: no ordering on `string` or `char` | Compare `int` keys, or write your own comparison |
| `Gold % 3` | 3100 | `Mod[Gold, 3]` |
| `"Score: " + Score` | 3509 | `"Score: {Score}"` |
| `if ((X := A[0]) and (Y := A[1]))`, then use `X` | 3506 "Unknown identifier `X`" | `if (X := A[0], Y := A[1])` |
| `Steps := 1..5` | 3552 | `Steps := for (I := 1..5). I` |
| `for (I := 10..1)` | Empty: ranges only ascend | `for (I := 0..9). 10 - I` |
| `Lo < X > Hi`, `A <= B > C` | 3100 | `Lo < X and X > Hi` |
| `set Pos += Delta` with your own `operator'+'` | 3509 "No overload of the function `operator'+='`" | `set Pos = Pos + Delta` |
| `operator'<'(A:card, B:card)` | 3514 | A named function, e.g. `IsBefore[A, B]` |
| `Check(X)` on a `<decides>` function | 3511 | `Check[X]` |

## Not available to creators

- Arbitrary-precision `int` arithmetic without overflow is VerseVM-only; creator code gets the 64-bit behavior above.
