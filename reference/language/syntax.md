# Syntax

How Verse source text is read: expressions and sequencing, the three block forms, indentation and line continuation, comments, identifiers and reserved words, qualifier syntax, and the order of definitions and evaluation. Operators and precedence are in `operators.md`, `var`/`set` and the no-shadowing rule in `mutability.md`, each control construct in `control-flow.md`.

## Mental model

**There are no statements.** Every construct is an expression with a value: `if` yields the branch it took, `for` yields an array of its body values, a block yields its last expression, and a definition (`X := 5`) or a `set` yields the value it stored. A function body is a block, so its result is simply what comes last; `return` exists only to leave early. Anything can therefore sit wherever a value is expected, and the classic bug is no longer a missing `return` but a last line that is not the value you meant.

**One shape, three spellings.** `if`, `for`, `loop`, `case`, `class`, `module`, `array`, `option`, `spawn`, `using` and the rest all share one shape: a name, an optional parenthesized part, and a *block*. A block can always be written `{ … }`, as `:` followed by an indented region, or as `. ` followed by one expression. A spelling you have not seen before (`using. Assets`, `spawn. Run()`, `Slots := array:`) is therefore almost certainly valid; pick by readability, not by construct.

**Layout is syntax.** A newline ends an expression unless the line is visibly unfinished: it ends in an operator, a comma or an open bracket. The parser does not look at the next line to decide whether this one continues, so binary operators go at the end of a line, never at the start of the next. Indentation decides which block a line belongs to, and it is measured against the physical line that opened the block.

**Separators carry meaning.** Newline and `;` sequence expressions (the value is the last one); `,` collects values into a tuple or an argument list. Parentheses only group; the comma makes the tuple.

**Definitions are unordered, evaluation is ordered.** At module and class scope the order of definitions does not matter: a function can use a function, type or constant defined later or in another file. (44.10 has one exception, for parametric types and type aliases; see Rules.) Inside a body, code runs top to bottom and left to right, and a local name exists only below its definition.

## Core forms

Control constructs, blocks and definitions are all values:

```verse
RankLabel(Score:int)<computes>:string =
    if (Score > 90) then "gold" else if (Score > 70) then "silver" else "bronze"

DoubledScores(Scores:[]int)<computes>:[]int =
    for (Score : Scores):
        Score * 2

TeamTotal(Kills:int, Assists:int)<computes>:int =
    Weighted := block:
        Raw := Kills * 3
        Raw + Assists
    Weighted                           # the last expression is the result
```

The three block spellings, shown on `if`; a function body after `=` is the indented form:

```verse
Heal(Amount:int)<transacts>:void = {}
ShowWarning()<transacts>:void = {}

Regenerate(Health:int)<transacts>:void =
    if (Health < 20). Heal(5)          # dot-space: one expression on the same line
    if (Health < 20):                  # colon + newline: indented block
        Heal(5)
        ShowWarning()
    if (Health < 20) { Heal(5) }       # braces, inline
    if (Health < 20) {                 # braces, multi-line
        Heal(5)
        ShowWarning()
    }
```

A head with several clauses is itself a block (`if:`/`then:`/`else:`, `for:`/`do:`), one clause per line:

```verse
FirstTwoSum(Values:[]int)<computes>:int =
    if:
        A := Values[0]
        B := Values[1]
    then:
        A + B
    else:
        0

PositiveSquares(Values:[]int)<computes>:[]int =
    for:
        V : Values
        V > 0
    do:
        V * V
```

The same spellings on `using`, definitions, builders and construction:

```verse
using { loadout }                      # also `using. loadout`, or `using:` + an indented path
loadout := module:
    StartingAmmo<public>:int = 30

weapon_kind := enum { Rifle, Shotgun }
weapon := class:
    Kind:weapon_kind = weapon_kind.Rifle
    Ammo:int = StartingAmmo

MakeLoadout()<transacts>:[]weapon =
    array:
        weapon{}
        weapon{Kind := weapon_kind.Shotgun, Ammo := 8}
        weapon:
            Kind := weapon_kind.Rifle
            Ammo := 60

AmmoByName()<computes>:[string]int =
    map:
        "rifle" => 30
        "shotgun" => 8
```

Line continuation: operators trail the line; `then`/`else` and `.Member` may start one:

```verse
Damage(Base:float, Multiplier:float, Bonus:float)<computes>:float =
    Base *
        Multiplier +
        Bonus

Saturate(Value:float)<computes>:float =
    if (Value < 0.0) then 0.0
    else if (Value > 1.0) then 1.0
    else Value

SquadSize(Names:[]string)<computes>:int =
    Names
        .Length

CanBuy(Gold:int, Price:int, Stock:int)<computes>:logic =
    logic:
        Gold >= Price
        Stock > 0
```

The three comment forms:

```verse
# line comment
Speed:float = 600.0 <# inline block comment #> * 2.0
<# block comment,
   may span lines and <# nest #> #>
<#>
    indented comment: the rest of the marker's line and
    every following line indented deeper than it
MaxSpeed:float = 1200.0
```

Qualifiers `(Qualifier:)Name` say which scope a name belongs to:

```verse
using { tuning }
tuning := module:
    Limit<public>:int = 8

base_unit := class:
    Describe()<computes>:string = "unit"

scout := class(base_unit):
    Describe<override>()<computes>:string = (super:)Describe()   # the inherited implementation
    (scout:)Range:int = 4                                         # member qualified by its class
    Reach()<computes>:int = (scout:)Range

Cap()<computes>:int = (tuning:)Limit                              # member of a module

Bonus(Amount:int)<computes>:int =
    (local:)Extra:int = 2                                         # function-local definition
    Amount + (local:)Extra

rarity := enum:
    Common
    (rarity:)final                                                # reserved word as an enumerator
```

Grouping, tuples and sequences:

```verse
Shapes(A:int, B:int)<computes>:int =
    Grouped := (A + B) * 2             # parentheses group
    Pair := (A, B)                     # a comma makes a tuple
    Sequenced := (A; B)                # `;` sequences: the value is B
    Grouped + Pair(0) + Pair(1) + Sequenced
```

## Rules and edge cases

### Expressions and sequencing

- A block's value is its last expression; earlier expressions run for their effects and their values are dropped. A body that ends in a definition returns the defined value.
- A `:void` function accepts any last expression and discards its value.
- Definitions and assignments are expressions: `A := (B := 4) + 1` defines both, `Z := W := 10` and `set Y = set X = 5` chain right to left, `D := (set C = 7)` is 7.
- Newline and `;` are the same sequencer: `A(); B()` fits on one line and a trailing `;` is allowed (`;;` is 3100).
- `;` and newlines sequence inside parentheses too: `F(Note(); 42)` runs `Note()` and then calls `F(42)`, and arguments spread over lines still need commas, otherwise only the last line is passed (typically 3509).
- `,` binds tighter than `;`/newline: `array{1, 2; 3}` has two elements, the tuple `(1, 2)` and `3`. An indented block of `1, 2, 3` after `:=` is the tuple `(1, 2, 3)`.
- In definition lists (class, struct, module, enum bodies) `,`, `;` and newline all separate definitions, but mixing `;` and `,` in one list is an error (3560 "Expected definition but found tuple value" in a class body, 3546 in an enum).
- A line cannot start with `{`. As the first line of an indented block it is 3100 (vErr:S88 "Expected expression, got "{" in indented block"): an indented `then:` whose only line is `{}`. Write the empty block inline (`then {}`, `if (…) {}`). After another expression it attaches to that expression as its block (`G()` then `{}` is read as `G(){}`: 3545/3547).
- `{ … }` is an expression only where a block is expected: after `:=`, `=`, `=>`, `else` or a construct's head. For a standalone compound or do-nothing expression write `block:` or `block {}`.

### Block forms

- Constructs that take a block, each in all three forms: `if`/`then`/`else`, `for`/`do`, `loop`, `case`, `first`, `block`, `defer`, `option`, `logic`, `array`, `map`, `sync`, `race`, `rush`, `branch`, `spawn`, `profile`, `using`, `class`, `struct`, `interface`, `enum`, `module`, `type`, and object construction (`point{X := 1}`, `point:` + indented fields, `point. X := 1`).
- The right side of `=` and `:=` may be an indented block or a `{ … }` block.
- **Dot form:** `.` followed by a space, then exactly one expression. `if (C). A(); B()` runs `B()` unconditionally. Without the space it is member access: `if (C).Run()` is 3100.
- Dot forms chain and nest: `if (A). X else. Y`, `for (X : Xs). if (X > 0). Use(X)`.
- **Colon form:** the `:` must end its line (a trailing comment is fine). `if (C): X` on one line is 3100 `Expected block, got ":" following "if"`.
- After other heads a one-line colon is read as a type annotation and the errors mislead: `for (X : Xs): F(X)`, `loop: F()`, `block: F()` and `array: 1` are 3514 "Cannot use reserved identifier `for`…" plus 3547; `else: F()` and `c := class: X:int = 0` are 3560 with 3549.
- **Brace form:** inline or multi-line. The `{` may sit on the line after the head, because a line starting with `{` continues the previous one.
- Forms mix freely inside one construct: `if (A) { X() } else:` + an indented block.
- `{}` is the empty block: `F():void = {}`, `else {}`, `_ => {}`.
- A `case` arm body after `=>` is one expression, a `{ … }` block, or an indented block on the following lines.
- The dot form cannot hold `=>` pairs: `map. 1 => "a"` is 3502.

### Indentation and line continuation

- A line belongs to a block when it is indented deeper than the line that opened the block; the first line that is not ends it. Lines of one block need not align with each other. Blank and comment-only lines are ignored.
- **The reference is the physical line holding the `:`.** With a head split over lines, a body indented like the head's last line is *outside* the block: the construct gets an empty body and the "body" always runs, with no error or warning.

  ```verse
  Use(X:int)<transacts>:void = {}
  Trap(A:int, B:int)<transacts>:void =
      if (A > 0 and
          B > 0):
          Use(A)                         # NOT in the if: runs unconditionally
  Safe(A:int, B:int)<transacts>:void =
      if (
          A > 0 and
          B > 0
      ):
          Use(A)                         # deeper than the line holding `):`
  ```

  The `if:`/`then:` and `for:`/`do:` block heads and the brace form avoid the trap entirely.
- A function signature split over lines needs its body deeper than the line holding the `=`; otherwise 3104 "Dangling `=` assignment".
- Indent with spaces. Indentation is compared character by character, so a line that has tabs where the block's opening line has spaces is 3100 "Expected expression, got tab in indented block".
- A line continues when it ends with a binary operator (`+ - * /`, a comparison, `and`, `or`, `..`, `:=`, `=`), a comma, or an unclosed `(`, `[` or `{`. The continuation may use any indentation inside the current block.
- A line that *starts* with `.Member`, `{`, `then`, `else` or `do` continues the previous expression. So does one starting with `>` (read as a comparison); never begin a line with `>`.
- A leading binary operator does not continue the previous line. `+ B` and `- B` compile as a separate unary expression: `Total := Base` then `+ Bonus` leaves `Total = Base`, silently (after `return` it shows as warning 2000 "Unreachable code"). `* B` is 3101; `and B`, `or B`, `= B` and `< B` are 3100.
- `.Member` at the start of a line binds to the innermost preceding expression. After `Y := for (N : Arr). N` it applies to `N`; parenthesize the `for` to apply it to the array.
- A line starting with `(` or `[` begins a new expression: a call or index cannot be split before its bracket (`Arr` then `[0]` is 3100).
- No trailing commas: `F(A, B,)`, `array{1, 2,}` and `point{X := 1,}` are 3100.

### Comments

- `#` to end of line; `<# … #>` inline or multi-line, nestable; `<#>` comments the rest of its line and every following line indented deeper than the marker's line.
- Comment markers are recognized everywhere, including inside string literals. A complete `<# … #>` inside a string is removed from it, without a diagnostic: `"a<#x#>b"` is `"ab"` (measured on a 44.10 Launch Session). Keep comments outside string literals.
- An unbalanced marker in a string or a line comment is a syntax error: `"a<#b"` and `# see <# here` are 3100 "Block comment … never ends" (in a line comment the block comment runs on until a later `#>`); `"a#>b"` and `# done #>` are 3100 "Ending "#>" is outside of block comment".
- A lone `#` in a string is literal (`"a # b"` has five characters), and so is `<#>` (`"a<#>b"`).
- To put the markers in a string, escape the `#` (`"<\#"`) or both characters (`"\<\#"`, `"\#\>"`). `"\<#"` is 3100.
- `// …` is 3100 "Use # for line comment, not //"; `/* … */` is 3100.

### Identifiers and reserved words

- An identifier is an ASCII letter or `_` followed by letters, digits and `_`. Case-sensitive (`x` and `X` are different names). No Unicode letters (3100), no leading digit (3101), no hyphen.
- `_` alone is not a name. It is the `case` wildcard and the placeholder in function types (`type{_(:int):int}`); defining it (`_ := 1`, `for (_ : Xs)`) is 3514. Use a `_`-prefixed name such as `_Item`. An unnamed parameter is `F(:int)`.
- **Keywords** cannot be used as names: `if then else do in is not and or var set return break where with`. Doing so is normally a 3100 syntax error, and a syntax error (3100–3104) is reported alone: nothing else in that source is analyzed until it is fixed.
- **Reserved but not implemented** (same rule; writing them is an error, they do nothing): `continue` and `yield` (3101 "reserved for future use"), `const`, `mutable`, `catch`, `until` (3100), `alias`, `ref` (3101 "…operator is unimplemented"), `live` (3100 as a name; the `live X:t` and `var live X:t` forms are 3506).
- **Reserved definition names** are rejected with 3514 "Cannot use reserved identifier … as definition name" in every definition position: type, function, parameter, local, field, enumerator. They matter mostly for `snake_case` type and enumerator names:
  - words kept for future use: `as assert await bag batch collection element embargo ensure find fold function given guard implies instance invariant known last let markup over permutation provided random repeat sequence subclass syntax trait truth try union upon verify when while backslash covariant contravariant`
  - construct names: `array block branch case class defer enum first for generator import interface local loop map module option profile race rush spawn struct subtype super sync tuple type using external castable_subtype concrete_subtype`
  - type names: `any false true void logic int float string char32 persistable nat` and the sized forms `int8`…`int64`, `nat8`…`nat64`, `float16`…`float128`, `char8`, `char16`, `string8`…`string32`
  - specifier words: `abstract final native open closed scoped constructor computes transacts decides suspends reads writes allocates converges varies abstracts fails succeeds throws interacts introspects iterates intrinsic native_callable`, plus `Self`
- The reservation is case-sensitive: `Element`, `First` and `Open` are ordinary names, so `PascalCase` values are never affected.
- An enumerator may use a reserved word when qualified by its enum: `(rarity:)final`, read as `rarity.final`. Qualifying does not rescue other definitions (`(c:)element:int` is still 3514).
- `nat` is a reserved name but not a type: `X:nat` is 3506.
- Names that are defined rather than reserved fail under the no-shadowing rule instead (3532): `char`, `comparable`, `rational`, `weak_map`, `Inf`, `NaN`, specifier names such as `public`, `private`, `unique`, `override`, and every `/Verse.org/Verse` name (`Max`, `Min`, `Abs`, `Log`, …). See `mutability.md`.

### Qualifiers

- `(Qualifier:)Name` is written in front of a name at its definition and at its uses. The qualifier is a module (by name, alias or path), a class, interface or enum, `local` or `super`.
- What each qualifier selects, the rule that a qualifier does not import (3506) and ambiguity (3588): `modules-access.md`. Qualifiers as the way around a forced name clash: `mutability.md`.

### Definition order and evaluation order

- Module-scope functions, types and constants, and the members of a class, can be used before the line that defines them and from other files of the module. One exception on 44.10: a parametric type or a type alias must be defined before the first type position that uses it (3502; `types.md`).
- A local must be defined above its use: `Y := X + 2` followed by `X := 3` is 3506 "Unknown identifier".
- A module-scope constant's initializer may read another module-scope constant only if that one is defined earlier in the same file (or belongs to a different module); otherwise 3502 "Accessing a variable from the initializer of a variable that precedes it…". Function bodies can read any of them.
- Which fields a class field default may read is in `classes.md`.
- Evaluation follows the text: sequenced expressions top to bottom, operands left to right, call arguments in the order written (named arguments too).

### Grouping and tuples

- `(X)` is grouping and has the type of `X`; `(X, Y)` is a tuple; `()` is the empty tuple. There is no one-element tuple literal: `(X,)` is 3100.
- `(A; B)` evaluates `A`, then yields `B`.
- `Name := A, B` inside a block is two expressions, `Name := A` and `B`; parenthesize to bind a tuple.
- Tuple types, indexing and expansion into arguments are in `containers.md`.

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `if (Ready?): Start()` | 3100 `Expected block, got ":" following "if"` | `if (Ready?). Start()` or `if (Ready?) { Start() }` |
| `for (X : Xs): Use(X)` | 3514 "reserved identifier `for`" + 3547: the colon became a type annotation | `for (X : Xs). Use(X)`, or the body on the next line |
| `Total := Base` newline `+ Bonus` | Compiles; `Total` is `Base` and `+ Bonus` is discarded | End the first line with `+` |
| `if (A > 0` newline `and B > 0):` | 3100 `Unexpected "B" following expression` | End the first line with `and` |
| `if (A and` newline `B):` with the body indented like `B):` | Compiles; the body is outside the `if` and always runs | `if:` / `then:`, or put `):` on its own line at the `if`'s indentation |
| `if (C). A(); B()` | `B()` runs unconditionally | A `:` or `{}` block |
| `G()` newline `{}` as a do-nothing line | 3545/3547: the braces attach to `G()` | `block {}` |
| `continue` | 3101 "'continue' is reserved for future use"; the file does not parse | A `for` filter, or `if` around the rest of the body (`control-flow.md`) |
| `element := class:` / `first := Arr[0]` / `F(instance:int)` | 3514 "Cannot use reserved identifier" | `grid_element`, `First`, `Instance` |
| `status := enum { open, closed }` | 3514 "Enumerator `open` aliases a reserved identifier" | `(status:)open`, or other names |
| `for (_ : Items)` | 3514 on `_` | `for (_Item : Items)` |
| `"Press <# to open"` | 3100 "Block comment beginning at "<#" never ends" | `"Press \<\# to open"` |
| `// note`, `/* note */` | 3100 | `# note`, `<# note #>` |
| `Spawn(Pos, Rot,)` | 3100: no trailing commas | `Spawn(Pos, Rot)` |
| `Y := X + 2` above `X := 3` | 3506 "Unknown identifier `X`" | Define `X` first |
| `(tuning:)Limit` without `using { tuning }` | 3506 | Add the `using`, or write `tuning.Limit` |

## Not available to creators

- Function literals (lambdas) such as `(X:int) => X + 1`: 3502 "Function literals are not yet implemented".
- Live-variable syntax (`live`, `await`, `upon`, `when`, `batch`): the words are reserved, the feature is unreleased.
