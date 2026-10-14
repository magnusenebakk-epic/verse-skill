# Verse Language Reference

Core language: types, literals, variables, operators, functions, classes, modules, advanced types. For effects/failure/concurrency see `effects-failure-concurrency.md`. For the `/Verse.org` native API see `verse-org.md`. For the Scene Graph object model see `../apis/scene-graph.md`.

**VM:** creator Verse runs on **BPVM** (42.30–44.00). `[VVM]` notes describe VerseVM for background only. For creators, nested functions/closures (3502) and `live`/`await`/`upon`/`when`/`batch` (3506) are rejected on **every** VM, and `union` doesn't exist on BPVM.

## Block syntax (3 interchangeable forms)

```verse
if (X). DoThing()          # dot-space: single expression, same line
if (X):                    # colon: MUST be followed by a newline —
    DoThing()              #   opens a multi-line indented scope
    DoOther()
if (X) { DoThing() }       # braces: inline or multi-line
```

These are three spellings of a **block argument**, and every macro-style construct takes one — not just control flow. The full set: `if`/`else`, `for`, `loop`, `case` arms, `sync`/`race`/`rush` arms, `spawn`/`branch`, `option`/`logic`/`block`/`defer`, **`using`**, `profile`, literal builders (`array`/`map` — e.g. `Slots := array:` with one element per line), and definition bodies (function `=`, `class`, `module`, `interface`, `enum`). So `using { Item_Assets }` = `using. Item_Assets` = `using:` + an indented path on the next line (one path per `using`, in every form), and `spawn{F()}` = `spawn. F()`. **Form rules:** `. ` holds exactly one expression on the same line; `:` only works when followed by a newline (it creates the multi-line indented scope — `macro: Expr` inline is not the colon form); `{}` works inline or across lines. `=` can be followed by an indented block:

```verse
F(X:int):int =
    Y := X * 2
    Y + 1                  # last expression is the return value
```

**Line continuation:** a line continues only if it ends with a binary operator, comma, or open delimiter. **Infix operators must *trail* the previous line, not lead the next** (opposite of Python/Swift):

```verse
X := A +        # OK
    B
if (P and       # OK
    Q): ...
Y := Arr        # WRONG: `.Length` on next line parses as a new expression
.Length
```

## Comments

```verse
# line comment
<# block comment — may span
   multiple lines #>            # (block comments nest)
<#> everything from here to the end of this indented region is a comment
    still commented (indented under the <#>)
```

Three forms: `#` line, `<# … #>` block (nestable), and `<#>` **indented block** (comments the whole indented region that follows). **Comments are stripped inside string literals too** — `"a<#x#>b"` evaluates to `"ab"` (surprising; escape `<` as `\<` if you need a literal `<#`).

## Reserved words

Cannot be used as identifiers: `break catch const continue do else if in is not return set then until var where with yield alias live mutable ref nat`, plus the type/container built-ins `type comparable subtype array map tuple option weak_map`. Some (`alias const mutable yield continue with catch until`) are **reserved but not yet implemented** in BetaVerse — the compiler rejects them as names but they do nothing. This is why `continue`/`const` "don't work": writing `continue` is a parse error (3101 "reserved for future use") that fails the **whole file**. `nat` is reserved but is **not a type** (`X:nat` is 3506; naming something `nat` is 3514).

## Types & literals

Primitives: `int` (64-bit; overflow is a runtime error on BPVM, i.e. for all creator Verse; VVM is bigint), `float` (IEEE-754; `1.0` needs the decimal; `Inf`, `-Inf`, `NaN`; note `NaN = NaN` is **true** in Verse), `rational` (no literal — produced by `int/int`; no arithmetic operators yet — convert via `Floor`/`Ceil`), `logic` (`true`/`false`, lowercase only), `char`/`char32` (`'a'`, `'😀'`), `string` (`= []char`; `"value: {X}"` interpolation calls `ToString`; length is **bytes**), `void`, `any`, `true`, `false`.

```
42  -17  +42  0xDeAd   # int — lowercase 0x only, hex DIGITS may be mixed case; 1_000 invalid
0123                   # == 123, NOT octal (no octal literals); - -11 (spaces ok) is valid
3.14  1e10  2.5E-3     # float — e/E, optional exponent sign; 1. and .5 invalid; f16/f32 suffix unsupported
"hi {Name}"            # string interpolation; "{0u1F600}" interpolates a code point
'a'   '\n'   0o41      # char (1 byte): 0oXX = exactly 2 hex digits, lowercase 0o only
'😀'  0u1F600          # char32: 0uXXXXXX = up to 6 hex digits, lowercase 0u only
true  false            # logic
```

- **Escapes** (in strings/chars): `\t \n \r \" \' \\ \{ \} \< \> \& \# \~`.
- **char literals reject Unicode surrogates** (U+D800–U+DFFF) at parse time; non-characters U+FFFE/U+FFFF are allowed.
- **`any` is special:** the top type has **no equality**, **cannot be a map key**, and needs an **explicit wrap** — `X:any = any(42)`, not `X:any = 42`.
- **No `typeof` operator.** A value belongs to *every* type that characterizes it (`3` is an `int`, a `rational`, a `comparable`, a refinement like `positive`, …); types just describe values, and equality is by value (extensional).

**Type hierarchy:** `any` (top) ⊃ primitives/classes/interfaces/structs/enums/containers ⊃ `false` (bottom, uninhabited). `comparable` = supertype of all `=`/`<>`-comparable types; `persistable` = serializable types. Both `comparable`/`persistable` are usable as **parameter types** directly (`F(A:comparable)`). Numeric subtyping: `int` <: `rational` (`rational` is arbitrary-precision); there is no `nat` type. `true` is the unit type whose only value is `false`. There's also a `path` type for `/…`-style path literals.

**Lenient evaluation:** Verse is **neither lazy nor strict** — every subexpression runs as soon as its inputs are ready, so definitions can be used before they textually appear (`X + 2, X := 3` is valid). Field defaults are the exception: a later field is never readable from a default, on any VM (see Classes). This is *not* laziness: an unused binding still evaluates (`X := loop<>; 3` does not skip the loop). Ordering is observable only through **effects** — effectful ops (`set`, signals) keep their written order, while pure `<computes>` work may be reordered or run early.

**Containers:**

| Type | Syntax | Construct | Access |
|---|---|---|---|
| Array | `[]t` | `array{1,2,3}` | `A[i]` (failable), `A.Length`, `A + B`, `A.Slice[i,j]` |
| Map | `[k]v` | `map{"a"=>1}` | `M[k]` (failable), `for (K->V : M)`, `set M[k]=v` |
| Tuple | `tuple(t1,t2)` | `(a, b)` | `T(0)` **parens, compile-time, never fails**; **no destructuring** |
| Option | `?t` | `option{v}` or `false` | `O?` (failable unwrap), `O? or Default`, `O?.Field` |
| Generator | `generator(t)` | (from `Find*` etc.) | lazy, single-iteration, `for`-only; take one with `first{...}` |

- **Array methods return a *new* array**; the failable ones (`<decides>`, call with `[]`): `Find[Elem]:int` (index), `Remove[Index]`, `RemoveFirstElement[Elem]`, `ReplaceElement[Index,New]`, `Insert[Index,Elem]` (valid `0<=Index<=Length`); the total ones: `RemoveAllElements[Elem]`, `ReplaceAllElements`, `ReplaceAll[Pattern,Repl]`. **`.Slice[I,J]` end index J is exclusive.** Mixed element types infer to the **join**: the most-derived common superclass if it implements all the shared interfaces, else the single shared interface, else `comparable` (if all are) or `any` — `array{1, 2.0}` is `[]comparable`, two shared interfaces give `[]any`; the expected type does **not** steer it (annotate or upcast elements); jagged arrays allowed; a `tuple(int,int)` coerces to `[]int`.
- **Map**: `k` must be `comparable` (`logic`/`int`/`float`/`char`/`string`/enums/`<unique>` classes/comparable structs & tuples; **not** arrays-except-`string`, maps, `:void`, `:true`, `type`, functions, plain classes, interfaces). **Iteration is insertion order.** `for (V : M)` (single binder) iterates **values**. `ConcatenateMaps(M1,M2)` — later map wins on key collision. Map **equality includes insertion order** (`map{0=>"a",1=>"b"} <> map{1=>"b",0=>"a"}`); in a literal with duplicate keys, position comes from the first, value from the last. Float keys: `-0.0 = +0.0`; `NaN` works as a key.
- **Variance:** arrays & generators covariant; **maps covariant in both key and value**, and `[k]v <: weak_map(k,v)` (not the reverse); **function params contravariant, returns covariant, effects invariant**. A `var` field is invariant.
- `weak_map(k,v)` — restricted map (not iterable, no `.Length`, observe only by known key); its main use is **module-scope global state**. A module-scope `var` must be a `weak_map` keyed by `player` or `session` (keys carrying `<module_scoped_var_weak_map_key>`). Only a module-scope `var weak_map` keyed by **`player`** (`<persistent>`) needs a `persistable` value type; `session`-keyed ones take any value type, and weak_map class fields/locals have no persistable requirement. **Persistent var limit** (player-keyed only, counted per project): **4** `[42.30]`, **6** `[4300+]`; at the limit at least one value type must be a class; `[4300+]` at most 3 may have a non-class value type. Can't work around it with a plain `var` or an `<allocates>` constructor. Partial update: `set PlayerData[P].Score = N`.
- **Tuple**: `T(0)` index must be a **literal** (compile-time). `()` is the empty tuple; `(X)` is *grouping*, not a 1-tuple — there is **no 1-tuple literal** (use `T:tuple(int) = array{5}`). Auto-expands into call arguments.
- **Option**: `option{1;2}?` = 2 (sequenced, last), `option{1,2}?` = a tuple. **Nested options do NOT collapse** — `option{option{X?}} <> option{X?}` and `??t` is a valid distinct type.

**Gotchas:** cross-type `=`/`<>` compiles (via `comparable`) but `0 = 0.0` **always fails** at runtime, so `<>` always succeeds; no implicit numeric conversion — only `*` mixes `int` and `float` (either order → `float`), so `1.0 * N` goes int→float (there is **no `Float()`/`ToFloat()`**); `false = () = array{} = map{}` (empty values equal `false`).

## Variables & mutability

```verse
X := 42            # immutable binding (type inferred)
Y:int = 42         # immutable, explicit type
var Z:int = 0      # mutable (explicit type required; must have initial value)
set Z = 10         # mutation (the `set` keyword is required)
set Z += 1         # compound assignment
```

- **Immutable by default.** `var` declares a mutable cell; `set` mutates it.
- **Reading a `var` returns an immutable snapshot** ("freeze"); `Y := X` copies. **Setting deep-copies** ("melt"). Exception: class references copy the *pointer* (shared mutability).
- **Deep mutability:** `var X:[]int` makes every nested level mutable.
- `set L = R`: **R must succeed** (no failable projection on the RHS). For self-referential updates use compound assignment: `set Arr[I] -= V` (not `set Arr[I] = Arr[I] - V`).
- Module-scope: type annotations required (no `:=`); mutable module state must be a `weak_map`.
- **`var` is an expression** returning its value: `X := (var Y:int = 42)` binds `X = 42`. `X := E` desugars to an existential binding + unification (`exists X. X = E`). **`set` is an expression** too, valued as its RHS: `set Y = set X = 5` sets both, `Z := (set X = 7)` gives 7; a bare `set X` (no `=`) is 3682.
- **No shadowing.** Defining a name already visible from the scope is 3532 at the new definition — Verse.org functions (`Round`, `Abs`), module members, the project/submodule names, `using` imports (and their submodules), asset-folder modules, parameters, outer locals, `for` variables, enclosing-class fields/methods. 3588 "Ambiguous identifier" is the **use-site** error. Redefining a `var` in the same scope is 3653 (you meant `set`). Allowed: reuse in sibling scopes, `(local:)X` when uses are also `(local:)X`, qualified members (`(c:)G`), overloads with distinct parameter types, names that aren't visible/accessible.
- **Explicit pointers** underlie `var`/`ref`: `New(t)(Init)` `<allocates>` a cell → `^t`; `Ptr^` reads it (`<reads>`); `set Ptr^ = V` writes (`<transacts>`). `var`/`ref` are implicitly-dereferenced pointers over this layer.
- **Avoid side effects inside an index expression** (`A[set A[1]=13; 1]`) — L-expression evaluation order differs between `[BPVM]` and `[VVM]`.
- `[VVM]` adds `ref` (alias without copy) and `var ref` (rebindable alias). Reactive **live variables** (`var live`, `when`, `upon`, `await`, `batch`) are rejected for creators on every VM (3506 "Unknown identifier") — background in `effects-failure-concurrency.md`.

## Operators (by precedence, high→low)

`. [] () {} ?` → prefix `- + not` → `* /` → binary `+ -` → `< <= > >=` (chainable, right-assoc) → `= <>` → `and` → `or` → `..` → `:= =`.

- **Arithmetic:** `+ - *` keep type; **`int / int → rational` and `/` is `<decides>`** (fails on 0 divisor). `+` concatenates strings/arrays. `Mod[a,b]` and `Quotient[a,b]` are `<decides>` functions (call with `[]`). **Mixed `int`/`float`: only `*` mixes** (`N * 0.5`, `0.5 * N` → `float`). Everything else needs the SAME numeric type: `+ - /` and `< <= > >=` in either order, and `+= -= *=` in either direction (incl. `set F *= I`), are 3509 — `Count / 10.0` with an int Count is a compile error, not a conversion; write `(1.0 * Count) / 10.0`. `/=` exists only for `float` (`set I /= 2` fails even with two ints, since `int / int` is a `<decides>` rational).
- **Comparison:** failable; **return the left operand on success** (`(1 < 2) = 1`); chainable (`0 <= x <= 100`). Ordering (`< > <= >=`) only for `int`/`float`/`rational` — **`string`/`char` have only `=`/`<>`** (`"a" < "b"` is 3509). Cross-type `int`/`float` ordering is 3509; cross-type `=` compiles but always fails at runtime (promote: `1.0 * N`).
- **Logical:** `P and Q` (both succeed → Q's value), `P or Q` (first success), `not P` (succeeds iff P fails, **rolls back P's effects**). Short-circuit.
- **`?`** unwraps `?t`→value (fails if empty) or `logic`→`false` (succeeds if `true`). Only for `?t`/`logic`; it is **not** a generic "force".
- **`..`** range (`1..5` inclusive both ends; `5..1` is **empty**, not reverse; **`for`/`first` domains only**).
- **`_` is a `case` wildcard ONLY, never a binding name.** `case (X): _ => ...` is fine, but you **cannot** bind `_` as an iteration variable or definition — `for (_ := 0..N)`, `for (_ -> _ : M)`, `X := _` all fail (3514 "reserved identifier `_`", and two `_` in one `for` also collide as 3532). For an intentionally-unused binding use a `_`-prefixed *real* name (`_Unused`, `_Ignored`) — the prefix marks it unused without warnings. Two unused binders in one `for` need two distinct names: `for (_Key -> _Val : M)`, not `for (_ -> _ : M)`.
- **`[]` vs `()`:** `()` = total (compiler proves domain); `[]` = failable (domain test decidable). Call `<decides>` functions and index arrays/maps with `[]`; access tuples with `()`.
- **`of` / `at`:** `F of {Arg}` = `F(Arg)` (total); `F at {Arg}` = `F[Arg]` (`<decides>`). `?.` is the optional-chaining postfix.
- **`not not e`** tests `e` without committing its effects: yields `false` if `e` succeeds (effects rolled back), fails if `e` fails.
- **Integer overflow:** `[BPVM]` (all creator Verse) 64-bit add/sub/mul/div/negation that overflows (incl. `-(-2^63)`, `Floor(-2^63 / -1)`) is a **runtime error**, logged as "A math intrinsic failed."; `[VVM]` uses bigint, so no overflow.
- `{}` construction takes **no trailing comma**.
- **Operator overloading:** module-scope functions with quoted operator names, for your own types:
  ```verse
  operator'+'<public>(L:my_vec, R:my_vec)<computes>:my_vec = my_vec{X := L.X + R.X}
  operator'*'<public>(S:float, V:my_vec)<computes>:my_vec = ...  # asymmetric operands OK; add the flipped order as a second overload
  ```
  Overloadable: binary `+ - * /` and custom named infix `operator'name'(A, B)` (precedence of `*`). **NOT overloadable: `< <= > >= = <>` and `+= -= *= /=`.** Compound assigns don't desugar to your `operator'+'` — they resolve ONLY against the builtins (`operator'+='(:ref int,:int)`, `(:ref float,:float)`, `(:ref []t,:[]t)`, map insert). So `set Arr += X` needs `X:[]t` whose element type unifies with Arr's — if a subtype relation breaks (e.g. an element class stops implementing the array's interface type), you get "No overload of operator'+='" (3509), and the fix is retyping the variable, not writing an operator.

### `Floor`/`Ceil`/`Round`/`Int` brackets (frequent error)

`Floor`/`Ceil` have **two overloads with different effects**, so different brackets:

| Call | Arg type | Result | Effects |
|---|---|---|---|
| `Floor(R)` / `Ceil(R)` | `rational` | `int` | `<computes>` → **parens** |
| `Floor[F]` / `Ceil[F]` | `float` | `int` | `<decides>` (fails on NaN/Inf) → **brackets** |
| `Round[F]` / `Int[F]` | `float` | `int` | `<decides>` → **brackets** |

So `Mid := Floor((Low + High) / 2)` (the `/` made a `rational`). Never `Int[Floor(R)]` — `Floor(R)` is already `int` and `Int[]` only takes `float`. int→float is `1.0 * N`. (The float `Floor`/`Ceil` overload is `<reads><decides>`.)

**Trap: `Floor(N / 2)` still needs a failure context.** `Floor(rational)` is `<computes>`, but the `int / int` that produced the rational is itself `<decides>` (fails on ÷0). So the *whole expression* carries `<decides>` and cannot sit at statement level: `Mid := Floor(Arr.Length / 2)` in a plain body is 3512. Put it in a failure context — `else if (Mid := Floor(Arr.Length / 2)):`, an `if:`-condition block, or `... or 0`. The `<decides>` is on the division, not the `Floor`.

**Rounding direction differs:** `Floor` rounds toward −∞ (`Floor(-1.5) = -2`), `Int` truncates toward zero (`Int[-1.5] = -1`), `Round` ties to even (`Round[0.5] = 0`).

## Functions

```verse
Add(X:int, Y:int):int = X + Y
Create(Name:string, ?Health:int = 100, ?Level:int = 1):entity   # named/optional params (prefix ?)
Create("Bob", ?Level := 5)                                       # call with named arg
```

- **`?` params are named-only.** Pass `?X:t = D` as `?X := v` (any order, after the positionals) or omit it; passing it positionally is 3509. `?X:t` with no default is **required by name**. A defaulted param without `?` (`X:int = 1`) is 3625; a positional argument after a named one is 3629. Defaults evaluate in the defining scope.
- **Tuple auto-flatten:** `F(X:int, Y:int)` callable as `F((3,5))`; `F(P:tuple(int,int))` callable as `F(3,5)`.
- **Effects** go after `()` and before `:` → `F(X:int)<decides><computes>:int`. Definitions always use `()`; **calls use `[]` when the function is `<decides>`**.
- **Extension methods:** `(V:int).Double():int = V*2` then `5.Double()`. Class methods take precedence. These are how the engine adds methods to `entity`/`agent`/etc. (e.g. `Agent.GetFortCharacter[]`).
- **Generics:** `Id(X:t where t:type):t = X`; constrain with `t:subtype(comparable)`. `[VVM]` supports higher-order/complex parametric; `[BPVM]` errors on some.
- **Lambdas:** `A=>B` is a value, `a->b` is a **type**. In BetaVerse, `=>` lambdas are only implemented in map literals (`map{"a"=>1}`). **No closures for creators:** a function declared inside a function body is 3502 "Functions declared at this scope are not supported." on every VM. A **bound method is a value**, though: `G := Obj.Method; G(1)` compiles.
- **Closure encoding: a class with fields.** Where other languages pass a closure (parser combinators, heuristics, strategies), define an abstract class/interface with one method and capture the "environment" as fields: `either := class(string_parser) { A:string_parser; B:string_parser; Parse<override>(...) = A.Parse[In] or B.Parse[In] }`. Construction *is* the capture. For plain function values, top-level named functions fit `type{_(:t)<decides>:void}`-shaped fields (comparator injection: `avl_tree(int){Less := IntLess}`) — that's also the pattern for missing type-class constraints like ordering.
- Intrinsics (`Abs`, `Min`, `Max`, `Clamp`, `Mod`, `Sqrt`, `Pow`, `Exp`, `Log`, `Log10`, `Sin`/`Cos`/`Tan`/`ArcTan2`, `PiFloat`, `Print`, `Err`, `ToString`, `Concatenate`, …) aren't first-class — wrap to store.
- **Overloading is by *parameter types only*, never by effects.** Types that all accept `false` are **indistinct** for overload resolution and collide: `logic`, `?t`, `[]t`, `[k]v`, `true`, `void`; so does interface-vs-implementing-class and any subtype relation. Refined types make valid overloads only when the refinements are **disjoint** (overlapping = ambiguous). You **cannot reference an overloaded name, extension method, or intrinsic without calling it** (not first-class).
- **Argument evaluation order:** positional (left→right), then named (in written order), then defaults (in parameter order). No duplicate parameter names; no attributes on parameters; refined (`where`) types aren't allowed in destructured tuple params; an empty-tuple param needs `()` at the call site (`F(5, ())`).

## Classes, interfaces, structs, enums

```verse
my_class<public> := class(base_class, some_interface):
    Name:string                          # immutable field (required at construction if no default)
    var Health:int = 100                 # mutable field
    TakeDamage(A:int):void = set Health -= A
    block:                               # construction-time init code
        Log("created {Name}")
```

Construct: `P := my_class{Name := "Bob"}` (inline) or block form `P := my_class:` then indented `Name := "Bob"`.

**Specifiers** go on the **`class` macro**, not the name: `foo := class<final>(base)`. `<abstract>` (can't instantiate), `<final>` (can't inherit/override), `<unique>` (identity equality — required to compare class instances), `<concrete>` (all fields have defaults — instantiable as `T{}`), `<castable>` (needed only for `castable_subtype(T)`; plain `T[x]` casts work without it), `<persistable>` (serializable; needs `<final>`, no `var`, no superclass), `<final_super>` (Scene Graph: must derive directly from `component`). On the **name**, `<final>` is a silent no-op `[42.30]` (the class stays subclassable) and 3596 `[4300+]`; `<abstract>`/`<unique>`/`<concrete>`/`<persistable>`/`<castable>`/`<final_super>`/`<computes>` are 3596 on every build. **Access specifiers** are valid in both places: on the name they set the type's visibility, on the macro the constructor's access (`foo<public> := class<internal>`).

**`<override>` is required** when overriding an inherited member, and it attaches to the **identifier**, not the parens. Effects go after the parens:

```verse
Area<override>()<computes>:float = Width * Height   # RIGHT
Area()<override><computes>:float = ...              # WRONG (that slot is for effects)
```

Override rules: can narrow return type, can **reduce** (not add) effects, can't override `<final>`, can't narrow read-accessibility. An override takes **no access specifier** — accessibility is inherited from the original declaration: `var MaxHealth<override>:float = 400.0`, never `<override><public>`.

- **`Self`** = current instance. **`(super:)Method()`** / `(super:)Field` = superclass. `(super:)` only for side-effect-free defaults.
- **Constructors:** `MakeX<constructor>(N:string)<transacts> := my_class:` then field bindings. Implicitly `<transacts>`; **never `<suspends>`**; **can be `<decides>`** (call with `[]`). Used heavily for UI builders (see `../patterns.md`).
- **Downcast:** `if (D := derived_type[Value])` (failable `[]`, must be in a failure context — else 3512); **no `<castable>` needed** — any class or interface target works from any class/interface value (class↔interface, interface↔interface). A struct target is 3552; a parametric target (`p(int)[X]`) is unsupported (3502). Upcast `Base := base_type(Value)` (total). Type-test an `entity`'s components / interface impls this way.
- **Acyclicity:** no cyclic immutable data — break cycles with `var` or `?`.
- **`interface`**: abstract methods + optional default impls (`M():void = {}`); multiple inheritance OK. Implement on classes/components to enable interface-based queries (e.g. `GetDescendantComponentsWithInterface(some_iface)`).
- **`struct`**: value type (deep copy, comparable if fields are); **cannot** inherit, have methods, or have `var` fields; cannot contain itself. Fields are **public by default** (UEFN projects are VerseVersion 1); writing `<public>` is redundant but allowed, and any explicit non-public access (`<internal>`, `<private>`, `<protected>`, `<scoped>`) is 3594 ("Access level internal is not allowed in structs.").
- **Class `block:` cannot use `<suspends>` or `<decides>`.** Do failable/async setup in a lifecycle method instead.
- **Field defaults are restricted.** A default may read only a *preceding* field of the same class that is `<final>`, has a default, isn't `@editable` and has no accessors `[4300+]`; `[42.30]` reading any instance field is 3502. A later field, a super-type field, `Self.A`, a method or a struct field is 3502 on every build and VM. A default may call only `<converges>` callees — constructors/archetypes, literals, `+ - *`, float `/`, comparisons inside `logic{}`. Anything else — every user function, `ToString`, string interpolation, `Min`, `Sqrt`, a `set` — is 3582 ("Divergent calls … cannot be used to define data-members"). Pass computed values at construction instead (`my_class{V := F(N)}`).
- **Construction / block order differs by VM:** `[VVM]` runs subclass blocks first (bottom-up); `[BPVM]` (all creator Verse) runs superclass first (top-down). **Don't rely on cross-class block order.** In global-scope class instances, `[BPVM]` doesn't run `block:` at all while `[VVM]` does (and flags `<allocates>` there).
- **Diamond interface inheritance:** duplicated fields are merged; conflicting methods still need `<override>`.
- **Same-named members from DIFFERENT interfaces don't merge** — implementing two interfaces that each declare `Enable():void` requires two fully-qualified implementations: `(a_iface:)Enable<override>():void = ...` and `(b_iface:)Enable<override>():void = ...` (delegate both to one private helper). One unqualified `Enable<override>` does not satisfy both.
- **Specifier evolution asymmetries** (post-publish): `<final>`/`<unique>`/`<final_super>` are **add-only**, `<abstract>` is **remove-only** (you may make a class concrete but never abstract), `<castable>` is irreversible. `GetCastableFinalSuperClass()` returns the most-specific `<final_super>` for versioning.
- **`enum`**: `color := enum{Red, Green, Blue}` → value `color.Red`. `<closed>` (default, exhaustive `case`) vs `<open>` (needs wildcard/`<decides>`). `[BPVM]` (all creator Verse) caps enums at **256 enumerators** (values outside 0..255 fail); `[VVM]` has no limit. A reserved-word enumerator uses `(keyword_enum:)public`; attribute scopes are `@attribscope_enum` (the type) vs `@attribscope_enumerator` (values).

**`case`** pattern matching (on `int`/`logic`/`char`/`string`/enums/refinements — **not** float/objects/tuples):

```verse
case (Mode):
    effect_stacking_mode.Stack   => ...
    effect_stacking_mode.Refresh => ...
    _ => Default
```

## Control flow

```verse
if (Cond) then A else B            # expression form
if (C). Then                       # dot form for a one-line body; Cond must be FAILABLE
for (X : Arr). F(X)                # iterate; returns []result
for (I -> V : Arr). F(I, V)        # index->value (arrays) / key->value (maps)
for (I := 0..N-1). F(I)            # range domain uses :=  (collections use :)
for (X : Arr, X > 0). F(X)         # filter clause (failable)
first (X : Arr, Pred[X]) { X }     # first success; <decides>; fails if none
loop { Step(); if (Done). break }  # only loop catches break; every stmt must succeed
```

- **`for` is an expression returning an array** of body results. Empty source → no iterations; filter failure → skip that iteration. The **body is not a failure context** (a fallible expression there is 3512 — test it in the filters or wrap it in `if`). **`return` in a `for` body is allowed** outside failure contexts (early exit from the function), except: 3535 in the header/filters or an `if` condition; 3534 when the `for` is itself the function's result expression. A `for` does **not** catch `break` — see `loop`. No `continue`.
- **Range domains bind with `:=`**, collection iteration pulls with `:`. `for (I := 0..N-1)` not `for (I : 0..N-1)`.
- **`loop`** is the only construct `break` targets (`break` has bottom type, takes no args — use a `var` to carry a result out). `break` in a `for` with no enclosing `loop` is 3581; `loop: for(...): if(...): break` exits the **loop**; `break` in a filter or `if` condition is 3658. **Every statement in a `loop:` body must succeed** — wrap any `<decides>` op in `if(...)`. No `<decides>` directly in a loop body.
- **No reverse ranges:** `for (I := 0..N-1). Process(N-1-I)`.
- **`case` scrutinee must NOT be failable**, and a **closed enum is exhaustiveness-checked** (omitting a case is an error; a redundant `_` may be flagged). Open enums need `_`.
- **`for` with multiple range domains is a cartesian product:** `for (X := 1..3, Y := 1..3). (X,Y)` yields 9 tuples. Iteration order is guaranteed: arrays sequential, **maps in insertion order**, strings char-by-char.
- **`loop` must contain a non-`break` statement** (a loop whose only statement is `break` is invalid). `[42.30]` a `loop` whose only exit is a `break`/`return` inside a nested `for` is 3579 (add an async call or a direct `break`); fixed from 43.10. `loop` retracts the *surrounding* failure context, so any failable op inside (indexing, comparison, integer `/`, failable let-RHS) must be guarded with `if`. Evaluation is always lexical (left→right, top→bottom). `if (logic{X?})` is rejected — `logic{}` removes failability, and an `if` condition must be failable.
- **`block: …`** groups statements and returns the last value — the tool for multi-statement `race`/`sync`/`rush` arms. **`profile("Label"). Code`** measures and logs wall-clock time. `yield`/`continue` are not supported (`continue` is a file-failing 3101 parse error).
- **`defer: Cleanup()`** runs on scope exit (LIFO); can't contain `<suspends>`/`<decides>`/`return`/`break` but **can** contain `branch`/`spawn`; runs on cancellation but **not** on failure-rollback (and it's skipped in the failure-consuming contexts `not`/`or`/`option{}`/`logic{}`).
- **`return`** is implicit (last expression). In a **`<decides>` body** an explicit `return` must be in tail position (both arms of a tail `if/else` count); anywhere else — incl. inside a `for` body — is 3535. `return` is barred inside `defer`/`spawn`/`branch`/`race`/`rush`/`sync`.
- **Prefer the multi-line block form for multi-clause `for`/`if`** (idiomatic Verse). Put each source/binding/filter (or condition) on its own line under `for:` / `if:`, with the body under `do:` / `then:`(/`else:`):
  ```verse
  for:
      Drop : Drops            # source
      Item : Spawn(Drop)      # nested source → flattened (flat-map)
      Keep[Item]              # filter (failable)
  do:
      Item
  ```
- **`for` evaluates to the array of its body values**, so drop the manual accumulator when the body is a clean 1:1 map: write `for(...). X` (or the multi-line `for:`/`do:` block) and let the for-expression *be* the result (often the function's last expression) instead of `var Acc:[]t = array{}; for(...). set Acc += array{X}`. Nested `for`s flatten into one multi-source `for` (a flat-map). Keep an accumulator only when the body appends conditionally or mutates other state.

## Modules, `using`, paths

- A **folder is a module**; all `.verse` files in it share the module scope. Module bodies hold definitions only (no executable statements). Nest modules to mirror folders.
- **`using { /Verse.org/SceneGraph }`** (absolute), `using { ../UI/MainMenu }` (relative), `using { Gameplay.Stats }` (by module name). Statement-level; parent before nested; not transitive. Like every block construct, `using` accepts all three block spellings — `using { X }`, `using. X`, or `using:` with the path indented on the next line — but **always exactly one path per `using`** (even the `:` form's scope holds a single path; multiple imports = multiple `using` statements).
- **Access:** `<public>`, `<internal>` (default — module-only), `<protected>`/`<private>` (class-only), `<scoped{M1,M2}>`, `<epic_internal>`. Read/write split: `var<internal> Health<public>:int = 100` — write accessibility **can** be narrowed on override, read accessibility **cannot**. Access specifiers **can't** apply to local variables. `<scoped{}>` is **module-level only** (not inside class defs) and its code can reach out but outside code can't reach in; `<epic_internal>` ≈ `<scoped{/Fortnite.com,/UnrealEngine.com,/Verse.org}>` (so `/User@…/` content can't touch it).
- **Constructor accessibility:** an uninitialized (no-default) field must be **at least as accessible as the constructor**. The factory idiom `my_type<public> := class<internal>` gives a public type with an internal constructor. A `<public>` definition **cannot expose an `<internal>` type** in its signature.
- **Paths & qualifiers:** definitions live at paths like `/User@Fortnite.com/MyProject/...`. Disambiguate with `(module:)F()`, `(super:)M()`, `(local:)X`, or a full path `(/MyProject/Utils:)Helper()`. A common idiom is a **module alias** used as a qualifier, e.g. `(LUF:)vector3{...}` to pin the Forward/Left/Up SpatialMath `vector3`.
- **Directory → module compilation:** `*.verse` appended as-is; `*.value` → `Name := (contents)`; `Self.verse` inlined at module root; `*.txt` → `string`, `*.bin` → `[]byte`; subdirectories → nested modules. **Ignored:** dotfiles (`.*`), `*.ignore[.*]`, and any file with no `.` in its name. **Processing order:** source order within a file; a folder's files sorted by case-insensitive ASCII path (`_` and digits before letters); a folder's own files before its subfolders (sibling subfolders in sorted order). This order decides 3502 "preceding type" errors (see Advanced types).
- **`import(...)` alias** (usable as a qualifier): `LUF := import(/Verse.org/SpatialMath)`. **Modules are not first-class** — you can't assign, pass, or store one.
- **Local-scope `using{E}`** brings an entity/object's members into a block: inside `using{E}`, `Print(Name)` means `E.Name` and `set Volume = 0.8` means `set E.Volume`. Block-scoped; errors on a duplicate identifier or a module path.

## Persistence

Module-scope `var` weak_maps are the only global state, and the key type picks the lifetime: **`player`** (`<persistent>`: saved across sessions; the value type must be `persistable`; counts toward the persistent var limit — see Containers) or **`session`** (per round — a `weak_map(session, …)` was measured resetting at round end on a 42.30 Launch Session; any value type). Persistable: `int`/`float`/`logic`/`string`/`char`/arrays/maps/tuples/options of persistable, `<final><persistable>` classes, `<persistable>` structs/enums. **Not** persistable: `any`, `comparable`, `rational`, functions, `weak_map`, interfaces, non-final classes. There is no creator-callable JSON/serialization API. Missing fields fall back to defaults; persistable initializers must be effect-free; a `<persistable>` struct **cannot be modified after publication**; removing an enum value is always a breaking change (open enums are forward-compatible for *added* values, closed enums can't change).

## Advanced types

- **Refinement:** `percent := type{_X:float where 0.0 <= _X, _X <= 1.0}`; `positive := type{_X:int where _X > 0}`. Operators are `<= < >= >` **with literals only** (no `=`/`<>`, no variables/functions). `-0.0` is not `< 0.0`; `Inf`/`-Inf` allowed, `NaN` disallowed. `[VVM]` refinements also catch overflow (`i64[MaxInt+1]` fails). Cast: `if (V := percent[Input])`.
- **Parametric:** `container(t:type) := class: Value:t`. Same type arg = same type (memoized). Cannot be `<castable>`/`<persistable>`. **No polymorphic recursion.** Recursive OK (`list(t) := class{ Value:t; Next:?list(t) = false }`). Aliases: `string_map(t:type) := [string]t`.
- **Parametric-type ordering (3502 "Can't access a function from a preceding type"):** a parametric type (or any type-returning function) used in a type annotation, signature or superclass list **before its own signature has been analyzed**. Analysis follows processing order — source order within a file, files by case-insensitive path (`_`/digits first), a folder's files before its subfolders (see Modules); being at the same module level doesn't help. Fix: define it earlier — higher in the file, in a file that sorts first (`_types.verse`), or in a parent folder — or move the dependent declaration later. Type aliases have the twin "Can't access a type alias from a preceding expression." Plain classes and function bodies are unaffected. Other parametric bugs: a parametric class takes at most ONE parametric superinterface — combine several into one interface first (3502); don't nest a parametric class as a field type of another parametric class (3509 mis-unification — flatten to parallel arrays); avoid `var` fields whose type mentions `t` on classes that also get `t`-generic extensions (3552 — prefer member functions); zero-arg extensions leave `t` unused (3503 — prefer members); upcast elements explicitly when returning `[]derived(t)` as `[]base(t)` (3510). Full list + fixes in `../gotchas.md`.
- **Metatypes:** `subtype(T)` (runtime type value; covariant; can't be the value itself, a map key, or carry attributes), `concrete_subtype(t)` (instantiate `T{}` — needs `<concrete>`), `castable_subtype(t)` (a runtime type usable as a cast target `T[Value]`; a type value satisfies it only if it's `<castable>` — the one place `<castable>` matters; classes/interfaces only, no nesting, doesn't compose with `subtype`). With a `subtype(Base)` constraint you can access `Base`'s members inside the generic body. **`classifiable_subset(t)`** / `classifiable_subset_var(t)` = a hierarchy-aware type set (`Contains[]`, `ContainsAll[]`, `ContainsAny[]`, `Add()`, `Remove[]`, `FilterByType()`, `+` union) respecting inheritance. Used pervasively in Scene Graph as `@editable var Prefab:?concrete_subtype(entity)` and `GetComponent[castable_subtype(component)]`.
- `<castable>` cannot apply to structs/modules/functions/parametric types; is inherited by subclasses; a castable class may inherit from a parametric one but not vice-versa (a parametric class inheriting `<castable>` is 3678).
- **Attributes:** apply with `@attr; Def` or `Def @attr`. The creator-usable set is the **`@editable` family** (`/Verse.org/Simulation`): `@editable` (expose in UEFN editor; `@editable{ToolTip := TipMsg, Categories := array{CatMsg}}` take `message`s), `@editable_number(int){MinValue := option{1}}`, `@editable_slider(float){…}`, `@editable_text_box{MultiLine := true}`, `@editable_vector_number(t)`/`@editable_vector_slider(t)`, `@editable_container{AllowReordering := true}`. `@available`, `@category`, `@display_name`, `@doc` and `@import_as` are Epic-only for creators (3593), and creators can't define custom attribute classes. Others you'll see in digests (`@experimental`, `@deprecated`, `@replicated`, …) annotate engine API.
- **Localization:** `Msg<localizes>:message = "Text {Param}"` (module scope only). Formatting: `int` params are comma-grouped, `float` standard, `string` as-is; `{0u004d}` for a code point; escape braces `\{Name\}`. **Markup** in messages: `<b;Hello>`, `<i;x>`, `<link{url=x};Click>`, nested `<b,i;…>`, `<Tag:>content</>`. **Style rule:** every *static* player-facing string gets its own dedicated `<localizes>` field (`MsgCommandMode<localizes>:message = "Command mode"`); templates get parameterized `<localizes>` functions (`MsgPlacing<localizes>(Name:string):message = "Placing {Name}..."`). **Effects on `<localizes>`:** a `<localizes>` *function* always has the default effects (`transacts|no_rollback`) — effect specifiers written on it are silently ignored — so call it only from non-failure positions in unannotated functions (not from `<computes>`/`<transacts>` code, failure contexts or field defaults; build the `message` first, then pass it in). Parameterless `Msg<localizes>:message` values work anywhere. Interpolants must be parameters or literals (`"{N + 1}"` is 3652 — compute it in the caller and pass it as a parameter). Never route static literals through a generic passthrough like `S2M(S:string)<localizes>:message = "{S}"` — the localization table then only carries `"{S}"`, so the actual strings are invisible to translation. Design widget-facing APIs to pass `message`, not `string`.
