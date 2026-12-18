# Error codes: compiler and runtime lookup

For pasted Verse errors. UEFN prints codes as plain numbers (`3512`; `V3512` is the same). One code covers several causes, so **match on the message text**. Quotes are compiler text (`…` = varies); unquoted cells describe the cause. One mistake often prints several codes (3532 with 3588; 3523 with 3532 and 3591): fix the first and rebuild. **See** names the file that explains the rule, under `language/` unless a folder is given. Written for 44.10. An error that survives a fix byte-for-byte may be stale: rebuild fresh.

## Effects and failure contexts

| Code | Message | Cause | Fix | See |
|---|---|---|---|---|
| 3512 | "This invocation calls a function (`…F`) that has the 'no_rollback' effect, which is not allowed by its context." | Function with no effect specifier, or a no_rollback API (`event.Signal`, `AddComponents`, `SubscribeRoundStarted`, `PlayerAddedEvent()`, lifecycle hooks, parameterized `<localizes>`), called from `<transacts>` code (with or without `<decides>`), a failure context (`if` condition, `for` header, `option{}`) or a parameter default | Hoist: `R := F()`, then `if (R?)`; or annotate your helper `<transacts>`/`<reads>`/`<computes>` | `effects.md` |
| 3512 | same | Bare `<decides>` helper (still no_rollback) called in an `if` | `<decides><transacts>` (or `<computes>`/`<reads>`) | `effects.md` |
| 3512 | same | Bare `<suspends>` function called from a `<suspends><transacts>` one; unannotated `<constructor>` function, or function-typed parameter (`F(:int):int`), called from `<transacts>` code | Keep coroutines bare `<suspends>`; write the effect on the constructor, or in the type: `type{_(:int)<transacts>:int}` | `effects.md` |
| 3512 | "…that has effects that are not allowed by its context:" then `transacts`, `no_rollback` | Unannotated or parameterized-`<localizes>` function called from `<computes>` or `<reads>` code | Annotate the callee or widen the caller | `effects.md` |
| 3512 | "…that has the 'reads' effect, which is not allowed by its context." (or `'transacts'`) | `<reads>` callee in `<computes>` code (interpolating a `float`, rotation builders); `<transacts>` callee (`Print`) in `<computes>` code | Widen the caller, or remove the call | `effects.md` |
| 3512 | "This archetype instantiation constructs a class that has the 'transacts' effect…" | Class or struct declared without an effect, built in `<computes>`/`<reads>` code or as module-scope data | `class<computes>`/`struct<computes>`; or `<transacts>` on the function | `effects.md` |
| 3512 | "This mutable data definition has the 'allocates' effect…" / "This assignment has…" / "This mutable data read has the 'reads' effect…" | `var`, `set` or a `var` read in `<computes>` code; `set` under `<writes>` alone; a `var` field in a `class<computes>` | `<transacts>` (a read alone: `<reads>`) | `effects.md` |
| 3512 | "This … can fail, but `F` does not have the `<decides>` effect. Add `<decides>` to `F`, or move this … into a failure context…" (`first`: "This first has the 'decides' effect, which is not allowed by its context…") | Failable expression outside a failure context: `Arr[0]`, `Opt?`, a cast `t[X]`, int `/`, `F[X]`, `X = 5` meant as assignment, bare `set M[K] = V` or `set Arr[I] = V`, a failable `for` body | `if (V := Arr[0])`, `Arr[0] or 0`, `if (set M[K] = V) {}`, a `for` filter, `set X = 5` | `failure.md` |
| 3512 | "This … can fail, but failure is not allowed in the body of a `loop`…" | Failable expression directly in a `loop` body, even in a `<decides>` function | `if (X := Arr[I]) { … } else { break }` | `control-flow.md` |
| 3512 | "Case might fail because it doesn't handle all possible values and doesn't have a default clause (e.g. _ => {})." | `case` without `_` on a `logic`, an `int`, or an enum with unlisted values, outside a failure context | Add `_ =>`; `if` for a `logic` | `control-flow.md` |
| 3512 | "…that has the 'suspends' effect, which is not allowed by its context." (also "This 'sync' macro has…") | `<suspends>` call, or `sync`/`race`/`rush`/`branch`, in a function without `<suspends>` or in a `defer` | Mark the function `<suspends>`, or `spawn{…}` | `concurrency.md` |
| 3512 | "…that has effects that are not allowed by its context:" then `suspends`, `no_rollback` | `<suspends>` call in an `if` condition | `R := AwaitX()`, then `if (N := R?)` | `effects.md` |
| 3512 | "…that has the 'dictates' effect…" / "This data read/access has the 'dictates' effect…" (or `'transacts'` inside `<predicts>`) | `<predicts>` function calling a function, or accessing a field, that is not `<predicts>` (e.g. `Sleep`, `vfx_spawner_device.Restart`, or an unmarked overload) | Mark the callee or field `<predicts>`; put server-only work in a `dictate:` block | `effects.md` |
| 3502 | "`<predicts>` data members … are not supported…" / "Parametric `<predicts>` … are not supported." | Unsupported `<predicts>` field type (`string`, array, map, tuple, …) or `<predicts>` on a parametric function/type or its members/overrides | Use a supported field type on a non-parametric type, or move the data/code into ordinary server code / `dictate:` | `effects.md` |
| 3565 | "Effect attribute \<transacts\> cannot be combined with \<reads\>" / "Redundant effect attribute \<transacts\>" | `<transacts>` with `<reads>`, `<writes>`, `<allocates>` or `<computes>`; a repeated specifier | Keep one; `<computes><reads>` is fine | `effects.md` |
| 3565 | "The 'converges' effect is only allowed on native functions." | `<converges>` on your code | `<computes>` | `effects.md` |
| 3656 | "The suspends and decides effects are mutually exclusive and may not be used together." | `<suspends><decides>` | `Opt := option{Failable[]}` before suspending; return `?t` or `logic` | `effects.md` |
| 3596 | "Attribute computes cannot be used with names." / "Attribute override cannot be used as an effect." | Effect on the name: `F<computes>()`; `<override>` in the effect slot: `F()<override>` | `F()<computes>:t`; `F<override>()` | `effects.md` |
| 3604 | "Constructor functions cannot be marked `<suspends>`." | `<suspends>` on a `<constructor>` function | Construct first, then call a `<suspends>` method | `effects.md` |
| 3511 | "This call uses parentheses to call a function that has the 'decides' effect…" / "This call uses square brackets to call a function that does not have the 'decides' effect…" | `F(X)` on a `<decides>` function (`Floor(Speed)`, `Arr.Find(X)`); `F[X]` on one that cannot fail | `F[X]`; `F(X)` | `failure.md` |
| 3511 | "Tuple element access uses round brackets / parentheses `MyTuple(Idx)`…" | `Pair[0]` | `Pair(0)` | `containers.md` |
| 3513 | "Expected an expression that can fail in the 'if' condition clause" (or "…in the operand of 'not'", "…in the left operand of 'or'") | Condition that cannot fail: a `logic` or an option used as a boolean | `if (IsReady?)`, `not IsReady?`, `if (X := Opt?)` | `failure.md` |

## Control flow

| Code | Message | Cause | Fix | See |
|---|---|---|---|---|
| 3535 | "Explicit return out of a failure context is not allowed" | `return` in an `if` condition or `for` header, or anywhere but the tail of a `<decides>` body | Make the result the last expression (`if`/`else` branches); `first` | `control-flow.md` |
| 3534 | "Invalid position for return; return must not occur as a subexpression of another return" | `return` inside the expression that is the function's result: a result `for`, a result `race`, an operand | Bind that expression to a name, or put the result after it | `control-flow.md` |
| 3566 / 3551 / 3556 | "`return` and `break` are disallowed in `defer`." (`spawn`, `branch`) | `return` or `break` inside `defer` / `spawn` / `branch` | Let the block end. `return` in a `sync`/`race`/`rush` arm is allowed and leaves the function | `control-flow.md` |
| 3581 | "This `break` is not in a breakable context…" | `break` in a `for` with no enclosing `loop`; `break` out of a `sync`/`race` arm | `for` filter, `first`, or `loop`; yield a value from the arm and `break` after it | `control-flow.md` |
| 3658 | "`break` may not be used in a failure context." | `break` in a `for` filter or an `if` condition | Move it into the body | `control-flow.md` |
| 3579 | "To prevent infinite immediate iteration, `loop` must have…" | `loop` with no `break`, `return` or suspending call (`spawn{…}` does not count) | Add the exit, or a suspending call such as `Sleep` | `control-flow.md` |
| 3508 | "`break` may not have any sub-expressions - it does not return a result." | `break Value` | `set Found = Value`, then `break` | `control-flow.md` |
| 3617 / 3620 | "Floating-point literals are not currently supported in case patterns." / "The case pattern type: … was not valid…" / "Case patterns must be of the form `a => b`." | `case` pattern that is a float, a named constant or a computed value; several patterns in one arm (`1, 2 =>`) | An `if` chain; one pattern per arm | `control-flow.md` |
| 3552 / 3524 | "Ranges only supported as iterated expression of `for`, `sync`, `rush`, or `race`." / "Must be an array, map, or generator after ':' inside for" | Range as a value (`Steps := 1..5`) or after `:` (`for (I : 0..N)`); `for` over a tuple or a `weak_map` | `for (I := 0..N)`; `Xs:[]t = Tuple`, then iterate `Xs`; keep the keys in an array | `control-flow.md` |
| 3682 | "`set ...` cannot appear on its own…" | Bare `set X` | `set X = V` | `mutability.md` |

## Types and overloads

| Code | Message | Cause | Fix | See |
|---|---|---|---|---|
| 3509 | "No overload of the function `operator'+'` matches the provided arguments (:int,:float)." (also `operator'+='`; a literal shows as `:type{10.000000}`, a `string` as `:[]char`) | Mixed int/float in `+ - / < <= > >=` and `+= -= *=`, only `*` mixes; `"Text" + Int`; array `+=` with a bare element or another element type | `(1.0 * Count) / 10.0`; `"Score: {Score}"`; `set Xs += array{X}` | `operators.md` |
| 3509 | "…tuple(ref float,float), but this argument is … tuple(ref int,…)." | `/=` on an `int` | `set X = Floor(X / N) or X` | `operators.md` |
| 3509 | "No overload of the function `operator'<'` matches the provided arguments (:[]char,:[]char)." | Ordering `string`, `char` or enum values | Compare `int` keys | `operators.md` |
| 3509 | "No overload of the function `ToString` matches the provided arguments (:logic)." | Interpolating a `logic`, option, array, map or object | Interpolate `int`/`float`/`char`/`string`, or define `ToString(X:my_type):string` | `primitives.md` |
| 3509 | "This variable expects to be initialized with a value of type float, but this initializer is … type{1}." | Value of the wrong kind: `X:float = 1`; `O:?int = 5` (adds "Did you mean `option`?"); `Avg:int = Total / Count` (a `rational`) | `1.0`; `option{5}`; `Floor(Total / Count)` in a failure context | `primitives.md` |
| 3509 | "…tuple(int,?Delay:float = ...), but this argument is … tuple(type{5},type{0.500000})." | Named parameter passed positionally, or a `?X` without default omitted | `F(5, ?Delay := 0.5)` | `functions.md` |
| 3509 | "…[]i, but this initializer is an incompatible value of type []any." | Array literal of classes that share 2+ interfaces joins to `[]any` | Typed locals: `E:i = A`, then `array{E, …}` | `types.md` |
| 3509 | "…castable_subtype(base), but … type(derived, derived)." | Class given as a `castable_subtype` lacks `<castable>` | `class<castable>` | `types.md` |
| 3509 | "…ability(ability_context,ability_effect), but this argument is … fort_template_ability." | Template ability passed to `AddItemAbility` | Prefab editor | `apis/abilities.md` |
| 3509 | "…?agent->void, but this argument is an incompatible value of type agent->void." (also `…type{_()<suspends>:void}`, `player`…`agent`, `creative_device`…`button_device`) | Argument or handler differs from the digest: `(agent)` handler on `listenable(?agent)`; `<suspends>` callback to `Subscribe`/`SubscribeRoundEnded`; `agent` to `SpawnPlayer`; built-in device as `creative_device` | Match the digest: `(A:?agent)`; a plain callback that does `spawn{…}`; `player[Agent]`; the concrete device type or `creative_object_interface` | `functions.md` |
| 3509 | "…message, but this argument is an incompatible value of type []char." | `string` where `message` is expected (`text_block{DefaultText := "…"}`) | `Msg<localizes>:message = "…"`, or `ScoreMsg<localizes>(N:int):message = "Score: {N}"` | `modules-access.md` |
| 3652 | "Localized message strings may only contain string and character literals, and interpolated arguments." | `<localizes>` text interpolating an expression: `"{N + 1}"`, an `if` | Compute in the caller and pass it as a parameter | `modules-access.md` |
| 3509 | "Cannot assign to this value because `…X` is not declared with `var`…" | `set` on a non-`var` local, field or parameter | `var`; for a parameter, return the new value | `mutability.md` |
| 3509 | same | `set P.X = …` on a plain struct or a `for` element; `set Map[K].F = …` on a class value | `struct<computes>`, or rebuild: `set P = point{X := 5.0, Y := P.Y}` | `mutability.md` |
| 3509 | "This assignment expects a value of type false, but the assigned value is…" | `set` on a field you cannot write: `var<private>`, or `var<internal>` from another module | Call a method of the class | `modules-access.md` |
| 3509 | "This type predicate expects a value of type derived, but this argument is … base." | `t(X)` with parentheses: `derived(B)` to downcast, `unit("Bob")` to construct, `int(Enum)` | `derived[B]` in a failure context; `unit{Name := "Bob"}` | `classes.md` |
| 3509 | "…tuple(comparable,comparable), but this argument is … tuple(c,c)." | `=` or `<>` on values that are not comparable: ordinary class instances, `any` | `class<unique>`, or compare a field | `classes.md` |
| 3510 | "This function returns a value of type int, but the function body's result is … []char." | Last expression is not a subtype of the return type; branches of different types join to `comparable` or `any` | End every branch in the declared type | `functions.md` |
| 3509 | "…expects a value of type t, but this argument is … type t." | Two parametric types that refer to each other | An interface on one side, or parallel arrays in one type | `types.md` |
| 3552 | "An implicit type parameter (`t`) used in the type of mutable data … may not be used in the type of a function." | `F(S:stack(t) where t:type)` when `stack` has a `var` field involving `t` | Method on the class, or explicit `F(t:type, S:stack(t))` | `types.md` |
| 3503 | "Type variable t used only in a result position…" | `where` type variable that no parameter uses | Add a `t` parameter, or take `t:type` explicitly | `types.md` |
| 3552 | "Cast target `s` must be an interface or a class." | Cast to a struct | Class/interface casts only | `classes.md` |
| 3502 | "Dynamic casting to a parametric type is not yet supported…" | Cast to `p(int)` | `int_p := class(p(int))`, then `int_p[X]` | `types.md` |
| 3678 | "Parametric class `p(t)` is not castable, but inherits the \<castable\> attribute." (or "…is marked with…") | Parametric class under a `<castable>` class (`component`, `entity`), or declared `<castable>` | Ordinary class with a parametric field | `types.md` |
| 3605 | "Not enough macro clauses" | Parametric class built without type arguments: `box{Value := 1}` | `box(int){Value := 1}` | `types.md` |
| 3600 | "Object archetype must initialize data member `Extents`." | Archetype omits a field that has no default: `collision_box{}`; a component built without `Entity` | `collision_box{Extents := …}` (half-size); `my_comp{Entity := E}` | `classes.md` |
| 3515 | "Missing type for `^` or `var` definition." | `var X := 0` | `var X:int = 0` | `mutability.md` |
| 3545 | "… is not a macro." | `T{}` where `T` is a `subtype(t)` value, an alias of a non-class type, or (UEFN 44.10) a parameter of type `concrete_subtype(t)` | A `concrete_subtype(t)` field holding a `<concrete>` class, then `T{}`; for a parameter, a typed local (`Kind:concrete_subtype(t) = T`) or a binding unwrapped from a `?concrete_subtype(t)` parameter (`Kind := T?`), then `Kind{}` | `types.md` |
| 3625 / 3629 | "Parameter #1 should be `?X` with a prefixed question mark…" / "Tuple element #2 must be named…" | Defaulted parameter without `?` / positional argument after a named one | `?X:int = 1` / positionals first | `functions.md` |
| 3518 | "Multiple overloads of the function match the provided arguments (:…). Could be any of:" | Call that fits two overloads (`F(V:int)` and `F(V:int, ?Opt:string = "")`), or your function and a same-named imported one | Distinct names; qualify `(my_module:)F` | `functions.md` |
| 3624 | "Implicit parameter is malformed." | Refinement written on a parameter: `F(D:int where D > 0)` | Name the type: `positive := type{_X:int where _X > 0}`, then `F(D:positive)` | `functions.md` |
| 3560 / 3542 | "Expected definition but found comparison operator '='…" / "Missing return type for function." | Function without a result type: `F(X:int) = …` / `F(X:int) := …` | `F(X:int):int = …` | `functions.md` |
| 3549 | "The left hand side of this definition is an expression that cannot be defined." | Tuple destructuring: `(A, B) := Pair` | `A := Pair(0)`, `B := Pair(1)` | `containers.md` |

## Definitions, names, access, overrides

| Code | Message | Cause | Fix | See |
|---|---|---|---|---|
| 3532 | "The data (/…:)Round in package … is ambiguous with this definition:" | New name equals a visible one (no shadowing): Verse.org function (`Round`, `Min`, `Max`), module-scope definition, name from a `using` module or its submodules, a module or asset folder, parameter, outer or later local, `for` variable, class member | Rename (`RoundIndex`), or `(local:)X` with qualified uses | `mutability.md` |
| 3532 | "The function (/…:)F(:…) in package … is ambiguous with this definition:" | Overloads that overlap: they differ only in effects or return type, `[]int` vs `[]float`, base vs derived class | Distinct names | `functions.md` |
| 3532 | "Instance data member `…` is already defined in `component`, did you mean to add the \<override\> specifier?" | Field reuses an inherited member's name (`Entity`, an `On…` hook) | Rename; or `F<override>:t = …` | `classes.md` |
| 3602 (+3532) | "This overriding data definition must be a subtype of the definition it tried to override: …" | `var` field overridden without `var`, or with another type | `var F<override>:t = …`, same type | `classes.md` |
| 3523 | "Function … overrides a superclass function but has no \<override\> attribute" | Method reuses an inherited method's name and parameters | `F<override>()`, or rename | `classes.md` |
| 3523 (+3532, 3591) | "Function … has an \<override\> attribute, but could not find a parent function to override…" (3532: "…must have a distinct domain from these other functions with the same name:") | `<override>` that matches no parent method: other name or parameters, or more effects than the parent (unannotated over `<transacts>`; `<decides>` or `<suspends>` on a lifecycle hook) | Same parameters, no added effects; do failable work in an `if` inside | `effects.md` |
| 3591 | "Non-abstract class inherits abstract function `Run` from `i`…" / "Non-abstract class cannot declare abstract function `Run`." | Interface or abstract method left unimplemented; bodiless method in a concrete class | `Run<override>()…`; a body, or `class<abstract>` | `classes.md` |
| 3588 | "Ambiguous identifier; could be … or …" / "Identifier vector3 could be one of many types: … or …" | Use of a name with two visible definitions: both SpatialMath modules (`vector3`); a local named like a module (`Character` with `/Fortnite.com/Input`); inside a class, a field, parameter or local named like an extension method (`Last`, `Find`; `Length` with SpatialMath) | One SpatialMath per file, or `(/Verse.org/SpatialMath:)vector3`; rename; `Self.Field` | `mutability.md`, `functions.md` |
| 3653 | "…Did you mean to write 'set X = ...'?" | `X := …` where `X` is a `var` in scope | `set X = …` | `mutability.md` |
| 3514 | "Cannot use reserved identifier `nat` as definition name." / "Enumerator `open` aliases a reserved identifier…" | Reserved word as a name: `_`, `nat`, `element`, `first`, `instance`, `profile`, `bag`; an enumerator `open` or `closed` | `_Unused`, `GridElement`; `(status:)open` | `syntax.md` |
| 3601 / 3547 | "Data definitions at this scope must be initialized with a value." / "Expected a type, got integer literal instead." | Local with no value (`X:int`) / module-scope definition with no type (`Limit := 3`) | `X:int = 0` / `Limit:int = 3` | `mutability.md` |
| 3506 | "Unknown identifier `editable`." (often adds "Did you forget to specify using { … }") | Missing `using`: `@editable`/`agent`/`player` need `/Verse.org/Simulation`, `task` needs `/Verse.org/Concurrency`; `(/Path:)Name` does not import | Add the `using` | `modules-access.md` |
| 3506 | "Unknown identifier `while`." | Not Verse: `while`, `self`/`this`, `null`, `True`, `Float(N)`/`ToFloat(N)`, `typeof`; unescaped `{braces}` in a string | `loop` + `break`; `Self`; `false`; `true`; `1.0 * N`; `"\{braces\}"` | `control-flow.md`, `primitives.md` |
| 3506 | "Unknown identifier `X`." | Name bound in an `if` condition used in `else` or after the `if`; a binding made inside `and`; a local used above its definition | `X := Arr[0] or Default` first; `if (X := A[0], Y := B[X])` | `failure.md` |
| 3506 | "Unknown identifier `nat`." | Not for creators: `nat`, `<no_rollback>`, `live`/`await`/`upon`/`when`/`batch` | `int`; leave the default effect unwritten | `syntax.md` |
| 3506 | "Unknown member `Count` in `[]int`." / unknown identifier | Member that does not exist (`Arr.Count`, `Arr.Push`); API not in your build (the digest header names it) or not public | `Arr.Length`, `set Arr += array{X}`; check your digest | `containers.md` |
| 3506 | "…A definition with that name exists but is only available at Fortnite version 45.00 or later (this package is at version 44.10)." | API newer than the project's version | Unavailable until the project is on that version | `modules-access.md` |
| 3593 | "Invalid access of epic_internal function `(/Verse.org/Verse:)getter` from …" | Epic-only definitions: `<getter>`/`<setter>`, `task.Cancel()`, constructing or subclassing an `<epic_internal>` type, `<epic_internal>` on your own code (declaring `<predicts>` is allowed on 44.10) | Remove; `var<private>` + methods; `race` against a stop event | `modules-access.md` |
| 3593 | "Invalid access of internal data `(/…/Combat:)Limit` from …" (or `private`, `protected`) | Unmarked (internal) definition used from another module; `<private>`/`<protected>` member used outside its class | `<public>`; a method of the class | `modules-access.md` |
| 3593 | "Invalid access of internal module `(/…/Combat:)Rules` from … Consider setting the module's access specifier to \<public\>…" | Definition in a subfolder used from outside the parent folder (an undeclared folder is an internal module) | `Rules<public> := module{}` in a `.verse` file of `Combat` | `modules-access.md` |
| 3593 | "definition … cannot override an inaccessible parent definition" | Overriding an Epic-internal or `<private>` method | For custom ability-timeline logic, subclass `fort_ability_point`/`fort_ability_span` | `apis/abilities.md` |
| 3593 | "Definition … is accessible universally, but depends on …, which is only accessible from subpaths of …" | `<public>` definition whose signature, field type or alias target is a non-public type or lives in an undeclared folder module | Make that type or module `<public>`, or narrow the definition | `modules-access.md` |
| 3593 | "Data member '…', as accessible from subpaths of …, which is less accessible than the constructor…" | `<public>` class with a non-public field that has no default | `Field<public>`, a default, or `class<internal>` plus a factory | `modules-access.md` |
| 3594 | "Access level internal is not allowed in structs." / "Access level private is only allowed inside classes and interfaces." | Access specifier on a struct field; `<private>` at module scope | Drop it; module scope is `<internal>` by default | `modules-access.md` |
| 3596 | "Attribute final should be used on the class macro name, like `c := class<final> ...`…" | Class specifier on the name (`foo<final> := class`, any class specifier) | `foo := class<final>` | `classes.md` |
| 3650 | "Overridden definition … cannot specify an accessibility level…" | `F<override><public>()` | `F<override>()` | `modules-access.md` |
| 3568 | "Cannot define `…` because it overrides `…`, which has the `final` specifier." (may point at the digest) | Overriding a `<final>` member (`OnBeginUse`) | Sibling component | `classes.md` |
| 3603 / 3607 | "Structs may not contain functions." / "Structs may not contain mutable members." | Method / `var` field in a struct | Module function taking the struct / rebuild the value, or use a class | `classes.md` |

## Unsupported, ordering, field defaults

| Code | Message | Cause | Fix | See |
|---|---|---|---|---|
| 3502 | "Functions declared at this scope are not supported." | Function defined inside a function or method | Module function or method, with extra parameters for what it used | `functions.md` |
| 3502 | "Function literals are not yet implemented." | Lambda: `(X:int) => X * 2` | Named function, passed by name | `functions.md` |
| 3502 | "Referencing an overloaded function without immediately calling it is not yet implemented…" | Overloaded name used as a value (`Abs`, `Min`, `Max`, `ToString`) | Wrapper: `AbsInt(X:int):int = Abs(X)` | `functions.md` |
| 3502 | "Failure in the right operand of 'set ... = ...' is not yet implemented." | `set X = Arr[0]` | `if (V := Arr[0]) { set X = V }`, or `set X = Arr[0] or 0` | `mutability.md` |
| 3502 | "Can't access a function from a preceding type." / "Can't access a type alias from a preceding expression." | Parametric type or alias used in a type position before its definition (source order; across files: `modules-access.md`) | Define it earlier: higher in the file, in a file that sorts first (`_types.verse`), or in a parent folder | `types.md` |
| 3502 | "Only \<final\> fields may be referenced from the default value of a data member…" (or "The referenced field … must be declared before …", "…super type field…", "`Self` in an instance variable initializer…") | Field default reads a non-final, later or inherited field, or `Self` | Preceding `<final>` field with a default; else compute in `block:` or a factory | `classes.md` |
| 3582 | "Divergent calls (calls that might not complete) cannot be used to define data-members." / "Expressions with … side effects cannot be used when defining data-members." | Field or module-scope default calls a function (yours, even `<computes>` or `<constructor>`; `Min`, `Sqrt`, `ToString`, string interpolation), or does a `set` | Literals, archetypes `t{…}`, `+ - *`, float `/`; else pass the value at construction or build it in a factory `MakeX()<transacts>` | `classes.md` |
| 9001 | "Type variables introduced by `where` cannot yet be used as values." | A `where` type variable passed on as a type value: `Inner(t)` inside `Outer(X:t where t:type)`. Reported only when the rest of the project compiles | Give the callee a value to infer its own type variable from (`Inner(X)`) instead of the type | `types.md` |
| 9003 | "Runtime error while evaluating module." (no file or line) | A module-scope value that cannot be built when the project is built: an instance of a `class<allocates>` with `var` fields used as a global. Reported only when the rest of the project compiles | Keep the state in a `weak_map` entry or in an object you already hold | `mutability.md` |

## Parse: fails the whole file, fix first

| Code | Message | Cause | Fix | See |
|---|---|---|---|---|
| 3100 | vErr:S76 `Expected block, got ":" following "if"` | One-line `if (C): X` | `if (C) { X }`, `if (C). X` | `syntax.md` |
| 3100 | vErr:S60 `Precedence doesn't allow "set" following "set"` | One-line `for (X : Xs): set Y += X` | `for (X : Xs) { set Y += X }` | `syntax.md` |
| 3100 | vErr:S88 `Expected expression, got ")" in indented block` | `)` on the last field line of an indented argument | `T := transform:` + fields, then `F(T)` | `syntax.md` |
| 3100 | vErr:S88 `Expected expression, got "{" in indented block` | A line holding only `{}` in an indented block (`then:` + `{}`) | Inline `then {}` or `if (…) {}` | `syntax.md` |
| 3100 | vErr:S77 `Unexpected "%" following expression` (the token varies) | Form Verse lacks: `%`, `!=`, `C ? A : B`, `A < X > B`, C-style `int F()`; a line starting with `and`/`or` | `Mod[A, B]`, `<>`, `if (C) then A else B`, `A < X and X > B`; end the previous line with the operator | `operators.md`, `syntax.md` |
| 3100 | vErr:S65 `Use a=b for comparison, not a==b`; S62 `Verse uses 'and', 'or', 'not' instead of '&&', '\|\|', '!'.`; S66 `Use 'set' before "+=" to update variables`; S68 `Use # for line comment, not //` | C habits: `==`, `&&`, `\|\|`, `!`, `X += 1`, `//` | `=`, `and`, `or`, `not`, `set X += 1`, `#` | `operators.md` |
| 3100 | vErr:S71 `Expected expression, got end of line following "[]"`; S82 `Expected expression or ")", got ")" in parenthesized parameter list` | `[1, 2, 3]` as an array literal; trailing comma `F(A, B,)` | `array{1, 2, 3}`; drop the comma | `containers.md`, `syntax.md` |
| 3100 | vErr:S04 `Block comment beginning at "<#" never ends` | `<#` inside a string; an unclosed `<# … #>` | `"Press \<\# to open"` | `syntax.md` |
| 3101 | "'continue' is reserved for future use..." | `continue` | `for` filter; `if` around the rest of the body | `control-flow.md` |
| 3101 | "Unrecognized suffix on number literal `1_000`" | `1_000`, `0b101`, `0X1F` | Plain decimal, or lowercase `0x` hex | `primitives.md` |

## Persistence

| Code | Message | Cause | Fix | See |
|---|---|---|---|---|
| 3502 | "Module-scoped `var` must have `weak_map` type." / "Module-scoped `var` `weak_map` type must have `session` or `player` key type." | Module `var` that is not a `weak_map` keyed by `player` or `session` | `var X:weak_map(player, t) = map{}`; or a field of a device or component | `persistence-evolution.md` |
| 3502 | "Persistent `var` `weak_map` type must have `persistable` value type…" | `weak_map(player, t)` whose `t` is not persistable | `class<final><persistable>` | `persistence-evolution.md` |
| 3502 | "Module-scoped `var` may only be partially read or written…" | Whole-map use: `for (P->V : Saves)`, `Saves.Length`, `set Saves = map{}` | Loop over the players and use `Saves[P]` | `persistence-evolution.md` |
| 3502 | "Only 6 persistent `var`s allowed (used 7)." | More than 6 `player`-keyed maps per project | One persistable class | `persistence-evolution.md` |
| 3502 | "At most 3 persistent `weak_map`s may have a value type that is not a `class`…" | More than 3 `player`-keyed maps with a non-class value | Class values | `persistence-evolution.md` |
| 3662 | "Data member `Coins` of `persistable` class `c` must be `persistable`…" | `var` field, or a field of a non-persistable type (`rotation`), in a `<persistable>` class | Immutable fields, replace the entry to change it; yaw as `float` | `persistence-evolution.md` |
| 3663 / 3664 / 3665 | "`persistable` class must be `final`." / "`persistable` class must not be `unique`." / "`persistable` class `c` must not have a superclass." | `<persistable>` class that is not `<final>`, is `<unique>`, or inherits | `class<final><persistable>` | `persistence-evolution.md` |
| 3690 | "All field initializers must come before constructor calls in archetype instantiation." | `save{CopySave<constructor>(Old), Coins := 5}` | `save{Coins := 5, CopySave<constructor>(Old)}` | `persistence-evolution.md` |
| 3648 | "… is a new field in a previously published type, but doesn't have a default value…" | Field added to a published persistable class without a default | `Gems:int = 0` | `persistence-evolution.md` |
| 3643 / 3645 | "Missing definition in source package that corresponds to published definition …" / "The type of this definition (…) is not compatible with the type of the published definition (…)." | Published field, type or map removed or renamed / retyped; a value added to a closed `enum<persistable>` is 3645 too | Keep it and add a new field beside it; `enum<open><persistable>` before first publish | `persistence-evolution.md` |
| 3647 | "…Fields may not be added to previously published structs." | Any field added to a published `struct<persistable>` | Add it to the class that holds the struct | `persistence-evolution.md` |

## Concurrency (also 3656, 3512 'suspends', and 3593 `task.Cancel()`)

| Code | Message | Cause | Fix | See |
|---|---|---|---|---|
| 3552 | "'branch' is not currently supported in loops." (or `'rush'`) | `rush`/`branch` lexically in a `loop`/`for`/`first` body, even inside `race`/`sync` | `spawn{…}` per element. A helper function holding the `branch` compiles, but the branch ends when the helper returns | `concurrency.md` |
| 3552 | "Concurrent macro with iterator is not currently supported." | Iterated form: `race(P : Players) { … }` | Recursive split: `patterns.md` §9 | `concurrency.md` |
| 3538 | "All the top level expressions in a `'race' macro` must be async…" (or `'rush' macro`) | A `race`/`rush` arm that never suspends: `race{AwaitDone(), 0}` | `block{Sleep(5.0); 0}` | `concurrency.md` |
| 3538 | "At least two top level expressions in a `sync` must be async…" | `sync` with fewer than two suspending arms | Drop `sync` | `concurrency.md` |
| 3538 | "Found immediate expression … when an async expression (such as a coroutine call) was desired." | `spawn{F()}` where `F` is not `<suspends>` | Call `F()` directly | `concurrency.md` |
| 3539 | "The 'sync' macro must have two or more top-level expressions…" (or `'race'`) | `sync`/`race` with one arm | Call it directly | `concurrency.md` |
| 3502 | "Non-Coroutine argument. Currently, `spawn` expects a single coroutine call…" | `spawn` of a block, an `if` or any expression other than one `<suspends>` call | Put the body in a `<suspends>` function and spawn that | `concurrency.md` |
| 3508 | "Too many arguments. `spawn` will ignore everything except the first argument." | `spawn{A(); B()}` | One `<suspends>` function that calls both | `concurrency.md` |
| 3512 | "This 'spawn' macro has the 'no_rollback' effect, which is not allowed by its context." (or `'branch'`) | `spawn`/`branch` in `<transacts>` code or a failure context | Spawn from unannotated code, outside the failure context | `concurrency.md` |

## Attributes and warnings

| Code | Message | Cause | Fix | See |
|---|---|---|---|---|
| 9005 | "Unsupported attribute value expression: invocation" (plus 3512) | `Categories := array{CatFn("A")}` | `CatCombat<localizes>:message = "Combat"`, `array{CatCombat}` | `modules-access.md` |
| 3509 | "…[]message, but this initializer is an incompatible value of type [][]char." | `Categories := array{"Inline"}`, `ToolTip := "…"` | Same | `modules-access.md` |
| 3593 / 3506 | "Invalid access of epic_internal class `(/Verse.org/Verse:)deprecated` from …" / "Unknown identifier `available`." | Epic-only attributes: `@deprecated`, `@experimental` (3593); `@available`, `@doc`, `@import_as` (3506, or 3593 with `using { /Verse.org/Native }`); `@category` and `@display_name` do not exist (3506) | `@editable` family only | `modules-access.md` |
| 3604 | "The editable attribute is not supported for data definitions of this type." | `@editable` on a `char`, `any` or type-parameter field | A field of an editable type | `modules-access.md` |
| 3596 | "Attribute editable cannot be used with functions." / "…cannot be used with names." | `@editable` on a method; `Speed<editable>:float` | Fields only, `@editable` on the line above | `modules-access.md` |
| 2302 | "Unreachable wildcard ('_') case when using a closed enumerator." | `_` arm on a fully covered closed enum | Drop `_` | `control-flow.md` |
| 2307 | "Octal literals are deprecated, and will be interpreted as a decimal literal in future versions of Verse.…" | Integer literal with a leading zero: `0123` is read as octal (83) | `123` | `primitives.md` |
| 2304 | "'…' is experimental, and its use will prevent you from publishing your project." | `@experimental` API (44.10: Perception, Navigation, loot pools, skeletal animation/easing, Scene Graph input routing, the standalone `timeline`, the FOV camera modifier — grep the digest) | Remove before publishing | `uefn/island-and-publishing.md` |
| 2009 | "'…' is deprecated" | `@deprecated` API | The replacement the digest names | `modules-access.md` |

## Runtime (log text)

Unrecoverable: ends the active content scope (whole task group), unlike `<decides>` failure. Limits are hotfixable.

| Log text | Cause | Fix | See |
|---|---|---|---|
| "Infinite script recursion (120 calls) detected - see log for stack trace" (ErrRuntime_InfiniteLoop) | 120 nested frames, awaiting callers included | `loop` + `var`; depth cap | `concurrency.md` |
| "Runaway loop detected (over 100000000 iterations)" | 100M loop iterations in one tick | `<suspends>` driver, `Sleep(0.0)` between slabs (`Sleep(-1.0)` resets nothing) | `concurrency.md` |
| "Script (…) has exceeded its maximum running time…" | 9.0 s in one task resume | Same | `concurrency.md` |
| "A math intrinsic failed." | 64-bit int overflow | Range-check | `primitives.md` |
| "User Message: '…'" | `Err("…")`; a Launch Session editor may then block on a dialog (observed once) | `<decides>` for expected failure | `failure.md` |
| "(Rolling Back)" on a `Print` | `Print` in the `Err`'s transaction | Detail in the `Err` message | `uefn/debugging.md` |
| — | Inactive `player` as a module `weak_map` key | `if (Player.IsActive[])` | `persistence-evolution.md` |
| "Super method chain is broken during …" (warning) | Hook skipped `(super:)`; harmless | Call `(super:)` | `apis/scene-graph.md` |
| "A component of type(…) already exist on this entity(…)" (warning) | Second component of one `<final_super>` group; skipped | One per group per entity | `apis/scene-graph.md` |
