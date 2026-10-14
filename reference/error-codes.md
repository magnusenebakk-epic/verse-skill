# Error codes: compiler and runtime lookup

For pasted Verse errors. UEFN prints codes as plain numbers (`3512`; `V3512` is the same). One code covers several causes, so **match on the message text**. Quotes are compiler text (`…` = varies); unquoted cells describe the cause. `[42.30]`/`[4300+]` = build-specific. An error that survives a fix byte-for-byte may be stale: rebuild fresh.

## Effects, failure contexts, control flow

| Code | Message | Cause | Fix |
|---|---|---|---|
| 3512 | "…calls a function (`F`) that has the 'no_rollback' effect, which is not allowed by its context." | Default-effect function or no_rollback API (`event.Signal`, `AddComponents`, `SubscribeRoundStarted`, `PlayerAddedEvent()`, hooks, parameterized `<localizes>`) in `<transacts>` or a failure context (`if`/`for` header, `option{}`, `<decides>` body) | Hoist: `R := F()`, then `if (R?)`; or annotate helpers `<transacts>`/`<reads>`/`<computes>` |
| 3512 | same | Bare `<decides>` helper (still no_rollback) in `if` | `<transacts><decides>` (or `<computes>`/`<reads>`) |
| 3512 | "…not allowed by its context: transacts no_rollback" | Unannotated or parameterized `<localizes>` function called from `<computes>` | Annotate the callee or widen the caller |
| 3512 | "…has the 'reads' effect, which is not allowed by its context." | `<reads>` callee in `<computes>`: float interpolation, rotation builders | Caller `<reads>` |
| 3512 | "…constructs a class that has the 'transacts' effect"; or lists allocates/reads/writes | Class construction, or `var`/`set`, in `<computes>` | `<transacts>` (or `class<computes>`) |
| 3512 | "This map access can fail, but `F` does not have the `<decides>` effect" | Bare `set M[K] = V` | `if (set M[K] = V) {}` |
| 3512 | fallible expression outside a failure context | Bare `Arr[0]`, `Opt?`, `T[X]` cast, int `/`; fallible expression in a `for` body | `if (V := Arr[0])`, `Arr[0] or 0`, a `for` filter |
| 3512 | "…not allowed by its context: suspends, no_rollback" | `<suspends>` call in `if` | `R := AwaitX()`, then `if (N := R?)` |
| 3565 | "Effect attribute \<reads\> cannot be combined with \<transacts\>" / "Redundant effect attribute…" | `<transacts>` + reads/writes/allocates/computes; a duplicate specifier | One of them; `<computes><reads>` is fine |
| 3565 | "The 'converges' effect is only allowed on native functions." | `<converges>` on your code | `<computes>` |
| 3656 | "The suspends and decides effects are mutually exclusive…" | `<suspends><decides>` | `Opt := option{Failable[]}`, then suspend |
| 3511 | `()` on a `<decides>` function | `F(X)` | `F[X]` |
| 3535 | "Explicit return out of a failure context is not allowed" | `return` in an `if` condition, `for` header/filter, or non-tail in a `<decides>` body | `first`; tail `return` |
| 3534 | — | `return` in a `for` that is the function's result expression | Result after the `for` |
| 3566/3551/3556/3691/3692/3693 | — | `return` inside `defer`/`spawn`/`branch`/`race`/`rush`/`sync` | Return outside the block |
| 3581 | "This `break` is not in a breakable context…" | `break` in a `for` without an enclosing `loop` | `for` filter, `first`, or `loop` |
| 3658 | "`break` may not be used in a failure context." | `break` in a filter or `if` condition | Move it into the body |
| 3579 | "To prevent infinite immediate iteration, `loop` must have…" | `loop` without async call or `break`/`return`; `[42.30]` also when the only exit is in a nested `for` | Direct `break`, or an async call |
| 3682 | "`set ...` cannot appear on its own…" | Bare `set X` | `set X = V` |
| 3652 | — | `<localizes>` interpolant isn't a parameter/literal (`"{N + 1}"`, an `if`) | Compute in the caller |

## Types and overloads

| Code | Message | Cause | Fix |
|---|---|---|---|
| 3509 | "No overload of the function `operator'+'` matches the provided arguments (:int,:float)." (also `operator'+='`; a literal shows as `:type{10.000000}`; on an array append = element types don't unify) | Mixed int/float in `+ - / < <= > >= += -= *=`; only `*` mixes | `(1.0 * Count) / 10.0`; retype the array |
| 3509 | "…tuple(ref float,float), but this argument is … tuple(ref int,float)." | `/=` on an int | `set X = Quotient[X, N] or X` |
| 3509 | "No overload of the function `operator'<'`…(:[]char,:[]char)." | Ordering `string`/`char` | Compare chars |
| 3509 | "No overload of ToString" | Interpolating array/option/object/… | Interpolate `int`/`float`/`char`/`string` |
| 3509 | "…tuple(int,?B:int = ...), but this argument is … tuple(type{1},type{3})." | Named optional passed positionally, or required `?X` omitted | `F(1, ?B := 3)` |
| 3509 | "…[]i, but this initializer is an incompatible value of type []any." | Classes sharing 2+ interfaces join to `[]any` | Typed locals: `E:i = A` |
| 3509 | "…castable_subtype(base), but … type(derived, derived)." | Class lacks `<castable>` | `class<castable>` |
| 3509 | "…ability(ability_context,ability_effect), but this argument is … fort_template_ability." | Template ability to `AddItemAbility`; `[42.30]` plus 2304 | Prefab editor |
| 3509 | argument/handler type mismatch | `(agent)` handler on `listenable(?agent)`; `<suspends>` callback to `SubscribeRoundEnded`; `agent` to `SpawnPlayer`; built-in device as `creative_device` | Match the digest: `?agent`, `_():void`, `player[Agent]`, the concrete device type or `creative_object_interface` |
| 3509 | `string` where `message` expected | `text_block{DefaultText := "…"}` | `Msg<localizes>:message = "…"`, or `ScoreMsg<localizes>(N:int):message = "Score: {N}"` |
| 3509 | — | `set P.X = …` on a plain struct | `set P = point{X := 5.0}` |
| 3509 | "…not declared with `var`" | `set` on a non-`var` (or outside a `var<private>`) field | Rebuild the value; API methods |
| 3510 | "This function returns a value of type …, but the function body's result is…" | Body not a subtype of the return; `[]derived(t)` as `[]base(t)` | Upcast: `B:base(t) = D` |
| 3509/3552/3503 | "expects t, but argument is … type t", "implicit type parameter used in the type of mutable data…", "Type variable t is unused" | Parametric-type compiler limits | `gotchas.md` → Mutability & bindings (parametric bugs) |
| 3552 | "Cast target `s` must be an interface or a class." | Cast to a struct | Class/interface casts only |
| 3502 | "Dynamic casting to a parametric type is not yet supported…" | Cast to `p(int)` | Non-parametric target |
| 3678 | "Parametric class `p(t)` is not castable, but inherits the \<castable\> attribute." | Parametric class under a `<castable>` one | Not allowed; restructure |
| 3600 | "Object archetype must initialize data member 'Extents'." | `collision_box{}`; component without `Entity` | `collision_box{Extents := …}` (half-size); `my_comp{Entity := E}` |
| 3515 | "Missing type for `^` or `var` definition." | `var X := 0` | `var X:int = 0` |
| 3545 | "… is not a macro" | `T{}` on a `concrete_subtype(t)` parameter | `T:concrete_subtype(entity) = P`, then `T{}` |
| 3625 / 3629 | — | Defaulted parameter without `?` / positional after named | `?X:int = 1` / positionals first |

## Definitions, names, access

| Code | Message | Cause | Fix |
|---|---|---|---|
| 3532 | "The data (/…:)Round in package … is ambiguous with this definition:" | Shadows a visible name: Verse.org function, module member, import or its submodule, asset folder, parameter, outer local, `for` variable, class member | Rename (`FortChar`), or `(local:)X` with qualified uses |
| 3532/3602 | "…already defined in `component`…" | Field reuses a base member name (`Entity`, `IsSimulating`, `On*`); `var` field overridden without `var` | Rename; `var F<override>:T = …` |
| 3588 | "Ambiguous identifier; could be …" | Ambiguous use: both SpatialMath modules (`vector3`); local named like a module (`Character` + `/Fortnite.com/Input`) | One SpatialMath per file, or `(/Verse.org/SpatialMath:)vector3`; rename |
| 3653 | "…Did you mean to write 'set X = ...'?" | Redefining a `var` in scope | `set X = …` |
| 3514 | "Cannot use reserved identifier `nat` as definition name." | `nat` or `_` as a name | `_Unused` |
| 3506 | "Unknown identifier `editable`." | Missing `using`: `@editable`/`agent`/`player` need `/Verse.org/Simulation`; `(/Path:)name` doesn't import | Add the `using` |
| 3506 | "Unknown identifier `nat`." | Not for creators: `nat`, `<no_rollback>`, `live`/`await`/`upon`/`when`/`batch`, `union` | `int`; leave defaults unwritten |
| 3506 | unknown identifier/member | API not in your build (`[42.30]`: 43.10-only APIs) or non-public | Check your digest |
| 3593 | "Invalid access of epic_internal class `(/Verse.org/Verse:)predicts`…" | Declaring `<predicts>`; also `<getter>`/`<setter>`, `task.Cancel()`, `<epic_internal>` APIs | Remove; `var<private>` + methods; `race` |
| 3593 | "definition … cannot override an inaccessible parent definition" | Overriding an Epic-internal method (timeline `Update`) | Native catalog elements |
| 3593 | "definition accessible universally, but depends on X, only accessible from subpaths of…" | Public definition exposes a type from an undeclared folder module | Declare it `<public>` in `modules.verse` |
| 3594 | "Access level internal is not allowed in structs." | Non-public struct field; `<private>` at module scope | Drop it; `<internal>` at module scope |
| 3596 | "Attribute final should be used on the class macro name…" / "…cannot be used with names." | Class specifier on the name: `[4300+]` `foo<final> := class` (`[42.30]` silent no-op); the others always | `foo := class<final>` |
| 3650 | "Overridden definition … cannot specify an accessibility level…" | `F<override><public>()` | `F<override>()` |
| 3568 | — (may point at the digest) | Overriding a `<final>` member (`OnBeginUse`) | Sibling component |

## Unsupported, ordering, field defaults

| Code | Message | Cause | Fix |
|---|---|---|---|
| 3502 | "Functions declared at this scope are not supported." | Nested function/closure | Module function or method |
| 3502 | "Failure in the right operand of 'set ... = ...' is not yet implemented." | `set X = Arr[0]` | `if (V := Arr[0]) { set X = V }` |
| 3502 | "Can't access a function from a preceding type." / "…a type alias from a preceding expression." | Parametric type or alias used in a type position before it's analyzed (source order; files case-insensitive, `_`/digits first; folder before subfolders) | Define it earlier (`_types.verse`) |
| 3502 | `[42.30]` "Accessing instance member `A` from this scope is not yet implemented." | Field default reads an instance field | Pass at construction |
| 3502 | `[4300+]` "Only \<final\> fields may be referenced from the default value…" (or "…must be declared before…", "…super type field…", "`Self`…") | Default reads a non-final, later or super field, `Self`, a method | Preceding `<final>` field with a default, not `@editable` |
| 3582 | "Divergent calls (calls that might not complete) cannot be used to define data-members." / "Expressions with potential side effects…" | Field default calls any user function, `Min`, `ToString`, interpolation; or `set` | Literals, constructors, `+ - *`, float `/`; else factory `MakeX()<transacts>` |

## Parse: fails the whole file, fix first

| Code | Message | Cause | Fix |
|---|---|---|---|
| 3100 | vErr:S76 `Expected block, got ":" following "if"` | One-line `if (C): X` | `if (C) { X }`, `if (C). X` |
| 3100 | vErr:S60 `Precedence doesn't allow "set" following "set"` | One-line `for (X : Xs): set Y += X` | `for (X : Xs) { set Y += X }` |
| 3100 | vErr:S88 `Expected expression, got ")" in indented block` | `)` on the last field line of an indented argument | `T := transform:` + fields, then `F(T)` |
| 3101 | "'continue' is reserved for future use…" | `continue` | `for` filter; `loop` + `if` |

## Persistence

| Code | Message | Cause | Fix |
|---|---|---|---|
| 3502 | "Module-scoped `var` must have `weak_map` type." / "…must have `session` or `player` key type." | Module `var` not a `player`/`session` `weak_map` | `var X:weak_map(player, t) = map{}` |
| 3502 | "Persistent `var` `weak_map` type must have `persistable` value type…" | Non-persistable value | `class<final><persistable>` |
| 3502 | "Only 4 persistent `var`s allowed (used 5)." | `player`-keyed vars per project: `[42.30]` 4, `[4300+]` 6 | One persistable class |
| 3502 | "If at the limit…at least one…must be a `class`." / `[4300+]` "At most 3 persistent `weak_map`s may have a value type that is not a `class`…" | Too many non-class values | Class values |
| 3662 | — | `var` field, or `rotation` field, in a `<persistable>` class | Immutable fields; yaw as `float` |
| 3664 | — | `<persistable>` with `<unique>` | `class<final><persistable>` |

## Concurrency (also 3656, and 3593 `task.Cancel()`)

| Code | Message | Cause | Fix |
|---|---|---|---|
| 3552 | "'rush' is not currently supported in loops." (or `'branch'`) | `rush`/`branch` lexically in a `loop`/`for`/`first` body, even in `race`/`sync` | Move it into a function |
| 3538 | "All the top level expressions in a `'race' macro` must be async…" | A `race` arm without a `<suspends>` call | Every arm awaits |
| 3538 | "At least two top level expressions in a `sync` must be async…" | `sync` with under 2 async arms | Drop `sync` |
| 3512 | "This 'spawn' macro has the 'no_rollback' effect…" | `spawn`/`branch` in `<transacts>` | Spawn from default-effect code |

## Attributes and warnings

| Code | Message | Cause | Fix |
|---|---|---|---|
| 9005 | "Unsupported attribute value expression: invocation" (plus 3512) | `Categories := array{CatFn("A")}` | `CatCombat<localizes>:message = "Combat"`, `array{CatCombat}` |
| 3509 | — | `Categories := array{"Inline"}` | Same |
| 3593 | epic_internal | `@available`, `@category`, `@display_name`, `@doc`, `@import_as` | `@editable` family only |
| 2302 | "Unreachable wildcard ('_') case when using a closed enumerator" | `_` arm on a closed enum | Drop `_` |
| 2304 | "'…' is experimental, and its use will prevent you from publishing your project." | `@experimental` API; `[42.30]` ability layers, quests | Remove before publishing |

## Runtime (log text)

Unrecoverable: ends the active content scope (whole task group), unlike `<decides>` failure. Limits are hotfixable.

| Log text | Cause | Fix |
|---|---|---|
| "Infinite script recursion (120 calls) detected - see log for stack trace" (ErrRuntime_InfiniteLoop) | 120 nested frames, awaiting callers included | `loop` + `var`; depth cap |
| "Runaway loop detected (over 100000000 iterations)" | 100M loop iterations in one tick | `<suspends>` driver, `Sleep(0.0)` between slabs (`Sleep(-1.0)` resets nothing) |
| "Script (…) has exceeded its maximum running time…" | 9.0 s in one task resume | Same |
| "A math intrinsic failed." | 64-bit int overflow | Range-check |
| — | Float op producing NaN (`0.0/0.0`) | Guard operands |
| "User Message: '…'" | `Err("…")`; a Launch Session editor may then block on a dialog (observed once) | `<decides>` for expected failure |
| "(Rolling Back)" on a `Print` | `Print` in the `Err`'s transaction | Detail in the `Err` message |
| — | Inactive `player` as a module `weak_map` key | `if (Player.IsActive[])` |
| "Super method chain is broken during …" (warning) | Hook skipped `(super:)`; harmless | Call `(super:)` |
| "A component of type(…) already exist on this entity(…)" (warning) | Second component of one `<final_super>` group; skipped | One per group per entity |
