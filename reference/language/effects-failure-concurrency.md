# Effects, Failure & Concurrency

The three tightly-coupled systems that trip up imperative habits the most. **Read this before writing any function signature.**

---

## 1. The effect system

Effects describe what a function may do beyond returning a value. They are written `<specifier>` between the parameter list and the return colon, and they **propagate up the call chain** unless a construct hides them.

### Specifiers you write

| Specifier | Meaning | Combines with |
|---|---|---|
| `<computes>` | Pure: no heap read/write/alloc, cannot fail | the additive heap bits (`<computes><reads>` = `<reads>`); **not** `<transacts>`/`<converges>` (3565) |
| `<reads>` | Read-only heap access (= `<computes>` + reads) | additive: `<writes>`, `<allocates>` |
| `<writes>` / `<allocates>` | Write existing / allocate observably-unique mutable heap (each = `<computes>` + its bit) | additive: each other, `<reads>` |
| `<transacts>` | Read + write + allocate heap, **rollback-capable** | **exclusive**: 3565 with `<reads>`/`<writes>`/`<allocates>`/`<computes>`/`<converges>` |
| `<decides>` | **Failable** — "0 or 1 values" | additive; **not** `<suspends>` (3656) |
| `<suspends>` | Async — can yield/await | additive; **not** `<decides>` (3656) |
| `<converges>` | Guaranteed termination — **native-only** (3565 on your own code) | — |

Heap effect lattice: `<computes>` <: `<reads>` <: `<transacts>`. Fewer effects = subtype (a `<computes>` function is usable where `<transacts>` is expected).

- **Specifier order is irrelevant**, but a **duplicate** (`<transacts><transacts>` → "Redundant effect attribute") or a **conflicting** pair ("cannot be combined") is a 3565 **error** for every effect — there's no warning variant.
- **`<varies>` is deprecated** — remove it if you see it in legacy code.
- **`<no_rollback>` cannot be written** as a specifier — it's only part of the *default*.
- **`<predicts>`** (client-speculative) is real, but **creators can't declare it** (3593 on a function, field or method). You can call `<predicts>` functions and read/subscribe to `<predicts>` fields and events from ordinary or `<transacts>` code. `[4300+]` many engine APIs carry it — `Print`, `Sleep`, `Err`, math/string utils, SpatialMath, `GetComponent(s)`, `component.Entity`, mesh `EntityEnteredEvent`/`EntityExitedEvent`, sound/particle `Play`/`Stop`, `FindDescendant/AncestorComponents`; `[42.30]` no creator-visible API has it. Treat it as part of the signature you read, never one you write.
- `[MaxVerse]` also has `<dictates>` and a cardinality lattice (`<fails>`/`<succeeds>`/`<ambiguates>`/`<iterates>`/`<abstracts>`/`<contradicts>`) — theoretical, not shippable.

### ⚠️ The default is `transacts|no_rollback` — the pairing rules

**An unannotated function has the effect set `transacts|no_rollback`.** The heap half means it may already read, write, allocate and call `<transacts>` functions. The `no_rollback` half is what bites: it **can't be called from `<transacts>` or `<computes>` code, or anywhere inside a failure context** (`<decides>` bodies, `if` conditions, `for` domains/filters, `option{}`/`logic{}`/`not`) — 3512 "…has the 'no_rollback' effect, which is not allowed by its context". Writing a heap specifier (`<computes>`/`<reads>`/`<transacts>`, …) replaces the default and drops `no_rollback`; failure is opted into with `<decides>`.

Therefore, two rules you must follow on *every* function:

1. **A `<decides>` function MUST also carry `<computes>`, `<reads>` or `<transacts>`.** A bare `<decides>` rescinds nothing (it stays `transacts|no_rollback` + decides), so it's callable only *directly* from another no_rollback `<decides>` body — not inside an `if`, not from `<transacts><decides>`.
2. **Any helper called from a `<decides>`/`<transacts>`/`<computes>` body or a failure context MUST carry a heap specifier** — even if it never fails and does no I/O. A plain `Helper(...):T = ...` is `no_rollback` and breaks its caller.

```verse
# WRONG — bare <decides>, and a no_rollback helper called from a transacts body
Check(X:int)<decides>:void = X > 0
SkipWS():void = loop { ... }
Parse()<decides><transacts>:int = SkipWS(); ...        # both fail to compile

# RIGHT
Check(X:int)<decides><computes>:void = X > 0
SkipWS()<transacts>:void = loop { ... }
Parse()<decides><transacts>:int = SkipWS(); ...
```

**Pick the heap partner by what the body actually touches.** There are *five* heap specifiers, not two. They map to the four fundamental heap effects (`reads`, `writes`, `allocates`) plus the two exclusive bundles at the ends of the lattice:

| Body does… | Specifier | Implies (effect set) |
|---|---|---|
| nothing to the heap — pure, deterministic | `<computes>` | `{}` (empty) |
| only *reads* mutable state (vars, mutable fields) | `<reads>` | `{reads}` |
| *writes* existing mutable state via `set` | `<writes>` | `{writes}` — accepted, but a field `set` inside `<writes>` alone still fails; in practice use `<transacts>` |
| *allocates* observably-unique mutable memory | `<allocates>` | `{allocates}` |
| any mix of read + write + allocate (the catch-all) | `<transacts>` | `{reads, writes, allocates}`, rollback-capable |

`<transacts>` is the *exclusive* catch-all: combining it with any other heap specifier (or `<computes>`) is 3565. `<reads>`, `<writes>`, `<allocates>` are **additive** — each is `<computes>` plus its own bit, so they stack (`<reads><allocates>`), `<computes><reads>` is legal (= `<reads>`), and `<transacts>` is simply all three at once. `<decides><reads>` is callable from `<reads><decides>`, not from `<computes>`. Lattice: `<computes>` <: `<reads>` <: `<transacts>`, with `<writes>`/`<allocates>` sitting between `<reads>` and `<transacts>`.

Practically: reach for `<computes>` when pure and `<transacts>` when you mutate or when in doubt (it subsumes everything). Use `<reads>` for read-only helpers, and the granular `<writes>`/`<allocates>` only when you deliberately want to restrict a signature.

> **A LOCAL `var` is not free — it disqualifies `<computes>`.** `<computes>` means *no heap effects at all*, and that includes a function's own locals: declaring `var X = ...` is `<allocates>`, `set X = ...` is `<writes>`, and reading it back is `<reads>`. So **any function that uses `var`/`set` in its body is at least `<transacts>`** (or the exact `<reads>`/`<writes>`/`<allocates>` it touches) — never `<computes>`, even if it's conceptually pure and touches no global state. Writing `Sum(A:[]int)<computes>:int = { var Acc = 0; for(X:A){set Acc += X}; Acc }` fails with 3512 ("effects not allowed: reads, writes, allocates"). Two fixes: (a) if a clean var-free form exists, use it and keep `<computes>` — recursion (`Pow(B,E)<computes> = if (E>0) then B*Pow(B,E-1) else 1`) or a `for`/`first` **comprehension** (building an array/collecting a result via `for(X:A){...}` is fine in `<computes>`; it's the mutable `var` cell that isn't); (b) otherwise mark it `<transacts>` and move on. Rule of thumb: `<computes>` bodies are expressions, comprehensions, and recursion — the moment you type `var`, the honest effect is `<transacts>`.

> **Reconciling sources:** the published *Verse book* says the default is `<transacts>`; others say "`<no_rollback>`". Both are halves of the same set, `transacts|no_rollback`: the body may touch the heap, but the function can't sit anywhere rollback is required. So **rely on nothing implicitly**: annotate every `<decides>` function — and every helper reachable from a rollback/failure context or from `<computes>`/`<transacts>` code — with `<computes>`, `<reads>` or `<transacts>`.

### ⚠️ `<no_rollback>` contexts (no rollback to rely on)

These execute as `<no_rollback>`. Failure inside them does **not** roll back, and you generally cannot run rollback-dependent `<decides>` work there:

- **Scene Graph lifecycle:** `OnAddedToScene`, `OnBeginSimulation`, `OnSimulate`, `OnEndSimulation`, `OnRemovingFromScene`, `OnReceive` (scene events).
- **Event signalling:** `Event.Signal(...)` (and any user wrapper whose `Signal` calls it), `listenable` signal paths.
- **`spawn{...}` and `branch{...}`** bodies.

**The mirror rule — `if`/`for` interiors ARE rollback contexts.** An `if` condition, a `for` domain (sources + filters), and every expression evaluated between them run transactionally. Consequences:

- **A no_rollback function may not be CALLED there** — even total, even when you only test its `logic` result. `if (Wallet.Add(...)?)` and `if (B.Claim(P)?)` are compile errors when `Add`/`Claim` signal events (3512). **Hoist the call out, then test:** `Added := Wallet.Add(...)` then `if (not Added?)`.
- **Every helper a `for`/`if` iterates or filters over needs a heap effect.** `for (O : Ownables())` fails to compile when `Ownables()` is a plain (no_rollback) function — annotate it `<transacts>`/`<reads>` like anything else called from a rollback context.
- Signal-free transactional variants are the fix on the callee side: pair `TrySpend(...):logic` (signals) with `Spend(...)<transacts><decides>` (mutation only) + a post-commit `NotifySpent(...)` for the event, so transactional call sites (multi-cost commits) can compose the mutation and fire events after the transaction.

**Real consequence:** a method that signals an event **must not be `<decides>`** — return a `logic`:

```verse
# Recompute() fires a StatChangedEvent (no_rollback), so this can't be <decides>.
TrySpend(Amount:float):logic =
    if (Current >= Amount):
        set Base = Base - Amount
        Recompute()         # signals an event
        true
    else:
        false
```

### Hiding effects

| Construct | Hides | Result |
|---|---|---|
| `if (Failable):` | `<decides>` | branches on success/failure |
| `option{ e }` | `<decides>` | `?t` (filled or `false`) |
| `logic{ e }` | `<decides>` | `logic` (`true`/`false`) |
| `spawn{ e }` | `<suspends>` | returns `task(t)` immediately |

### Forbidden / notable combinations

- **`<suspends>` + `<decides>` is forbidden (3656).** After yielding, rollback is impossible. To fail then suspend, hide the failure first: `option{Failable[]}` before `Sleep`.
- Constructors are implicitly `<transacts>`, may be `<decides>`, **never `<suspends>`**.
- `<writes>` implies divergence (a write can trigger reactive re-evaluation), so it isn't `<computes>`.

---

## 2. Failure as control flow (`<decides>`)

Verse has **no exceptions and no boolean control**. Expressions **succeed** (produce a value) or **fail** (produce nothing). `<decides>` marks functions that can fail.

**Failable expressions** (require a failure context):

| Expression | Fails when |
|---|---|
| `Arr[I]` | index out of bounds |
| `Map[K]` | key absent |
| `A / B` | integer divisor 0 |
| `Type[Value]` | downcast doesn't match |
| `X > 0`, `X = Y`, … | comparison false (returns left operand on success) |
| `Opt?` | optional is empty |
| `F[...]` | `F` is `<decides>` and fails |

**Failure contexts** and how they treat failure:

- **Handle** (consume): `if(e0){e1}else{e2}` (e0), `for(e0){e1}` (e0 filter), `first(e0){e1}` (e0 filter), `option{e}`, `logic{e}`, `not e`, `e0 or e1` (e0).
- **Pass through** (propagate): `<decides>` function body, `e0 and e1`, `e0; e1`, `if` branches, `first` bodies, `case` arms, `block{e}`, `return e`.
- **Disallow:** `loop{e}` (retracts the failure context — wrap with `if`), `for` bodies (a fallible expression there is 3512 — test in the filters), `defer{e}`, non-`<decides>` function bodies, `spawn{e}`, `case` scrutinee, `sync`/`race`/`rush` arms.

**Idioms:**

```verse
if (P := Players[Name]):        # combine test + bind; P valid only in then-branch
    Use(P)
Result := A[] or B[] or C[]     # first success (all-failable chain still propagates)
Valid  := for (X : Items, Pred[X]) { X }   # filter
First  := first{ E : Gen }      # first of a generator (<decides>)
Opt    := option{ Arr[0] }      # decides → ?t     (boundary conversion — see below)
Flag   := logic{ Cond[] }       # decides → logic  (boundary conversion — see below)
not Map[K]                      # succeeds iff K absent
```

**Style: propagate failure as far as possible.** Failure *is* Verse's composition mechanism — a `<decides>` chain reads top-to-bottom, needs no re-testing, and keeps every speculative effect in one rollback scope. Converting early into data (`option{...}`, `logic{...}`, `X[] or Default` sentinels) is failure with extra steps: each caller must unwrap/re-test, and the rollback link is severed. So keep helpers `<decides>` (returning the useful value, not a `logic`), consume failure with `if` at the genuine decision point, and reserve the converters for boundaries that force a value: storing into a field, an `@editable` default, hiding `<decides>` before `<suspends>`, or the `<no_rollback>` frontier (a signalling `TryX(...):logic` wrapper around a failable transactional core).

**More idioms:** `Type[Value]`/`Type(Value)` casts apply to **classes/interfaces only** (not primitives; a struct target is 3552) and need no `<castable>`. Wrap a failable *mutation* in `logic{ set Map[K] = V }` to run it and discard failure. `false?` yields `:logic` — if a branch needs another type, follow with `Err("…")` (yields `:false`, type-checks anywhere) or use a real failable check.

**Anti-patterns:** no `return` out of a failure context — it's 3535 in an `if` condition, a `for` header/filter, or anywhere but the tail of a `<decides>` body (incl. a `for` body inside one), and 3534 when the `for` is itself the function's result expression. To pick one element use `first`, not a `for` with `return`. (In a plain, non-failure function body, `return` inside a `for` body is a legal early exit.) Don't redundantly guard before an implicitly-failable op.

**Error vs failure:** `<decides>` = expected, recoverable, rolled back. `Err(Message:string)` = unrecoverable runtime error, yields `:false`: it **terminates the active content scope** — its whole task group is cancelled, not just the current task. A `Print` in the same transaction just before the `Err` is rolled back (it shows "(Rolling Back)" in the log). Litmus: **can the condition arise from correct code through the public API?** Bad index / missing key / can't afford = facts about the data → `<decides>`. Broken internal invariant (a state only a bug can produce, e.g. a container's encapsulated links corrupted) → `Err` — a `<decides>` there would be swallowed by `or Default` at call sites, disguising corruption as ordinary domain absence, and rollback can't repair corrupted state anyway. "Propagate failure as far as possible" applies to the first category only.

**Typed errors with `result`:** model recoverable, *inspectable* failures with `result(success_type, error_type)` (`MakeSuccess(...)`, `MakeError(...)`, `.GetSuccess[]`, `.GetError[]`). Common for `TryFire`/`Craft`/inventory ops:

```verse
TryFire(...)<suspends>:result(fire_success, fire_error) =
    if (OnCooldown[]). return MakeError(on_cooldown_error{})
    ...
    MakeSuccess(fire_success{})
```

---

## 3. STM rollback

In `<transacts>` (+ `<decides>`) contexts, mutations are **speculative** and roll back on failure:

```verse
Purchase(Cost:int)<decides><transacts>:void =
    set Gold -= Cost     # happens speculatively
    Gold >= 0            # if this fails, Gold is restored automatically
```

`not e` also rolls back `e`'s effects. Works for primitives, containers, and class fields. **Nested transactions** merge into the parent on commit and roll back independently on abort (an inner failure doesn't disturb the outer unless it propagates). `[VVM]`'s STM can also undo map-key changes, unification/placeholder state and spawned tasks — background only. For creators (BPVM), `spawn` and `branch` carry `no_rollback`, so they're 3512 inside any `<transacts>` body. **But remember**: lifecycle methods, signalling, and `spawn`/`branch` are `<no_rollback>` — mutations there are not rolled back.

---

## 4. Concurrency

### Structured primitives

| Expr | Completes | Cancellation | Returns |
|---|---|---|---|
| `sync` | all arms | — | tuple of results (static arm order) |
| `race` | first arm | cancels losers | winner's result |
| `rush` | first arm | losers keep running *until this scope exits* | first result |
| `branch` | immediately | ends with parent | void (fire-and-forget child) |

```verse
race:
    block:
        Sleep(5.0)
        "timeout"
    block:
        E.Await()
        "done"
```

Intuition: **`sync` is AND, `race` is OR.** They compose — the everyday shape is a ready-check ("start when both teams are ready, or after 60s regardless"); the timer firing cancels a half-done ready-check:

```verse
AwaitRoundStart()<suspends>:void =
    race:
        sync:
            AwaitTeamReady(TeamA)
            AwaitTeamReady(TeamB)
        Sleep(60.0)   # force-start fallback
    StartRound()
```

> **Structured-concurrency guarantee.** Every `sync`/`race`/`rush`/`branch` task is bounded by the scope that *contains* the expression. When that scope exits — returns, fails, or is itself cancelled — **all tasks it manages are cancelled and cleaned up.** You never leak a task by leaving its scope; conversely a task lives only as long as its scope keeps running.

- **≥2 arms** for `sync`/`race`/`rush`. Every top-level `race` arm must be async — contain a `<suspends>` call (arm `1` or a non-suspending call is 3538) — and `sync` needs at least 2 async arms (3538). An async arm that finishes **without actually suspending** wins immediately, before any tick.
- **No `rush`/`branch` lexically inside a `loop`/`for`/`first` body** — 3552 "'rush' is not currently supported in loops", even when nested inside a `race`/`sync` there. Calling a function that uses them from a loop is fine; `race`, `sync` and `spawn` in loops are fine.
- **`spawn`/`branch` are `no_rollback`**: 3512 inside `<transacts>`; fine in unannotated functions.
- **No iterative form.** `race(E : Gen){ E.Task() }` does **not** exist (neither do `sync(...)`/`rush(...)` iterated). To race over a dynamic set, spawn each as a task and coordinate manually, or restructure with `event`s. (The compiler has internal `*Iterated` node types, but they are not shippable Verse.)
- `sync`/`race`/`rush` arms **cannot be `<decides>`** (conflict with `<suspends>`).
- **`defer` in a losing `race` arm:** a suspended losing arm's defers run on cancellation, *before* the code after the `race`. BPVM exception (all creator Verse): a *leftover* arm — one still running when the race resolves (e.g. it signalled the winner) — is cancelled only at its next suspend; if the enclosing coroutine has finished by then, its defers are **dropped**, and the post-race code runs before the leftover arm's remaining code. `[BPVM]` also has known cancellation bugs (branches/rush arms may outlive their context). So don't rely on defers in cancelled arms alone; don't signal an event that wakes a `branch` in the same coroutine from a `sync`/`rush` arm.
- **`rush` is rarely the right tool.** Its "losers keep running" lasts only while the **enclosing scope keeps running after the `rush`** — so if the `rush` is a function's tail expression, the losers are cancelled the instant it returns (behaving like `race`, minus the point). To run work concurrently and stop it when something else finishes, use a **`race` loser one scope up**, or a `branch`.
- **`race` same-tick tie-break:** if two arms complete on the same tick, the **earlier (static-order) arm wins**; `race` may skip spawning later arms once one completes.
- **`sync` returns its tuple in static arm order**, not completion order.
- **No `return` out of a concurrency body:** `return` inside `race`/`rush`/`sync` arms, `branch`, `spawn` or `defer` is a compile error — make the result the arm's value and return after the construct. `break`-ing a loop that lives inside a `branch` is also disallowed.

### `spawn` (unstructured)

```verse
T:task(int) = spawn{ AsyncFunc() }   # T.Await() for the result
spawn{ FireAndForget() }             # no handle
spawn. F()                           # dot/colon forms also valid
```

- The spawned function **must be `<suspends>`**. Single call only (`spawn{F(); G()}` is an error). Spawned tasks are **independent** (not children) and survive their spawner's cancellation. The `spawn` body is `<no_rollback>`.

### `task(t)` & cancellation

`task(t)` is `class<abstract><final>(awaitable(t))` — a **holdable handle** to a running async op, and `spawn` is the only construct that returns one (`T := spawn{ F() }`, then `T.Await()` anywhere later, even after the spawning scope is gone). `Await()<suspends>:t` (public; callable multiple times; **sticky** — a finished task returns its cached result immediately). A task moves through **Active → Completed/Canceled → Settled** (terminal); **double-cancellation is a no-op**. Cancellation is **cooperative** — a task runs to its next suspension point; insert `Sleep(0.0)` in long loops. Defers run during cancel (LIFO). Cancelling a parent cancels children recursively (LIFO); spawned tasks are not children. **`task.Cancel()` is `<epic_internal>`** — not public API right now (pending a `<suspends>` self-cancel redesign), so you can't cancel a held task directly; end its managing scope instead.

### `first` (take one; pairs with generators)

`first` is like `for` but returns the **first** value reaching its body and **fails (`<decides>`)** if none:

```verse
first (E : MyGen, SomeFilter[E]) { E }    # first matching
Item := first{ E : MyGen }                # shorthand — first item of a generator, no array conversion
Idx  := first (I -> V : Arr; V = Target) { I }
```

Use it to pull one result from Scene Graph `Find*` queries (which return `generator(t)`).

### Events

```verse
E := event(int){}            # parametric event
E.Signal(42)                 # producer (no_rollback)
V := E.Await()               # consumer (FIFO), <suspends>
```

- `event(t)` is **non-sticky** (a late `Await` after `Signal` waits forever). Subscribers/awaiters resume **FIFO**, a `Signal` runs the awaiting code **immediately** (up to its next suspend), multiple signals before the next tick are **separate triggers**, and signalling is **reentrant-safe** (you may signal from within an await handler). **Sticky/subscribable event *classes* are not engine API (not in the 42.x digests)**, and on 42.x `event(t)` is only `signalable`+`awaitable` (no `Subscribe`) — a subscribable wrapper over `event(t)` is user code (`../patterns.md` §2). `[4300+]` `event(t)` implements `listenable(t)` (so it has `Subscribe`), and `MakeProxyListenable` exists. If you need last-signal memory, store it in a `var` beside the event.
- Interfaces: `awaitable(t)` (`.Await()`), `signalable(t)` (`.Signal(v)`), `subscribable(t)` (`.Subscribe(cb)<transacts>→cancelable`), `listenable(t)` = awaitable+subscribable (most engine events are `listenable`), `cancelable` (`.Cancel()<transacts>`).
- Device events are plain `listenable(agent)` / `listenable(?agent)` / `listenable(tuple())` (the old `device_event_*` wrapper types are gone in 42.00).
- Pattern: components expose `SomeEvent():listenable(payload)`; you `Subscribe` in `OnBeginSimulation`/`OnAddedToScene`, store the `cancelable`, and `Cancel()` it in `OnEndSimulation`/`OnRemovingFromScene`.

### Timing

`Sleep(Seconds)<suspends>`: `0.0` = yield until next tick (use to avoid hogging the frame in a loop); `Inf` = never completes except on cancel (handy as a non-winning `race` arm); `< 0.0` = completes immediately without yielding (there's no `NextTick()`; `Sleep(0.0)` is the tick boundary). `GetSecondsSinceEpoch()` / `GetSimulationElapsedTime()` are constant within a transaction (replay determinism).

**Runtime limits** (BPVM; config values, so hotfixable): recursion depth **120** frames (counting the awaiting caller chain across suspensions); **100M** loop iterations per world tick; **9.0 s** wall clock per task resume. Hitting one is an unrecoverable runtime error that terminates the content scope (like `Err`). `Sleep(0.0)` resets these counters; `Sleep(-1.0)` returns without suspending and resets nothing — so long loops need a periodic `Sleep(0.0)`.

---

## 5. Reactive / live variables `[VVM]` — not available to creators

VerseVM-only reactive bindings that also require Epic-internal access: for creators, `live`/`await`/`upon`/`when`/`batch` are 3506 "Unknown identifier" on **every** VM. Background, so you can recognize them — don't write them:

- `var live X:int = Expr` (mirrors changes), `live Y:int = Expr` (read-only reactive). Also an input→output form: `var Base->Health : Clamp.Evaluate = 50` (independent access control via `var In<private>->Out<public>`), and functions-as-types for liveness (`var X:Multiply` where `Multiply` has `<reads>`). Live vars need an explicit type and **can't be module-scope or class fields**.
- `when (Guard) { Body }` returns a cancellable `task(void)` (runs every time Guard changes), `upon (Guard) { Body }` returns `task(int)` (fires once), `await{ Expr }` suspends until Expr changes — the `await{ X = Y }` form waits until the condition holds and works on array/map/struct elements `[VVM]`. You **cannot `break`/`return`** from these bodies; a guard's condition can't use `<suspends>`/`<writes>`/`<allocates>`. A plain `set` on a live var **cancels** its reactive binding; `await` respects transactions (rolled-back changes don't trigger).
- Dependency tracking is **runtime, not static**. Cycles re-evaluate to a fixed point (stable when comparable), and because a write may re-trigger, **`<writes>` implies `<diverges>`**.
- `batch: ...` groups mutations so reactive triggers fire once: notifications fire in trigger-registration order, a variable that changed multiple times delivers only the first, nested batches act as one, a failed batch triggers nothing, and `batch` can't contain `<suspends>`. Guards must be side-effect-free (`<reads><computes><decides>`, no `<writes>`/`<allocates>`).
