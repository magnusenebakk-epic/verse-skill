# Concurrency

`<suspends>` coroutines, `sync`/`race`/`rush`/`branch`, `spawn` and `task(t)`, cancellation, events, `Sleep`, and the runtime limits. The effect rules around `<suspends>` and `no_rollback` are in `effects.md`; `defer` and `loop` in `control-flow.md`; the rest of the `/Verse.org` library in `verse-org.md`; component lifecycle (`OnSimulate`) in `../apis/scene-graph.md`.

## Mental model

**Time is part of the program.** A `<suspends>` function is a coroutine: it can stop in the middle of its body (for a duration, for an event, for another coroutine) and continue later with its locals intact. Calling one waits for it. There is no `await` keyword, no promise and no callback chain: "open the gate, wait three seconds, close it" is three lines in a row.

**One task runs at a time.** All running Verse belongs to tasks. The simulation advances in ticks (updates); a task runs, uninterrupted, until it suspends or finishes, and only then does another run. Scheduling is cooperative, never preemptive. That is why there are no threads, locks or data races: between two suspension points no other task runs, except the ones you start or wake yourself with `spawn` or `Signal`. Two obligations follow. After any suspension, state you read earlier may have been changed by other tasks, so read it again. And a task that computes without suspending stalls everything else, so the runtime kills it (Runtime limits).

**Lifetimes follow the shape of the code.** `sync`, `race`, `rush` and `branch` start child tasks that are bounded by the code that started them: when a `race` is won the other arms are cancelled, when a function returns its `branch` is cancelled, and cancelling a task cancels whatever it is waiting on. You keep no handles and stop nothing by hand; a timeout is a `race` against `Sleep`. `spawn` is the one unstructured escape hatch, and nothing in creator code can cancel what it starts.

**Cancellation happens only at suspension points.** A suspended task that is cancelled never resumes; it unwinds from where it stopped and runs its `defer` blocks. A task that is running when it gets cancelled carries on to its next suspension. Code never observes "I was cancelled": it just does not continue.

**Events are meeting points, not queues.** `Signal` hands a value to whoever is waiting at that moment and runs them on the spot. Nothing is stored for later arrivals.

**Suspending and failing do not mix.** Failure relies on rollback, and work done before a suspension is already visible to other tasks. So `<suspends>` and `<decides>` exclude each other, and no `<suspends>` call may sit in a failure context.

## Core forms

A coroutine reads top to bottom; each line waits for the one before it. (`Sleep` is in `/Verse.org/Simulation`, `event` in `/Verse.org/Verse`.)

```verse
gate := class:
    var IsOpen:logic = false

    OpenFor(Seconds:float)<suspends>:void =
        set IsOpen = true
        Sleep(Seconds)          # this task waits here; other tasks run meanwhile
        set IsOpen = false
```

`sync`: start every arm, continue when all have finished. Its value is a tuple in arm order.

```verse
LoadLayout()<suspends>:string =
    Sleep(2.0)
    "Canyon"

CountContestants()<suspends>:int =
    Sleep(0.5)
    8

PrepareRound()<suspends>:int =
    Setup := sync:
        LoadLayout()
        CountContestants()
        block:                  # several steps in one arm
            Sleep(1.0)
            Sleep(1.0)
    Setup(1)                    # the second arm's value, whichever arm finished first
```

`race`: start every arm; the first to finish wins and the others are cancelled. Its value is the winner's, so end every arm with a value of one type to learn which arm won.

```verse
capture_outcome := enum { Captured, TimedOut }

AwaitCapture(FlagTaken:event(), Limit:float)<suspends>:capture_outcome =
    race:
        block:
            FlagTaken.Await()
            capture_outcome.Captured
        block:
            Sleep(Limit)
            capture_outcome.TimedOut
```

`branch` starts its body and carries straight on; `rush` continues when the first arm finishes and leaves the others running. Both are cut off when the enclosing function returns.

```verse
RunIntro(Bell:event())<suspends>:void =
    branch:
        loop:                   # background: ring once a second while RunIntro runs
            Bell.Signal()
            Sleep(1.0)
    rush:
        Sleep(3.0)              # title card
        Sleep(10.0)             # walls rising: still running below
    Sleep(8.0)                  # players spawn at 3 s; the walls finish at 10 s
    # returning (at 11 s) cancels the bell loop
```

`spawn` starts one `<suspends>` call from non-suspending code and returns a `task(t)` that no scope owns; `Await` collects the result.

```verse
using { /Verse.org/Concurrency }        # task(t) and awaitable(t) live here

FindRoute(Goal:int)<suspends>:int =
    Sleep(0.5)
    Goal * 2

scout := class:
    var Search:?task(int) = false

    Begin(Goal:int):void =              # not <suspends>
        Started := spawn{FindRoute(Goal)}   # outside option{}: spawn is rejected in a failure context
        set Search = option{Started}

    Result()<suspends>:int =
        if (Running := Search?) then Running.Await() else 0
```

An event as a private field with a `listenable` view: `Signal` to produce, `Await` in a flow, `Subscribe` for a callback.

```verse
scoreboard := class:
    var Total:int = 0
    Scored<private>:event(int) = event(int){}
    ScoredEvent<public>()<computes>:listenable(int) = Scored    # Await/Subscribe, no Signal

    AddPoints<public>(Points:int):void =    # no specifier: Signal is rejected in <transacts> code
        set Total += Points
        Scored.Signal(Points)               # runs every waiting task and callback before returning

LogPoints(Points:int):void = {}

WatchScores(Board:scoreboard)<suspends>:int =
    Subscription := Board.ScoredEvent().Subscribe(LogPoints)    # called on every Signal until cancelled
    First := Board.ScoredEvent().Await()                        # suspends until the next Signal
    Subscription.Cancel()
    First
```

### Patterns

Timeout: race the wait against `Sleep`. `false` is the empty option.

```verse
using { /Verse.org/Concurrency }        # awaitable(t)

AwaitOrTimeout(Source:awaitable(t), Seconds:float where t:type)<suspends>:?t =
    race:
        block:
            Payload := Source.Await()
            option{Payload}
        block:
            Sleep(Seconds)
            false

AwaitInteract(Pressed:event(int))<suspends>:int =
    Result := AwaitOrTimeout(Pressed, 5.0)      # bind first: no <suspends> call in an `if` condition
    if (Presser := Result?) then Presser else -1
```

Ready check: `sync` is AND, `race` is OR. Start when both teams are ready, or after 60 s regardless.

```verse
AwaitRoundStart(RedReady:event(), BlueReady:event())<suspends>:logic =
    race:
        block:
            sync:
                RedReady.Await()
                BlueReady.Await()
            true                # both ready
        block:
            Sleep(60.0)
            false               # forced start; the half-finished sync is cancelled
```

A long-running coroutine that cleans up in `defer`. It never returns; it ends by being cancelled (as a `race` arm, a `branch`, or a component's `OnSimulate`). Use the second form whenever the body waits inside a `sync` or `race`: on creator builds the plain `defer` is then skipped (Cancellation and `defer`).

```verse
beacon := class:
    var Lit:logic = false
    var Pulses:int = 0

    Run()<suspends>:void =
        set Lit = true
        defer:
            set Lit = false     # on cancellation as well as on normal exit
        loop:
            set Pulses += 1
            Sleep(2.0)

    RunBoostable(Boost:event())<suspends>:void =
        set Lit = true
        branch:                 # the guard: cancelled together with RunBoostable
            defer:
                set Lit = false
            Sleep(Inf)
        loop:
            race:               # next pulse after 2 s, or at once when boosted
                Sleep(2.0)
                Boost.Await()
            set Pulses += 1
```

Waiting on any of N events. There is no `race` over a collection, so forward every source into one private event and await that (shown for an `int` payload). For racing arbitrary `<suspends>` functions, use the recursive split in `../patterns.md` §9.

```verse
first_of := class:
    Fired:event(int) = event(int){}
    Forward(Payload:int):void = Fired.Signal(Payload)

AwaitAny(Sources:[]listenable(int))<suspends>:int =
    Funnel := first_of{}
    Links := for (Source : Sources) { Source.Subscribe(Funnel.Forward) }
    defer:
        for (Link : Links) { Link.Cancel() }     # stop forwarding, whoever won
    Funnel.Fired.Await()
```

Subscription lifetimes. A subscription lasts until its `cancelable` is cancelled, not until the subscriber goes away: store it and cancel it in the matching teardown, or tie it to a coroutine's scope with `defer`. Component wiring is in `../patterns.md` §1–2.

```verse
kill_feed := class:
    var Lines:[]string = array{}
    var Subscriptions:[]cancelable = array{}

    OnElimination(Name:string):void =
        set Lines += array{Name}

    Start(Eliminated:listenable(string)):void =
        set Subscriptions += array{Eliminated.Subscribe(OnElimination)}

    Stop():void =
        for (Subscription : Subscriptions) { Subscription.Cancel() }
        set Subscriptions = array{}

CountEliminations(Eliminated:listenable(string), Seconds:float)<suspends>:int =
    Feed := kill_feed{}
    Subscription := Eliminated.Subscribe(Feed.OnElimination)
    defer:
        Subscription.Cancel()
    Sleep(Seconds)
    Feed.Lines.Length
```

Slicing a long computation across ticks. Each `Sleep(0.0)` is also a point where the task can be cancelled.

```verse
SumOfSquares(Values:[]int)<suspends>:int =
    var Total:int = 0
    for (Index -> Value : Values):
        set Total += Value * Value
        if (Mod[Index, 1000] = 999):
            Sleep(0.0)
    Total
```

## Rules and edge cases

### Scheduling and suspension points

- A task runs without interruption until it suspends or finishes. The only other code that runs inside such a stretch is what the task itself starts or wakes: arms, a `branch`, a `spawn`, the awaiters and callbacks of an event it signals.
- A suspension point is a place where the task actually waits: `Sleep`, an `Await` that has to wait, a concurrency expression whose arms wait, or a call to a function that does one of these. A `<suspends>` function that returns without waiting completes inline, like an ordinary call, with no tick in between.
- Concurrent work starts at once and in written order. Each arm, a `branch` body and a `spawn`ed call run up to their first suspension before control moves on to the next arm or the next statement.
- A tick is one simulation update. `Sleep(0.0)` resumes on the next one.

### `<suspends>`

- Write it after the parameter list: `F()<suspends>:t`. Call it with `()`. It is callable only from `<suspends>` code or as the operand of `spawn`; anywhere else is 3512 "…has the 'suspends' effect, which is not allowed by its context".
- Entry points creators get: a component's `OnSimulate()<suspends>`, a `creative_device`'s `OnBegin()<suspends>`, and `spawn` from any code without effect specifiers, such as an event callback.
- A coroutine carries `<suspends>` and no heap specifier (`effects.md`). `<suspends><decides>` is 3656. A `<transacts>` function cannot call a `<suspends>` one (3512).
- No `<suspends>` call in a failure context: an `if` condition, a `for` header, `option{}` are 3512 ("suspends, no_rollback"). Bind first: `Result := AwaitChoice()`, then `if (Choice := Result?)`.
- Allowed positions: a statement, an argument, either branch of an `if`, a `for` or `loop` body (iterations run one after another).
- Not allowed: a `<suspends>` call in a `defer` body (3512) or a field default (3582); `<suspends>` on a `<constructor>` function (3604).
- An override may drop `<suspends>` but cannot add it. In function types, `type{_()<suspends>:void}` also accepts a non-suspending function; the reverse is 3509.

### `sync`, `race`, `rush`, `branch`

| | Continues when | The other arms | Value |
|---|---|---|---|
| `sync` | every arm has finished | n/a | tuple of the arms' values, in arm order |
| `race` | the first arm finishes | are cancelled | that arm's value |
| `rush` | the first arm finishes | keep running until the enclosing function returns | that arm's value |
| `branch` | immediately | the body runs until it ends or the enclosing function returns | none |

- An arm is one top-level expression of the block; use `block:` for several steps. Brace form: `race{A(), B()}` (`;` also separates arms). Arms nest freely.
- `sync` yields `tuple(t0, t1, …)`: index it with `Setup(0)`. The order is the written order, not completion order.
- `race` and `rush` yield the nearest common supertype of the arms. Arms of unrelated types (`int` and `void`, `int` and `string`) do not give `int`: using the result as one is 3509/3510. An arm that can never win still needs a final value of the result type.
- `race` tie-break: when two arms finish on the same tick, the earlier arm wins. An arm that finishes without suspending wins on the spot: earlier arms have run up to their first suspension, and later arms are never started (measured on a 44.10 Launch Session), so put no required side effect at the top of a later arm.
- [BPVM] `rush` losers and `branch` bodies are cancelled when the function that contains the expression returns. A `rush` in tail position therefore cancels its losers at once and behaves like `race`. For work that must continue, put the `branch` in the longer-lived caller or use `spawn`.
- [BPVM] A `branch` or `rush` loser started inside a `sync` or `rush` arm keeps running after that arm finishes. Do not rely on it either stopping or continuing there.
- `branch` yields no usable value, and its body must contain an async expression (3538).

### Arm rules

| Rule | Code |
|---|---|
| `sync`/`race`/`rush` with fewer than two arms | 3539 |
| A `race` or `rush` arm that is not async: a literal, an immediate call, an `if` with an immediate branch | 3538 |
| `sync` with fewer than two async arms (further immediate arms are fine) | 3538 |
| A failable expression directly in an arm or a `branch` body (wrap it in `if`) | 3512 |
| `sync`/`race`/`rush`/`branch` outside `<suspends>` code | 3512 |
| `rush` or `branch` lexically inside a `loop` or `for` body, even nested in a `race`/`sync` there: "'rush' is not currently supported in loops" | 3552 |
| An iterated form, `race(X : Xs)`, `sync(…)`, `rush(…)` | 3552 |
| `break` from inside an arm, aimed at a `loop` around the expression | 3581 |
| `return` inside `branch` (inside `spawn`: 3551) | 3556 |
| `branch` in a function with a heap specifier (`<suspends><transacts>`) | 3512 |
| A name bound in an arm, used after the expression (each arm is its own scope) | 3506 |

- `race`, `sync` and `spawn` are allowed in `loop` and `for` bodies. So is a call to a function that contains `rush` or `branch`, but that background work ends when the called function returns. To start one background task per element, `spawn`; for a structured fan-out, `../patterns.md` §9.
- `return` inside a `sync`/`race`/`rush` arm compiles and returns from the enclosing function, abandoning the other arms; do not rely on the order in which the pending `defer`s then run. Prefer ending the arm with a value and returning after the expression.

### `spawn` and `task(t)`

- `spawn{F(Args)}` takes exactly one call to a `<suspends>` function. Two expressions: 3508. A non-suspending call or a literal: 3538. Empty: 3539. A `block`: 3502. Spellings: `spawn{F()}`, `spawn. F()`, `spawn:` + indented call. Wrap multi-step work in one `<suspends>` function.
- It works in non-suspending code, but it is `no_rollback`: 3512 in a function with a heap specifier (`<transacts>`, …) and in any failure context (an `if` condition, `option{}`).
- Only the outer call is spawned. Its arguments and receiver are evaluated first, by the spawning code, so a `<suspends>` call among them is 3512.
- The call runs immediately up to its first suspension, then `spawn` returns. The task is not a child of the spawning code: it survives that code's return and cancellation.
- `task(t)` (`/Verse.org/Concurrency`; naming the type without that `using` is 3506) gives creators one member: `Await()<suspends>:t`. It waits for the result; awaiting a finished task returns at once; any number of tasks may await the same one.
- [BPVM] `Await` on a task whose function returned without ever suspending does not complete reliably. Make a function you intend to await suspend at least once.
- Creators cannot cancel a task or query its state: `Cancel()`, `Active[]`, `Completed[]` and the other state queries are 3593 (epic_internal). To make spawned work stoppable, have the spawned function race its work against a stop event: `race{Work(), Stop.Await()}`.

### Cancellation and `defer`

- What cancels creator code: losing a `race`; the return of the function that holds a `branch` or `rush`; the cancellation of whatever is waiting on it (cancellation cascades into callees and nested arms); the engine ending a coroutine it started (`OnSimulate` is cancelled before `OnEndSimulation`).
- A suspended task is cancelled where it waits and never resumes. A running task continues to its next suspension and is cancelled there. Code with no suspension point cannot be cancelled.
- Unwinding runs the `defer`s that were reached, innermost first, through every suspended caller. The losers of a `race` unwind before the code after the `race` runs. A `defer` body cannot suspend or fail (3512) but may `spawn` (`control-flow.md`).
- [BPVM] If a function or arm is cancelled while it is suspended inside its own `sync` or `race`, the `defer`s it registered before that expression do not run. A `defer` inside a `branch` body does run when the branch is cancelled, so park the cleanup in a guard branch (`RunBoostable` above), or do it where the engine guarantees a call (`OnEndSimulation`).
- [BPVM] When a running arm makes a sibling win its `race` (it signals the event the sibling awaits), the code after the `race` runs first; the signalling arm then continues to its next suspension and is cancelled there. If the enclosing function has finished by then, that arm's `defer`s are skipped. Put no code after such a `Signal` and no `defer` in that arm.
- [BPVM] Avoid signalling, from a `sync` or `rush` arm, an event that a `branch` of the same function awaits: the suspended sibling arms can restart from their beginning.

### Events

- `event(t)` is a class: create one with `event(t){}`, normally as a field. `event()` has no payload: `Signal()`, callback `():void`. A tuple payload arrives as one tuple from `Await` and as separate parameters in a callback.
- Members: `Await()<suspends>:t`, `Signal(Val:t):void`, `Subscribe(Callback:type{_(:t):void})<transacts>:cancelable`.
- `Signal` wakes every task waiting in `Await`, in the order they started waiting, and calls every subscribed callback, all before it returns. Each woken task runs until its next suspension. The order among callbacks, and between callbacks and awaiters, is unspecified.
- Not sticky: a `Signal` with nobody waiting is lost, and an `Await` begun while a `Signal` is being delivered waits for the next one. A looping awaiter receives every signal only while it is back in `Await`. For "latest value" semantics keep a `var` beside the event.
- `Signal` has no effect specifier, so it is `no_rollback`: 3512 in a function with a heap specifier (`<transacts>`, with or without `<decides>`) and in any failure context (`effects.md`). `Subscribe` and `Cancel` are `<transacts>`: allowed there, and undone if the enclosing failure context fails.
- Signalling is reentrant: an awaiter or a callback may signal the same event.
- A callback is a function or method that takes the payload and returns `void`. `<suspends>` and `<decides>` callbacks are 3509; `spawn` from the callback to do async work. Cancelling a `cancelable` twice is harmless; subscribing a callback twice calls it twice.
- The interfaces, usable as parameter types to hand out one capability, and implementable by creator classes:

| Interface | Module | Member |
|---|---|---|
| `awaitable(t)` | `/Verse.org/Concurrency` | `Await()<suspends>:t` |
| `signalable(t)` | `/Verse.org/Verse` | `Signal(Val:t):void` |
| `subscribable(t)` | `/Verse.org/Verse` | `Subscribe(Callback:type{_(:t):void})<transacts>:cancelable` |
| `listenable(t)` | `/Verse.org/Verse` | `awaitable(t)` + `subscribable(t)`; the type of engine events |
| `cancelable` | `/Verse.org/Verse` | `Cancel()<transacts>:void` |

- `event(t)` implements `signalable(t)`, `awaitable(t)` and `listenable(t)`. `listenable()` and `subscribable()` mean payload `tuple()`.
- Typing an event as `listenable(t)` hides `Signal` (3506), but the object is still the event. Code that can name a non-parametric subclass of it (`score_event := class(event(int))`) gets it back with `score_event[View]`; a cast to `event(t)` itself is a parametric cast, which 44.10 rejects (`types.md`). `MakeProxyListenable(View)` (`<reads>`, so not callable from `<computes>` code) returns a `proxy_listenable(t)` that forwards `Await` and `Subscribe` and is not the event, so nothing casts it back.

### `Sleep` and time

- `Sleep(Seconds:float)<suspends>:void`, in `/Verse.org/Simulation` (not `<predicts>` on 44.10; `effects.md` → `<predicts>`).
- `Sleep(0.0)` waits until the next tick: the smallest possible wait, and the way to yield.
- `Sleep(Inf)` never completes; it ends only by cancellation. Use it for an arm that must not win and for a guard branch.
- A negative argument returns immediately without suspending: not a yield and not a cancellation point.
- `GetSecondsSinceEpoch()<reads>:float` (Unix time, `/Verse.org/Verse`) returns the same value throughout one transaction, so two reads in a row never differ. `GetSimulationElapsedTime()<transacts>:float` (`/Verse.org/Simulation`) is the seconds since the world began simulating. Measure durations across a suspension.

### Runtime limits

Observed on UEFN (BPVM); the values are server configuration and can change. Hitting one is an unrecoverable runtime error, not a failure: it ends the running Verse content like `Err`.

- Call depth: about 120 nested Verse calls, counting the callers suspended up the chain of the task being resumed. Log: "Infinite script recursion (120 calls) detected".
- Loop iterations: 100,000,000 within one tick. Log: "Runaway loop detected (over 100000000 iterations)".
- Wall-clock time: about 9 s in one uninterrupted run of a task. Log: "Script (…) has exceeded its maximum running time".
- Slice heavy work: suspend with `Sleep(0.0)` every N items (`SumOfSquares` above). `Sleep(-1.0)` does not suspend and resets nothing. `<suspends>` cannot combine with `<decides>`, so slice at boundaries where nothing needs to fail.

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `Tick():void = Sleep(1.0)` | 3512: `suspends` not allowed | Mark the function `<suspends>`, or start the work with `spawn{…}` |
| `if (Winner := AwaitWinner()?):` | 3512: suspends, no_rollback | `Result := AwaitWinner()`, then `if (Winner := Result?):` |
| `TryJoin()<suspends><decides>:void` | 3656 | Return `logic` or `?t` from the coroutine |
| `race{AwaitDone(), 0}` | 3538: arm is not async | `race{AwaitDone(), block{Sleep(5.0); 0}}` |
| `sync{LoadA()}` | 3539: one arm | Call `LoadA()` directly |
| `Score:int = race{GetScore(), Sleep(5.0)}` | 3509: the arms' common type is not `int` | End both arms with an `int`, or with `option{…}` and `false` |
| `for (P : Players) { branch{Follow(P)} }` | 3552 | `spawn{Follow(P)}`. A helper function holding the `branch` compiles, but the branch ends when the helper returns |
| `race(P : Players) { AwaitDown(P) }` | 3552: no iterated form | `AwaitAny`, or `../patterns.md` §9 |
| `loop{ race{ block{Done.Await(); break}, Sleep(1.0) } }` | 3581 | Yield a value from the arm; `break` after the `race` |
| `branch{Work(); return}` | 3556 (`spawn`: 3551, `defer`: 3566) | Let the body end |
| `spawn{Intro(); Outro()}` | 3508 | One `<suspends>` function that calls both; spawn that |
| `spawn{Run()}` in a `<transacts>` function, an `if` condition or `option{…}` | 3512: `no_rollback` | Spawn from unannotated code, outside the failure context |
| `Changed.Signal(V)` in a `<transacts>` function, with or without `<decides>` | 3512: `no_rollback` | Mutate in the transactional helper; signal from its unannotated caller |
| `Job.Cancel()` on a `task` | 3593 | Race the spawned work against a stop event |
| `E.Subscribe(OnHitAsync)` with a `<suspends>` callback | 3509 | A plain callback that does `spawn{OnHitAsync(V)}` |
| `E.Signal(V)` before the other task reaches `E.Await()` | No error; the awaiter waits forever | Start waiting first, or keep the last value in a `var` |
| `defer{ Sleep(1.0) }` | 3512 | `defer{ spawn{SlowCleanup()} }` |
| `defer{Cleanup()}` followed by a `race` in the same function | [BPVM] cleanup skipped when cancelled inside the `race` | Guard branch: `branch{ defer{Cleanup()}; Sleep(Inf) }` |
| A function that ends with `rush`, expecting the losers to finish | [BPVM] they are cancelled as the function returns | `spawn` them, or `branch` in the caller |
| `loop{ if (IsReady[]) {break}; Sleep(0.1) }` | Compiles, but polls: wasted work and a late reaction | `ReadyEvent.Await()` |
| A long `for` of heavy work with no suspension | Runtime error ends the Verse content | `Sleep(0.0)` every N items |

## Not available to creators

- `task.Cancel()` and the task state queries (`Active[]`, `Completed[]`, `Canceled[]`, …): 3593.
- `NextTick()`: 3506. Use `Sleep(0.0)`.
- `sticky_event(t)` and `subscribable_event(t)`: 3506. `event(t)` already has `Subscribe`; keep the last value in a `var`.
- Iterated `sync(X : Xs)`, `race(…)`, `rush(…)`: 3552.
- Live variables (`var live X:int = E`, `live`, `set live`) and the reactive constructs `await{…}`, `upon(…){…}`, `when(…){…}`, `batch:`: 3506 "Unknown identifier". The public Verse book describes them as unreleased; recognize them, do not write them.
