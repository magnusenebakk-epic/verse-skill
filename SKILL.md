---
name: verse
description: >-
  Expert knowledge of the Verse programming language and the UEFN Scene Graph
  (entity/component) system, plus the Verse/UnrealEngine/Fortnite APIs. Use this
  whenever reading or writing Verse (.verse) code, designing Scene Graph entities
  and components, debugging Verse compile errors or effect-specifier problems, or
  working with UEFN/Fortnite gameplay APIs (fort_character, damage/health,
  inventories, devices, UI widgets). Verse looks imperative but is a
  functional-logic language — habits from C/Python/Rust/JS systematically fail.
---

# Verse — Language & Scene Graph

Verse is a **functional-logic** language with OOP, used for Unreal Editor for Fortnite (UEFN). It *looks* like Python/Rust but the semantics are different, and habits from imperative languages **systematically fail to compile**. The single biggest source of mistakes is writing what "feels right" instead of following Verse's rules. Slow down; read the relevant reference before writing.

> **Primary reader is an LLM.** This skill is written densely for that. When a task touches a topic, read the matching `reference/*.md` file end-to-end before writing code — the cost of reading is small; the cost of a wrong assumption is a compile error or wrong behavior.

## The mental-model shifts that matter most

| You expect (imperative) | Verse reality |
|---|---|
| Statements; functions "return" via `return` | **Everything is an expression.** The last expression is the value. `return` is tail-only inside `<decides>`/failure contexts. |
| `if`/comparisons produce booleans | **No booleans as control.** Expressions **succeed (produce a value) or fail**. `x > 0` returns `x` on success or *fails*. `(1 < 2) = 1`. |
| Exceptions / `Result<T,E>` for errors | **Failure is control flow.** `<decides>` functions succeed-or-fail; mutations roll back on failure (STM). |
| `int / int → int` | **`int / int → rational`** (and `/` is `<decides>`). Get back to `int` with `Floor(R)` — **parens**, because `Floor` is total on `rational`. |
| `x / 2.0`, `n + 0.5` mix freely | **No implicit promotion.** `*` is the only operator that mixes `int` and `float` (result `float`); `+ - /` and `< <= > >=` are same-type-only — `Count / 10.0` is 3509. Promote with `*`: `(1.0 * Count) / 10.0`. `1 = 1.0` compiles but always fails. |
| `arr[i]` just indexes | `Arr[I]` is **failable** (`<decides>`); needs a failure context. Tuples use `T(0)` (parens, never fails). |
| `f(x)` always | `()` = compiler must *prove* arg in domain (total); `[]` = domain test is *decidable* (failable). **Call `<decides>` functions with `[]`.** |
| Mutable by default | Immutable by default. `var` to declare mutable, `set` to mutate. Reading a `var` returns an immutable snapshot. |
| `for`/`while` with `break`/`continue`/`return` | `for` is an **expression returning an array**. `break` exits only a `loop`, never a `for`; there is no `continue`; `return` works in a `for` body but not in its header/filters or any failure context (3535). Prefer filter clauses or `first`; use `loop`+`break` for early exit. |

## Effects — the current reality (READ THIS)

Every function signature has an **effect set** written as `<specifier>` after the parameter list and before `:returntype`:
`F(X:int)<decides><transacts>:int = ...`

**An unannotated function is `<transacts><no_rollback>`:** it may read, write and allocate, but it can't roll back — so it can't be called from any rollback context. Opt in explicitly:
- `<computes>` — pure: no heap reads/writes/allocations, cannot fail. (Most restrictive.)
- `<transacts>` — may read **and** write **and** allocate the heap, **and supports rollback**.
- `<reads>` — read-only heap access (a sub-effect of `<transacts>`).
- `<decides>` — **failable** (the cardinality "0 or 1 values"). Call sites use `[]`.
- `<suspends>` — async (can yield). Call sites need an async context; **cannot combine with `<decides>`**.

**Mandatory pairing rule (current build):** a function is `<no_rollback>` by default, and `<no_rollback>` code **cannot be called from a rollback context**. Therefore:

- **Every `<decides>` function must ALSO carry `<computes>`, `<reads>` or `<transacts>` explicitly.** A bare `<decides>` is uncallable from `if`/`for`-filters/rollback-capable `<decides>` bodies.
- **Every helper called from a `<decides>`/`<transacts>` body must also be `<computes>` or `<transacts>`** — even if the helper never fails. A plain `Helper():void = ...` carries `<no_rollback>` and breaks its caller.

```verse
GetFirst(Arr:[]int)<decides><computes>:int = Arr[0]   # decides + heap effect: OK
IsPositive(X:int)<decides><computes>:void = X > 0      # predicate: decides + computes
Spend(Amt:int)<decides><transacts>:void = set Gold -= Amt; Gold >= 0  # mutates → transacts
```

Specifier order is irrelevant; a duplicate or conflicting specifier (`<transacts><transacts>`, `<computes><transacts>`) is an error (3565). *(Default unchanged through 44.00.)*

### `<no_rollback>` contexts you cannot rely on rollback inside

These run as `<no_rollback>`, so **failure does not roll back** and you generally **cannot place `<decides>` work that needs rollback** there:

- **Scene Graph lifecycle methods**: `OnAddedToScene`, `OnBeginSimulation`, `OnSimulate` (`<suspends>`), `OnEndSimulation`, `OnRemovingFromScene`, `OnReceive`.
- **Event signalling**: `Event.Signal(...)` (and any wrapper whose `Signal` calls it).
- **`spawn{...}` and `branch{...}` bodies.**

Practical consequence (seen in real code): a method that signals an event **cannot be `<decides>`** — return a `logic` instead. Example: `TrySpend(Amount:float):logic` (not `<decides>`) because it calls `Recompute()` which fires a change event.

**Mirror rule:** `if` conditions and `for` domains are rollback contexts, so a no_rollback function **cannot even be called there** — `if (Wallet.Add(N)?)` is error 3512; hoist (`Added := Wallet.Add(N)` … `if (not Added?)`). Any helper a `for` iterates (`for (X : Helper())`) needs `<transacts>`/`<reads>`.

## Failure & the `[]` vs `()` rule (quick)

Failable expressions (need a failure context: `if(...)`, `for(...; filter)`, `<decides>` body, `option{}`, `logic{}`, `not`, `or`):
`Arr[I]`, `Map[K]`, `A / B`, `Type[Value]` (downcast), comparisons (`<`, `=`, …), `Opt?`, `<decides>` calls.

```verse
if (P := Players[Name]):   # test + bind in one step; P valid in the then-branch
    Use(P)
```

**Propagate failure as far as possible — don't launder it.** Keep helpers `<decides>` so failure composes up the chain, and consume it with `if` at the *actual* decision point. Converting early (`option{...}`, `logic{...}`, `X[] or Default`) forces every caller to re-test and severs the rollback link. Convert only at a boundary that forces a value: a stored field / `@editable`, before `<suspends>`, or the `<no_rollback>` frontier (e.g. a signalling method returning `logic`).

## Concurrency (quick)

- `sync{A; B}` (all, returns tuple), `race{A; B}` (first wins, cancels losers), `rush{A; B}` (first wins, losers keep running — but only in-scope, see below), `branch{...}` (fire-and-forget child, dies with its scope), `spawn{ F() }` (returns a holdable **`task(t)`** you can `Await()` later; unstructured — OUTLIVES its scope, *not* cancelled with the spawner; `F` must be `<suspends>`).
- **Structured-concurrency guarantee:** `sync`/`race`/`rush`/`branch` tasks are bounded by the scope that *contains* the expression — leave that scope (return, fail, or cancel) and every task it manages is cancelled and cleaned up. A `rush` "loser" therefore survives only while the enclosing scope keeps running *after* the `rush`; if the `rush` is a function's tail, losers die immediately (so `rush` is rarely worth it — prefer a `race` loser one scope up, or `branch`).
- **There is NO iterative form** of `sync`/`race`/`rush`. You cannot write `race(E : Gen){ E.Task() }`. Spawn per-item tasks into a `race` arms list manually, or restructure.
- **`rush`/`branch` can't appear lexically inside a `loop`/`for`/`first` body** (3552), even nested in a `race`; `race`/`sync`/`spawn` can. Every top-level `race` arm must contain a `<suspends>` call (3538).
- `sync`/`race`/`rush`/`<suspends>` **conflict with `<decides>`** (no rollback after yielding).
- Timing: `Sleep(Seconds)<suspends>` — `0.0` = yield until next tick; `Inf` = wait forever (only resumes on cancel); `< 0.0` = complete immediately without yielding.

## `first` — pull one value (great with generators)

`first` is like `for` but evaluates to the **first** value reaching its body, and **fails (`<decides>`) if none**:

```verse
first (E : MyGen, SomeFilter[E]) { E }   # first matching element
Item := first{ E : MyGen }               # shorthand: first element of a generator, no array conversion
Idx  := first (I -> V : Arr; V = Target) { I }  # first index whose value matches
```

This matters because Scene Graph `Find*` queries return **`generator(t)`**, not arrays — `first{...}` is the idiomatic "take one".

## Scene Graph in one screen

UEFN's modern model. Read `reference/apis/scene-graph.md` before writing components/prefabs.

**Build Scene Graph-first.** Gameplay lives in focused components on entities and prefabs that react to events and talk through scene events. Lean toward composition over one central manager; a thin coordinating component is fine when a game genuinely needs one. Epic-provided devices are today's access points to gameplay APIs Scene Graph doesn't cover yet (round/game end, spawning, late join via Team Settings & Inventory's `TeamMemberSpawnedEvent`). Reach them from components through `@editable` refs, and don't write gameplay as Verse `creative_device` classes.

- **`entity`** = the object in the world; hierarchical (parent/children); carries **tags**. A `class(entity)` is a **prefab**.
- **`component`** = re-usable logic/data attached to an entity. Subclass with `class<final_super>(component)`. **One component per subclass-group per entity.**
- **Lifecycle** (override these; always call `(super:)` — first in begin hooks, last in end hooks): `OnAddedToScene` → `OnBeginSimulation` → `OnSimulate()<suspends>` (the component's behavior over time) → `OnEndSimulation` → `OnRemovingFromScene`. All have default effects: they can write fields, but they're `<no_rollback>`.
- **When it runs:** creator code runs on the server only. Placed entities already simulate in the edit session; at Start Game that same instance keeps going (no rerun); each round transition recreates level components (fields reset, tasks stop). Derive state in `OnBeginSimulation`; keep cross-round state in a player-keyed `weak_map`.
- **Be event-reactive, not tick-driven.** Express behavior as awaiting events and structured concurrency playing out over time (`Await`, `race`, `sync`, sequencing) — never poll with `loop { Check(); Sleep(0.1) }`. A `Sleep`-cadence loop is only right when the effect itself is periodic; frame-coupled work uses `tick_events`.
- **Access from a component**: `Entity` (the parent entity). `Entity.GetComponent[some_component]` (`<decides>`), `Entity.AddComponents(array{...})`, `Entity.AddEntities(array{...})`, `Entity.GetParent[]`, `Entity.RemoveFromParent()`.
- **Hierarchy queries return generators**: `FindDescendantEntities(entity_type)`, `FindDescendantComponents(component_type)`, `FindAncestorComponents(...)`, `FindDescendantEntitiesWithTag(tag_type)`, etc. Descendant queries include the starting entity, ancestor queries don't; order is unspecified. Take one with `first{...}`.
- **Transforms**: `entity.GetGlobalTransform()` / `SetGlobalTransform()` / `GetLocalTransform()` use `/Verse.org/SpatialMath` (`vector3` with **Forward/Left/Up** axes). But `fort_character.GetTransform()`/`GetViewRotation()` return the **deprecated** `/UnrealEngine.com/Temporary/SpatialMath` (`vector3` with X/Y/Z). Convert with `FromTransform`/`FromRotation`/`FromVector3`. **These are two different `vector3`/`rotation`/`transform` types — don't mix them.**
- **Events**: built-in `event(t)` (`Await`/`Signal`; `[4300+]` also `listenable`); components expose `listenable(t)` events you `.Subscribe(callback)` (returns `cancelable`) or `.Await()`.

## Reference index — read the one(s) your code touches

Three folders: `language/` (the Verse language + `/Verse.org` native API), `uefn/` (toolchain/editor/project specifics, building and shipping games), `apis/` (one file per engine/gameplay API area). `gotchas.md`, `patterns.md` and `error-codes.md` are cross-cutting and stay at the root.

| File | Read when your code involves… |
|---|---|
| `reference/language/language.md` | types, literals, `var`/`set`/`ref`, operators, functions/generics/extension methods, classes/interfaces/structs/enums, modules/`using`/paths, refinement/parametric types, attributes (`@editable`, …) |
| `reference/language/effects-failure-concurrency.md` | any effect specifier, `<decides>`/failure, STM rollback, `sync`/`race`/`rush`/`spawn`/`branch`, `event`/`listenable`, `first`, live variables/`when`/`upon`/`await` |
| `reference/language/verse-org.md` | the `/Verse.org` native API: `Print`/`Err`, math, strings/arrays, event & async interfaces, `result`, `agent`/`player`/`session`/`team`, tags, `@editable` family, SpatialMath, colors, assets, random |
| `reference/uefn/toolchain.md` | API digests, the build/verify loop, build/LSP staleness, project & module layout (reserved folders, asset-folder modules, `modules.verse`), publishing contract, persistence limits, the two VMs |
| `reference/uefn/building-games.md` | structuring a whole game or mode Scene Graph-first: composing components, players and late join, rounds, Epic devices as gameplay-API access points, what to deliver for a game request |
| `reference/uefn/island-and-publishing.md` | Island Settings that affect Verse games, Launch Session vs private version, limits, publishing and persistence-evolution rules |
| `reference/uefn/debugging.md` | `Print` vs `log`, where output goes, runtime errors and limits, `debug_draw`, networking expectations, Blueprint/GAS → Verse mapping |
| `reference/uefn/editor-mcp.md` | **only when the UEFN editor MCP is connected**: build loop, entities/components, sessions, reading `LogVerse`, widget Verse fields, placing/binding Epic devices |
| `reference/uefn/asset-reflection.md` | how project assets surface in `Assets.digest.verse`: material parameters, mesh material slots, Niagara user params, WBP variables, prefabs, audio; skipped-parameter and name-collision gotchas |
| `reference/apis/scene-graph.md` | entities, components, lifecycle and runtime behavior (edit session, rounds, server-only), hierarchy queries, scene events, `tick_events`, collision/overlap/sweep, tags, transforms, the two SpatialMath namespaces, built-in components (mesh/light/sound/particle/interactable/stackable/keyframed-movement), skeletal animation |
| `reference/apis/characters-combat.md` | `fort_character`, damage/health/shield, playspaces, teams, round manager, animation, vehicles, respawn/lobby |
| `reference/apis/ai.md` | NPCs: `npc_behavior`, navigation (`navigatable` vs `npc_actions_component`), guard actions/awareness/alert levels, focus/leash, sidekicks, spark mode, NPC spawner devices |
| `reference/apis/abilities.md` | the gameplay-ability system: `ability`/`ability_effect_component`, `fort_template_ability` timelines, projectiles, item-granted abilities, `/Verse.org/Timeline` (all `@experimental`) |
| `reference/apis/cameras.md` | camera components (`perspective_/orthographic_/physical_`), `camera_director_component`, `camera_modifier` stacks, Fortnite follow/orbit modifiers (all `@experimental`) |
| `reference/apis/itemization.md` | inventories/items (`inventory_component`/`item_component`), Fortnite hotbars/rarities, weapons (Armory), item/weapon prefab catalogs |
| `reference/apis/marketplace.md` | in-island transactions: offers/bundles, entitlements (grant/consume/changed-event), `price_vbucks`, age/region gating, `offer_interactable_component` |
| `reference/apis/devices.md` | `creative_device`/`creative_prop`, the 193-device catalog (categorized), CreativeAnimation, Patchwork |
| `reference/apis/ui.md` | UI widgets (canvas/stack_box/text_block/…), `player_ui`, HUD control, styled buttons |
| `reference/apis/input.md` | player input: `GetPlayerInput`, `input_action(t)`/`input_mapping` assets, `input_events` state machine, built-in mappings (weapon/traversal/UI/hotbar), `ControlInput`, input-method detection, viewport project/deproject |
| `reference/apis/engine.md` | `log`/`debug_draw`, curves, deprecated SpatialMath, JSON, WebAPI, basic shapes, `SortBy` |
| `reference/apis/conversations.md` | LLM NPCs: `persona_component` (prompt/say/moderation events), `ai_session` (history, `Prompt`, `RegisterAction` tool binding), `@ai_description`, voices, `ai_error` |
| `reference/apis/progression.md` | quests: the three-layer split (participation / authorable `basic_quest` / Fortnite quest log), objectives, rewards, participants, persistence caveats |
| `reference/error-codes.md` | a compiler or runtime error code/message the user pasted: code → cause → fix |
| `reference/gotchas.md` | quick lookup of the mistakes that most often break Verse code (and the right idiom) |
| `reference/patterns.md` | idiomatic plumbing patterns (event-reactive component skeleton, cancelable subscriptions, manager lookup, per-player data association incl. the state-entity proxy workaround, typed results, declarative UI, input, recursive sync/race, utils helpers) |

## Naming conventions

Types `snake_case` (`player_manager`, `door_component`). Functions/vars/params/fields `PascalCase` (`GetCurrent`, `TargetEntity`). **Verse permits no shadowing** — a new binding that collides with *any* in-scope identifier (built-ins like `Max`/`Floor`/`Round`/`NaN`, the enclosing class's methods and fields, outer locals and parameters, `using`-imported module names *and their submodules*, ancestor-module members, even Content Browser asset-folder names — folders are modules) is 3532 at the definition ("ambiguous identifier" 3588 at uses). Only sibling scopes and overloads with distinct parameter types are exempt. Pick distinct names first; qualify (`var (my_component:)Towers<public>:[]t` — at every use, not just the declaration) only when the colliding name is forced. Details in `reference/gotchas.md`.

## House style

- **Comments:** 1-2 lines, only the non-obvious why — never narrate what the code already says. Section separators plain: `# --- Queries ---`.
- **Localized messages:** every static player-facing string is a dedicated module-level `Msg*<localizes>:message` field; templates are parameterized `<localizes>` functions; widget-facing APIs pass `message`, not `string`. Never `S2M("literal")`. A parameterized `<localizes>` function always has default effects (any specifier you write on it is ignored), so call it outside failure contexts from unannotated code; interpolants must be parameters or literals (3652).
- **Gameplay beats perf-ideal:** when feel and runtime cost conflict, ship the gameplay-correct design and expose a cost knob (interval/radius/lookahead) rather than defaulting to the cheap option. Never-poll remains the rule for pure plumbing.
- **Use the API before hand-rolling:** grep the project digests for an existing function (e.g. `SortBy` in `/UnrealEngine.com/Temporary`) before writing algorithm helpers.

## Flavor tags

**Creator code runs on the BPVM** (through 44.00). `[BetaVerse]` = shippable, what you write. `[VVM]` = VerseVM-only — nested functions/closures, live variables (`await`/`upon`/`when`) and `union` are rejected for creators. `[BPVM]` = BPVM-specific behavior (e.g. integer overflow is a runtime error). `[MaxVerse]` = theoretical, not shippable. When the VMs differ, prefer the cross-VM-safe form.

Version tags: `[NNNN+]` = from that Fortnite version on (`[4240+]` = 42.40, `[4310+]` = 43.10); `[42.30]` = behavior specific to that build. Check the user's project digest for their build.

## External resources

- **The Verse book** — <https://verselang.github.io/book/> — the most complete public language reference (chapters: expressions, primitives, containers, operators, mutability, functions, control, failure, structs/enums, classes/interfaces, types, access, effects, concurrency, live variables, modules, persistable, evolution). Authoritative for language semantics. **Caveat:** it marks `first`, nested functions, and live variables as "unreleased" (some, like `first`, do work on current builds), and states the default effect is `<transacts>` (the actual default is `<transacts><no_rollback>` — heap access but no rollback; see `reference/language/effects-failure-concurrency.md`).
- **Project API digests** — the generated `*.digest.verse` files for your build are the source of truth for exact API signatures; `grep` them. Regenerate when a symbol seems missing. Details: `reference/uefn/toolchain.md`.
