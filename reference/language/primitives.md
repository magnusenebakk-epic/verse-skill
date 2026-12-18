# Primitives

`int`, `float`, `rational`, `logic`, `char`/`char32`, `string`, `void`, `any` and the types `true`/`false`: literal forms, numeric conversion, `NaN`/`Inf`, integer overflow, strings, and equality across types. Arithmetic, `int`/`float` mixing and comparison operators are in `operators.md`; arrays, options and tuples in `containers.md`; the type hierarchy in `types.md`; library functions in `verse-org.md`.

## Mental model

- **Nothing converts a number behind your back.** `int`, `float` and `rational` are separate sets of values. The only built-in relation is that every `int` is also a `rational`. A literal's spelling fixes its type: `1` is an `int`, `1.0` a `float`, so `X:float = 1` is an error and not a promotion. Every conversion is something you write, and you choose its rounding.
- **Division tells you which numbers you have.** `int / int` is exact, so the result is a `rational` (7/2 stays 7/2), and it can fail on a zero divisor. You get back to `int` by naming a direction: `Floor` or `Ceil`. `float / float` is IEEE arithmetic: it never fails and produces `Inf` or `NaN` instead.
- **Brackets follow failability, per overload.** A call that can fail is written with `[]`, one that cannot with `()` (`failure.md`). `Floor(R)` on a `rational` always has an answer. `Floor[F]` on a `float` does not, because `NaN` and `±Inf` have no integer. Same name, different brackets, decided by the argument's type.
- **Equality is by value, over all comparable values at once.** `=` takes any two `comparable` operands whatever their types, and values of different kinds are simply unequal. That is why `1 = 1.0` compiles and always fails. Conversely, equal values are indistinguishable: there is one `NaN` and it equals itself, zero has no sign, and every empty value (`false`, `()`, `array{}`, `map{}`, `""`) is the same value.
- **`logic` is data, not control flow.** A condition is an expression that succeeds or fails; a `logic` is a stored yes/no. Cross the boundary explicitly: `Flag?` turns a `logic` into success or failure, `logic{…}` turns success or failure into a `logic`.
- **Text is bytes.** `string` is `[]char` and a `char` is one UTF-8 code unit, so length and indexing count bytes, and every array operation works on strings. `char32`, a whole code point, is a different type. `"{X}"` is a call to `ToString(X)`, resolved like any overloaded call, so what you can interpolate is exactly what has a `ToString` in scope.
- **`void` and `any` accept everything and give nothing back.** Any value flows into them; afterwards nothing can be done with it. `void` means "this result is not for use", `any` means "this could be anything".

## Core forms

Literals. The comment on each line is the rule that literal form obeys:

```verse
MaxPlayers:int = 16
TeamMask:int = 0xFF             # hex: the 0x prefix must be lowercase
Gravity:float = -9.8            # a float literal needs digits on both sides of the point
SpawnDelay:float = 1.5e3        # an exponent makes a float (1500.0)
Ready:logic = true
Grade:char = 'A'                # an ASCII character in quotes is a char (one byte)
Heart:char32 = '♥'              # any other character in quotes is a char32
Greeting:string = "Hello"       # string = []char
Smile:string = "{0u1F600}"      # a code point by number, inside a string
NoLimit:float = Inf
```

Integer division and the way back to `int`. The division is the failable part, so these are `<decides>` functions:

```verse
SplitLoot(Gold:int, Players:int)<decides><computes>:int =
    Floor(Gold / Players)       # rational -> int, parentheses, rounds toward -Inf

PagesNeeded(Items:int, PerPage:int)<decides><computes>:int =
    Ceil(Items / PerPage)       # rounds toward +Inf

ShowSplit(Gold:int, Players:int):string =
    if (Share := SplitLoot[Gold, Players]):
        "Each player gets {Share}"
    else:
        "Nobody to share with"
```

`int` to `float` is a multiplication by `1.0`; `float` to `int` is one of four rounding functions, called with square brackets:

```verse
HealthPercent(Health:int, MaxHealth:int)<decides><reads>:int =
    Ratio := (1.0 * Health) / (1.0 * MaxHealth)    # float division never fails
    Round[Ratio * 100.0]                           # fails when Ratio is NaN or Inf (MaxHealth = 0)
```

Strings: interpolation, concatenation, indexing and iteration by byte:

```verse
Banner(Name:string, Level:int, Speed:float):string =
    "{Name} (level {Level + 1}) moves at {Speed} m/s"    # a float prints with six decimals

Initial(Name:string)<decides><computes>:char =
    Name[0]

IsDigit(C:char)<decides><computes>:void =
    "0123456789".Find[C]

CountDigits(Text:string):int =
    var Count:int = 0
    for (C : Text, IsDigit[C]):
        set Count += 1
    Count

Shout(Text:string):string =
    Text + "!"
```

Your own `ToString` overload makes a type usable in `"{…}"`:

```verse
grid_pos := struct:
    X:int = 0
    Y:int = 0

ToString(P:grid_pos)<computes>:string =
    "({P.X}, {P.Y})"

Describe(P:grid_pos):string =
    "Spawned at {P}"
```

`logic` values are stored and queried; conditions are converted with `logic{}`:

```verse
door := class:
    var Locked:logic = false

    CanOpen(HasKey:logic)<decides><reads>:void =
        not Locked? or HasKey?

    Toggle():void =
        set Locked = logic{not Locked?}

IsRecord(Score:int, Best:int):logic =
    logic{Score > Best}
```

## Rules and edge cases

A type mismatch is 3509 at an initializer or argument and 3510 at a function result; the bullets cite one of the two.

### `int`

- Literal forms: decimal (`42`), hex with a lowercase `0x` and digits in either case (`0xDeAd`), and a prefix sign (`-17`, `+42`, `- -11`).
- **Never write leading zeros.** Creator projects compile as Verse language version 1, where `0123` is read as octal (83), with warning 2307 when the value differs from the decimal reading. `08` and `09` are read as `0`.
- A literal must fit in a signed 64-bit integer, `-9223372036854775808` to `9223372036854775807`; anything larger is 3555.
- No digit separators, binary literals or type suffixes: `1_000`, `0b1010`, `0X1F`, `10L` are 3101 ("unrecognized suffix"). `1,000` is two expressions, not a number.
- `X:nat` is 3506: there is no natural-number type. Use `int`.

### Integer overflow

- [BPVM] `int` arithmetic is signed 64-bit, and a result outside that range is a **runtime error**, not a failure: no failure context catches it. This applies to `+`, `-`, `*`, unary `-`, `+=`, `-=`, `*=` and `Abs` (logged as "A math intrinsic failed."), and to `Floor`/`Ceil` of `MinInt / -1`.

### `float`

- IEEE-754 double. A literal needs digits on both sides of the point (`1.0`, `0.5`); `1.` and `.5` are 3100. An exponent alone also makes a float: `1e10`, `2.5E-3`, `1.0e+3`.
- The only suffix is `f64` (`12.5f64`, `12f64`), and it changes nothing. `f32`/`f16` are 3552, a bare `f` is 3109, any other suffix is 3101.
- A literal beyond the largest double (about `1.7976931348623158e+308`) is 3554.
- There is no implicit `int` to `float`: `X:float = 1` and `Takes(1)` for a `float` parameter are 3509.
- `Inf` and `NaN` are built-in `float` values (`-Inf` is the negation); they need no `using`.

### `NaN`, `Inf` and zero

- `NaN = NaN` succeeds. There is a single `NaN`, so `X = NaN` is a valid NaN test.
- `NaN` is unordered: `NaN < X` and `NaN > X` fail for every `X`. `NaN <= NaN` and `NaN >= NaN` succeed, through equality.
- Zero has no sign: `0.0 = -0.0`, and `1.0 / -0.0` is `Inf`.
- Float arithmetic never fails and never raises: `1.0 / 0.0` is `Inf`, `-1.0 / 0.0` is `-Inf`, and `0.0 / 0.0`, `Inf - Inf`, `Inf * 0.0` are `NaN`. Float overflow gives `Inf`. `NaN` propagates through arithmetic.
- `X.IsFinite[]` fails for `NaN` and `±Inf` and returns `X` otherwise. Use it to validate a float before rounding it.
- Behavior of the math functions on special values (`Sqrt(-1.0)` is `NaN`, …): `verse-org.md`.

### `rational`

- There is no `rational` literal. The only source is `int / int`, which is `<decides>` and fails on a zero divisor.
- Values are exact and compared in lowest terms: `2/4 = 1/2`, `1/-3 = -1/3`, `4/2 = 2`.
- An `int` is accepted wherever a `rational` is expected (`R:rational = 5`, `Floor(5)`). The reverse is 3510.
- The whole operation set is `=`, `<>`, `Floor`, `Ceil` and use as a map key. There is no `+ - * /`, no unary minus, no `<`/`>` and no `ToString` for a `rational`: each is 3509. To compare `A/B` with `C/D`, cross-multiply the integers.
- There is no `rational` to `float` conversion. Compute in floats from the start: `(1.0 * A) / (1.0 * B)`.

### Numeric conversion

| From | To | Write | Brackets and effects | Rounding |
|---|---|---|---|---|
| `int` | `float` | `1.0 * N` | total | — |
| `int`, `int` | `int` | `Floor(A / B)`, `Ceil(A / B)` | the `/` is `<decides>` | toward −∞, toward +∞ |
| `int`, `int` | `int` | `Quotient[A, B]`, `Mod[A, B]` | `[]`, `<computes><decides>`, fail when `B = 0` | Euclidean: `0 <= Mod < Abs(B)` |
| `rational` | `int` | `Floor(R)`, `Ceil(R)` | `()`, `<computes>` | toward −∞, toward +∞ |
| `float` | `int` | `Floor[F]`, `Ceil[F]` | `[]`, `<reads><decides>` | toward −∞, toward +∞ |
| `float` | `int` | `Round[F]` | `[]`, `<reads><decides>` | nearest, ties to even |
| `float` | `int` | `Int[F]` | `[]`, `<reads><decides>` | toward zero |
| `int` | `rational` | nothing | subtype | exact |

- The four `float` functions fail on `NaN` and `±Inf`, and nothing else.
- Examples: `Floor(-7 / 2) = -4`, `Ceil(-7 / 2) = -3`, `Floor[-1.5] = -2`, `Ceil[-1.5] = -1`, `Int[-1.5] = -1`, `Round[0.5] = 0`, `Round[1.5] = 2`, `Round[2.5] = 2`, `Round[-1.5] = -2`.
- Wrong brackets are 3511 in both directions: `Floor[A / B]` (the rational overload cannot fail) and `Floor(F)` (the float overload can).
- `Round` and `Int` have no `rational` or `int` overload: `Round[A / B]`, `Int[A / B]` and `Int[Floor(A / B)]` are 3509. `Floor(A / B)` is already an `int`.
- `Floor(A / B)` is failable because of its `/`, even though `Floor` is not: at statement level in a function without `<decides>` it is 3512. Put it in an `if` condition or a `<decides>` function.
- The `float` functions carry `<reads>`, so calling one from a `<computes>` function is 3512. Declare the caller `<reads>` or wider.
- `Quotient[A, B]` equals `Floor(A / B)` only for `B > 0`: `Quotient[7, -2] = -3` but `Floor(7 / -2) = -4`. With a positive divisor, prefer `Quotient`/`Mod` when the result is an `int` anyway: no intermediate `rational`.
- Conversions that do not exist: `Float(N)`, `ToFloat(N)`, `ToInt(S)` (3506), any string to number parse, `char` to or from `int`, `char` to or from `char32`. `float(N)` and `int(C)` are 3509: a type name applied with `()` asserts a type, it does not convert.

### `logic`

- The values are `true` and `false`, lowercase only (`True` is 3506).
- A `logic` is not a condition. `if (Flag)`, `if (Flag and Other)` and `if (not Flag)` are 3513 ("expected an expression that can fail"): `if`, `and`, `or` and `not` work on failure, so query first: `if (Flag?)`, `Flag? and Other?`, `not Flag?`.
- A comparison is not a `logic`. `Done:logic = Score > 10` is 3512 plus 3509, because `Score > 10` yields `Score` or fails. Write `logic{Score > 10}`.
- `logic{…}` needs content that can fail: `logic{true}` is 3513, `logic{}` is 3660.
- `Flag = true` in a condition works (it is an equality test), but `Flag?` is the idiom.
- There is no `ToString` for `logic` and you cannot add one (see Interpolation and `ToString`).

### `char` and `char32`

- `char` is one UTF-8 code unit (a byte, 0 to 255). Literals: an ASCII character or escape in single quotes (`'a'`, `'\n'`), or `0o` plus one or two hex digits (`0o41` is `'A'`).
- `char32` is one Unicode code point. Literals: any non-ASCII character in single quotes (`'é'`, `'♥'`), or `0u` plus one to six hex digits up to `0u10FFFF` (`0u1F600`). A `0u` literal is a `char32` even for ASCII: `0u41` is not `'A'`.
- The quote form picks the type from the character, not from the context: `X:char = 'é'` and `X:char32 = 'e'` are both 3509. Write `0u65` for an ASCII `char32`.
- Prefixes are lowercase only (`0O41`, `0U41` are 3101). Surrogates (`0uD800` to `0uDFFF`) are 3110. A quote must hold exactly one character: `''` and `'ab'` are 3100.
- Operations: `=`, `<>`, map key, and `ToString(C)` for `char` only. No arithmetic (`C + 1` is 3509), no ordering (`'a' < 'b'` is 3509), no conversion to or from `int`, and none between the two types. A `char` never equals a `char32`: `'a' = 0u61` compiles and fails.
- Classify a `char` by membership: `"0123456789".Find[C]`.

### `string`

- `string` is an alias of `[]char`: `"abc" = array{'a', 'b', 'c'}`, and `""` is the empty array. `[]char32` is a different type and not a string.
- `.Length` is the byte count: `"José".Length = 5`, `"😀".Length = 4`. `S[I]` is failable and yields a `char`; `for (C : S)` visits bytes. Indexing a non-ASCII string cuts through characters.
- Concatenate with `+` and `set S += T`. Both operands must be strings: `S + 1` and `S + 'c'` are 3509 (use `"{S}{N}"`, or `S + array{C}`).
- Every array operation applies and returns a string: `S.Slice[1, 4]`, `S.Find['l']` (one `char`, giving its index), `S.ReplaceAll("-", "+")`, `Join(Strings, ", ")`, `Concatenate(A, B, C)`. See `containers.md` for the array methods and `verse-org.md` for the library.
- **That is the whole string library on 44.10.** There is no case conversion, trim, split, substring search, padding, or parsing of numbers. Write these over `[]char` yourself.
- Comparison is `=` and `<>` only, byte by byte and case sensitive. `"a" < "b"` is 3509. Two spellings of the same visible text (composed and decomposed accents) are different strings.
- Escapes, in strings and in `char` literals: `\t \n \r \" \' \\ \{ \} \< \> \& \# \~`. Any other escape (`\x41`, `\0`, `\a`) is 3100. `{` and `}` must be escaped. `<`, `>`, `&`, `#` and `~` may appear bare.
- `<#` inside a string literal opens a block comment: an unclosed one is 3100, and a closed one is removed from the string (`syntax.md`). For a literal `<#` escape the hash, `"<\#"`; `"\<#"` is 3100.
- A code point by number goes in braces: `"{0u1F600}"`, `"{0o41}"`. A quoted character works too: `"{'é'}"`.
- A long literal continues across lines through an empty interpolation: end a line with `{` and start the next with `}`. `{}` contributes nothing.
- Player-facing UI text is `message`, not `string`: `modules-access.md`.

### Interpolation and `ToString`

- `"{E}"` evaluates `E` and calls `ToString` on it. `E` is any expression: `"{Level + 1}"`, `"{Pad(Seconds)}"`, `"{if (Flag?) then "on" else "off"}"`.
- On 44.10 `ToString` exists for `int`, `float`, `char` and `string`, plus the types of modules you import that define one (`vector3` with `/Verse.org/SpatialMath`). Anything else in braces is 3509 "No overload of the function `ToString`": `logic`, `char32`, `rational`, options, arrays, maps, tuples, enums, classes, `any`.
- `ToString(F:float)` prints fixed six decimals: `"{1.5}"` is `"1.500000"`, `"{0.0000001}"` is `"0.000000"`. `NaN` prints `NaN`, infinities `Inf` and `-Inf`. For other formats, round to an `int` and build the text.
- `ToString(:float)` has the `<reads>` effect, so interpolating a `float` inside a `<computes>` function is 3512. The `int`, `char` and `string` overloads are `<computes>`.
- You can define `ToString(X:my_type)<computes>:string` for your own struct, class or enum, and `"{X}"` uses it.
- You cannot define one for `logic`, an option, an array or a map: 3532, because those parameter types are not distinct from `string` for overloading (`functions.md`). Format them with an expression or a differently named function.
- A failable expression in braces makes the whole string failable: `"{Scores[0]}"` needs a failure context (3512 otherwise).

### `void`, `any`, `true`, `false`

- `void` accepts any value: `F():void = 42`, `X:void = "s"`. A `void` function evaluates its body and discards the result; using that result as another type is 3510.
- `any` is the supertype of everything, and conversion to it is implicit: `X:any = 42`, passing an `int` to an `any` parameter. `any(42)` is the explicit form.
- Nothing comes back out of `any`: no `=` (3509), no map key (3509), no interpolation (3509), no cast (`int[V]` and `my_class[V]` are 3509), no use as another type (3510).
- A mixed literal or an `if`/`else` whose branches share no closer type is typed `any` (or `comparable` when all are comparable): `containers.md`, `types.md`.
- As types, `true` is the type whose only value is `false`, and `false` is the type with no values. `X:true = true` is 3509. You rarely write either.

### Equality across types

- **Compiles:** `=` and `<>` between any two `comparable` operands, even of unrelated types: `Count = 1.0`, `Name = 5`, `Opt = 5`, `'a' = 0u61`. No warning is given.
- **Does not compile (3509):** an operand that is not `comparable`: `any`, an instance of a class without `<unique>`, a function, a `weak_map`, a generator, or a container of those (`classes.md`, `types.md`).
- **Always fails at runtime:** values of different kinds. `0 = 0.0`, `"5" = 5`, `'a' = "a"`, `option{1} = 1`; the matching `<>` always succeeds. Convert first: `1.0 * Count = 1.0`, `Opt? = 5`.
- **Equal across types:** an `int` and a `rational` of the same value (`2 = 4/2`); a tuple and an array with the same elements; and all empty values.
- **Empty values are one value.** `false`, `()`, `array{}`, `map{}`, `""`, an empty option and a `void` result all equal each other. `0`, `0.0` and `option{false}` are not empty.
- `false` is accepted where an empty array or option is expected (`A:[]int = false`), but not for a map: `M:[string]int = false` is 3509. Write `map{}`.

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `X:float = 1` | 3509: `1` is an `int` | `X:float = 1.0` |
| `Speed + 1`, `Count / 2.0` | 3509: no `int`/`float` mixing outside `*` (`operators.md`) | `Speed + 1.0`, `(1.0 * Count) / 2.0` |
| `Avg:int = Total / Count` | 3509: the result is a `rational` | `Floor(Total / Count)` in a failure context |
| `Mid := Floor(A / 2)` in a plain function | 3512: the division can fail | `if (Mid := Floor(A / 2)):` or a `<decides>` function |
| `Floor[A / B]` | 3511 | `Floor(A / B)` |
| `Floor(Speed)`, `Round(Speed)` | 3511 | `Floor[Speed]`, `Round[Speed]` |
| `Int[Floor(A / B)]`, `Round[A / B]` | 3509: no `rational` or `int` overload | `Floor(A / B)` |
| `Float(N)`, `ToFloat(N)`, `float(N)` | 3506, 3506, 3509 | `1.0 * N` |
| `Port := 0123` | reads as octal 83, with warning 2307 | `Port := 123` |
| `1_000`, `0X1F`, `0b101` | 3101 | `1000`, `0x1F`, a decimal or hex literal |
| `Limit := 1,000` | compiles: binds `1`, then evaluates `000` | `1000` |
| `1.`, `.5`, `1.0f` | 3100, 3100, 3109 | `1.0`, `0.5`, `1.0` |
| `True`, `False` | 3506 | `true`, `false` |
| `if (IsReady)` | 3513: a `logic` cannot fail | `if (IsReady?)` |
| `Done:logic = Score > 10` | 3512 and 3509 | `Done := logic{Score > 10}` |
| `"Score: " + Score` | 3509 | `"Score: {Score}"` |
| `"Locked: {Locked}"` with a `logic` | 3509: no `ToString(:logic)` | `"Locked: {if (Locked?) then "yes" else "no"}"` |
| `"Use {braces}"` for literal braces | 3506: `braces` is read as an expression | `"Use \{braces\}"` |
| `Name < Other` on strings or chars | 3509: no ordering | compare by your own key |
| `C + 1` on a `char` | 3509 | no `char` arithmetic on 44.10 |
| `X:char = 'é'` | 3509: `'é'` is a `char32` | `X:char32 = 'é'`, or keep it in a `string` |
| `Count = 1.0` with an `int` | compiles, never succeeds | `Count = 1` |
| `"{Speed}"` in a `<computes>` function | 3512: `ToString(:float)` reads | make the function `<reads>` |

## Not available to creators

- [VVM] Integers beyond 64 bits: arithmetic is arbitrary precision; creator code runs on BPVM.
