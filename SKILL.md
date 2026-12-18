---
name: verse
description: >-
  Verified reference for the Verse language and UEFN (Unreal Editor for
  Fortnite) 44.10: language rules, fixes for compiler errors, Scene Graph
  entities and components, creative devices, the Verse/UnrealEngine/Fortnite
  APIs, and runtime behavior measured in real sessions. Load this skill BEFORE
  answering anything that involves Verse or UEFN: writing, reviewing or
  translating code, explaining an error, or answering a factual question about
  how Verse or a UEFN island behaves. Load it even when the request looks
  simple, asks for a short or fixed-format reply (only code, one line, a letter,
  true/false), or seems answerable from memory: Verse looks imperative but is a
  functional-logic language, and answers from general knowledge are often wrong
  or outdated for 44.10. Triggers: Verse, .verse files, UEFN, Fortnite Creative
  or island scripting, Scene Graph, creative_device, fort_character, Verse
  compiler errors.
---

# Verse — Language & Scene Graph

Verse is a **functional-logic** language with OOP, used for Unreal Editor for Fortnite (UEFN). It *looks* like Python/Rust but the semantics are different, and habits from imperative languages **systematically fail to compile**. The single biggest source of mistakes is writing what "feels right" instead of following Verse's rules. Slow down; read the relevant reference before writing.

## How to use this skill

The rules in this file are enough for everyday code: functions, conditions, loops, arrays and maps, simple classes. Write that kind of code from the rules. Open a reference file when the rules stop being enough.

**Always look up:**

- **An API.** Anything from Scene Graph, Fortnite, Unreal Engine, or `/Verse.org` beyond the basic math, string and array functions. Take names and signatures from the file for that area or from the project's digests, never from memory: a wrong API name or a missing `using` is one of the two most common reasons a real build fails.
- **Run-time behavior.** A question, or a design decision, that depends on what happens in a session: rounds, replication, input, timing, cost.
- **A compiler error someone pasted.** Start at `reference/error-codes.md`.
- **An area where the rules are intricate:** generic or parametric types, saved data and persistence, concurrency beyond one `Sleep` or one `race`, modules and access specifiers, player-facing text, constructors and field defaults, effects on function types and overrides.

**Look up when unsure:** you are about to write a form this file does not show, or two rules seem to pull in different directions. One read costs less than a failed build.

**No need to look up:** a few lines of straight-line code that use only what the rules below state, such as a small pure function or a one-line answer.

**If you are a Sonnet- or Haiku-class model:** in measured runs the summary below was not enough for these models once the code went beyond the simple case. Read the matching file from the table before you write code that has a class, a `loop`, a `<decides>` function, or more than about ten lines.

The table finds the file. When no row fits, `Grep` the `reference/` folder for the construct, the specifier or the error text.

| The request involves | Read first |
|---|---|
| a condition, a `[]` call, `?`, `or`, `not`, anything that can fail, `<decides>` | `reference/language/failure.md` |
| calling a function inside a condition or from `<decides>`/`<transacts>` code; any effect specifier | `reference/language/effects.md` |
| `var`, `set`, updating an array, map or field; choosing a name for a local, field or enumerator; module-level state | `reference/language/mutability.md` |
| arrays, maps, tuples, options: building, indexing, removing, iterating | `reference/language/containers.md` |
| `class`, `interface`, `struct`, `enum`, `<override>`, `(super:)`, construction, field defaults, casts | `reference/language/classes.md` |
| numbers, int/float conversion, division, rounding, strings, interpolation, `logic` | `reference/language/primitives.md`, `reference/language/operators.md` |
| `for`, `loop`, `case`, `return`, `defer`, searching a collection | `reference/language/control-flow.md` |
| defining functions: parameters, defaults, overloads, extension methods, passing functions as values | `reference/language/functions.md` |
| generic code: `where`, parametric classes, `subtype`, type aliases | `reference/language/types.md` |
| `using`, modules, `<public>`/`<internal>`/`<private>`, `@editable`, player-facing text | `reference/language/modules-access.md` |
| `<suspends>`, `Sleep`, `spawn`, `race`, `sync`, `branch`, events, timers | `reference/language/concurrency.md` |
| saved player data, `weak_map(player, …)`, changing code after publishing | `reference/language/persistence-evolution.md` |
| code that must respond on the player's own device without a network round trip: `<predicts>`, `dictate`, client prediction | `reference/apis/client-prediction.md` |
| how something behaves at run time in a session (rounds, replication, input, timing, cost) | the API file for that area in the full index below, then `reference/uefn/debugging.md` and `reference/performance.md` |
| Scene Graph entities and components | `reference/apis/scene-graph.md` |
| Other Fortnite, Unreal Engine or editor topics | Choose the matching file in the full index below |

Before you answer with code of any size, check what breaks the most builds:

1. **Names** (rule 7). No local, parameter, field or enumerator repeats a name that is already visible: a field or method of its own class, a library function (`Min`, `Max`, `Round`, `Floor`, `Abs`, `Log`), or, inside a class, an extension method (`Last`, `Find`, `Slice`, `Length`).
2. **Effects** (rule 4). Every function called inside a condition, a `for` header, or a `<decides>` or `<transacts>` body carries a specifier that allows it. A function declared without specifiers does not.

3. **The checklist.** For anything longer than a few lines, or with a `loop`, a class, or a `set` on a container or field, read `reference/gotchas.md` once and compare: it is one page of the mistakes that break the most code, each with its fix.

## The rules that break the most code

Each rule is the short form. The linked file has the model behind it, compiled examples, edge cases and error codes: open it when the short form does not settle your case.

1. **Everything is an expression.** `if`, `for`, `case` and blocks yield values, and a function's result is its last expression; `return` only leaves early, and in a `<decides>` function it is allowed only as the last expression (3535 anywhere else). → `reference/language/syntax.md`
2. **Layout is syntax.** A block is `:` + newline + indented lines, `.` + one expression on the same line, or `{ … }`; every construct accepts all three. A binary operator ends a line, it never starts the next one: `X := A` followed by `- B` on the next line silently gives `A`. When an `if (` or `for (` head spans several lines, indent the body deeper than the last line of the head, or the body is outside the block and always runs. A line never starts with `{`: write an empty block on the line that opens it (`then {}`, `if (…) {}`). → `reference/language/syntax.md`
3. **Success or failure, not booleans.** `X > 0`, `Arr[I]`, `Map[K]`, `Opt?`, integer `A / B`, casts `t[X]` and `<decides>` calls either succeed with a value or fail. Each must sit in a failure context: an `if` condition, a `for`/`first` header, a `<decides>` body, `option{}`, `logic{}`, `not`, or the left side of `or`. Failable calls and indexing use `[]`; `()` cannot fail. A `logic` is data: write `if (Flag?)`, not `if (Flag)`. Test and bind in one step: `if (W := Loadout[Slot]):`. A context that fails undoes every write made inside it. Keep failure as failure (`<decides>` helpers) up to the place that decides what to do. → `reference/language/failure.md`
4. **Effects are declared, and the default is not "pure".** An unannotated function may read, write and allocate, but it is `no_rollback`: calling it from an `if` condition, a `for` header, or a `<decides>`, `<transacts>`, `<reads>` or `<computes>` body is 3512. So:
   - every `<decides>` function also carries `<computes>`, `<reads>` or `<transacts>`, and so does every helper called from such a function or from a condition;
   - `set` needs `<transacts>`, and a local `var` rules out `<computes>`;
   - a coroutine is `<suspends>` with no heap specifier (`<suspends><transacts>` cannot call `Sleep` or `Await`), and `<suspends>` never combines with `<decides>`;
   - Scene Graph lifecycle methods, `Signal`, `spawn`/`branch`, every `<suspends>` API and parameterized `<localizes>` functions are no_rollback, so none of them can run inside a condition. Call first, test afterwards: `Paid := Wallet.TrySpend(Cost)`, then `if (Paid?):`. A method that signals an event returns `logic`, or is split into a `<decides><transacts>` core and a signalling wrapper.

   → `reference/language/effects.md`
5. **Numbers never convert implicitly.** `int / int` is an exact `rational` and can fail on a zero divisor: write `Floor(A / B)` or `Ceil(A / B)` inside a failure context. Only `*` mixes `int` and `float`, so `1.0 * N` is the int-to-float conversion and `N + 0.5` is 3509. Float to int is `Floor[F]`, `Ceil[F]`, `Round[F]` or `Int[F]`, with brackets because they fail on `NaN` and `Inf`. `1 = 1.0` compiles and always fails. → `reference/language/operators.md`, `reference/language/primitives.md`
6. **Immutable by default; values copy, objects are shared.** `X := E` binds once. Mutation is `var X:t = E` plus `set X = …`. Arrays, maps, tuples, options and structs are values: container methods return a new container and nothing aliases. Class instances are shared references. Writing one element can fail, so it goes in a failure context, `if (set Scores[Player] = 0) {}`, and the right-hand side of a `set` may not fail: `set X = Arr[0]` is 3502, so bind first or write `Arr[0] or 0`. → `reference/language/mutability.md`, `reference/language/containers.md`
7. **No shadowing, library names included.** A definition may not reuse any visible name: a local, parameter, field, method, enumerator, module-level definition, project folder, or a library name such as `Min`, `Max`, `Log` or `Round` (3532 at the definition, 3588 at uses). Inside a class, the names of extension methods are taken as well: a local, parameter or field named `Last` or `Find`, or `Length` with SpatialMath imported, is 3588 wherever it is used. → `reference/language/mutability.md`
8. **`for` is an expression, and `break` belongs to `loop`.** `for` yields the array of its body values; header filters skip elements, a failing body does not. There is no `continue` and no `while`. Search with `first`; iterate with state using `loop`, a `var` and `break`. A failable expression cannot stand directly in a `loop` body, even in a `<decides>` function: put it in an `if` and `break` in the `else`. → `reference/language/control-flow.md`
9. **No closures and no nested functions (3502).** State a function needs lives in the fields of a class; pass named functions or bound methods (`Obj.Method`) as values. → `reference/language/functions.md`
10. **Objects are described, not constructed.** `unit{Name := "Grunt"}` lists field values, and a field without a default is required. Class specifiers go on the macro (`unit := class<final>(base):`); `<override>` goes on the name of the member. A field default cannot call your functions or read `Self`. A `class` or `struct` declared without an effect cannot be built in `<computes>` code or at module scope. Instances have no equality unless the class is `<unique>`, and the only runtime type test is the failable cast `t[Value]`. → `reference/language/classes.md`
11. **Generic types have sharp edges on 44.10.** A parametric type must be defined before its first use in a type position (3502), is never a cast target, and has several known pitfalls with workarounds. Read `reference/language/types.md` before defining one.
12. **Concurrency is structured, and time is code.** Calling a `<suspends>` function waits for it. `sync` runs all arms to completion, `race` keeps the first and cancels the rest, `branch` runs in the background until the enclosing function returns, and `spawn` detaches a task that creator code cannot cancel. A timeout is a `race` against `Sleep`. React to events with `Await` or `Subscribe`; never poll in a `Sleep` loop to notice a change. A long loop must suspend (`Sleep(0.0)`), or the runtime ends the task. → `reference/language/concurrency.md`
13. **The only global state is a `weak_map`.** Module-scope mutable state is `var Name:weak_map(session, t) = map{}` (this round) or `weak_map(player, t)` (saved per player; the value type must be persistable; at most 6 per project, at most 3 of them with non-class values), read and written one key at a time. A published save schema can only grow. → `reference/language/persistence-evolution.md`
14. **Names, access and text.** `using` is per file and never forwarded; `/Verse.org/Verse` names need none. The default access is `<internal>`: the enclosing module and everything inside it. A `<public>` definition may not expose a less accessible type (3593): make the class and the members that outside code uses `<public>` as well. Player-facing text is a `message` from a `<localizes>` definition, never a `string`. → `reference/language/modules-access.md`
15. **Do not invent errors or APIs.** An unfamiliar spelling is probably valid (rule 2). Look a pasted error code up in `reference/error-codes.md`, and take API signatures from the digests of the project (`reference/uefn/toolchain.md`), not from memory.

## Scene Graph in one screen

UEFN's modern model. Read `reference/apis/scene-graph.md` before writing components/prefabs.

**Build Scene Graph-first.** Gameplay lives in focused components on entities and prefabs that react to events and talk through scene events. Lean toward composition over one central manager; a thin coordinating component is fine when a game genuinely needs one. Epic-provided devices are today's access points to gameplay APIs Scene Graph doesn't cover yet (round/game end, spawning, late join via Team Settings & Inventory's `TeamMemberSpawnedEvent`). Reach them from components through `@editable` refs. Prefer components for new games; if the user requests or maintains a Verse `creative_device`, follow that design (`reference/apis/devices.md`).

- **`entity`** = the object in the world; hierarchical (parent/children); carries **tags**. A `class(entity)` is a **prefab**.
- **`component`** = re-usable logic/data attached to an entity. Subclass with `class<final_super>(component)`. **One component per subclass-group per entity.**
- **Lifecycle** (override these; always call `(super:)` — first in begin hooks, last in end hooks): `OnAddedToScene` → `OnBeginSimulation` → `OnSimulate()<suspends>` (the component's behavior over time) → `OnEndSimulation` → `OnRemovingFromScene`. All have default effects: they can write fields, but they're `<no_rollback>`.
- **When it runs:** creator code runs on the server (the exception: a `<predicts>` handler subscribed to an input event or a component tick also runs on clients, `reference/apis/client-prediction.md`). Placed entities already simulate in the edit session; at Start Game that same instance keeps going (no rerun); each round transition recreates level components (fields reset, tasks stop). Derive state in `OnBeginSimulation`; keep cross-round state in a player-keyed `weak_map`.
- **Be event-reactive, not tick-driven.** Express behavior as awaiting events and structured concurrency playing out over time (`Await`, `race`, `sync`, sequencing) — never poll with `loop { Check(); Sleep(0.1) }`. A `Sleep`-cadence loop is only right when the effect itself is periodic; frame-coupled work uses `tick_events`.
- **Access from a component**: `Entity` (the parent entity). `Entity.GetComponent[some_component]` (`<decides>`), `Entity.AddComponents(array{...})`, `Entity.AddEntities(array{...})`, `Entity.GetParent[]`, `Entity.RemoveFromParent()`.
- **Hierarchy queries return generators**: `FindDescendantEntities(entity_type)`, `FindDescendantComponents(component_type)`, `FindAncestorComponents(...)`, `FindDescendantEntitiesWithTag(tag_type)`, etc. Descendant queries include the starting entity (except `FindDescendantEntitiesWithTag` starting from the simulation entity, which excludes it); ancestor queries exclude the start; order is unspecified. Take one with `first{...}`.
- **Transforms**: `entity.GetGlobalTransform()` / `SetGlobalTransform()` / `GetLocalTransform()` use `/Verse.org/SpatialMath` (`vector3` with **Forward/Left/Up** axes); prefer `fort_character.GetGlobalTransform()` and `GetGlobalViewTransform()` for character/view transforms. `fort_character.GetTransform()`/`GetViewRotation()` return the **older** `/UnrealEngine.com/Temporary/SpatialMath` (`vector3` with X/Y/Z). Convert with `FromTransform`/`FromRotation`/`FromVector3`. **These are two different `vector3`/`rotation`/`transform` types — don't mix them.**
- **Events**: built-in `event(t)` (`Await`/`Signal`, and it's a `listenable(t)` too); components expose `listenable(t)` events you `.Subscribe(callback)` (returns `cancelable`) or `.Await()`.

## Reference index: every file

Three folders: `language/` (the Verse language, one file per topic, + the `/Verse.org` native API), `uefn/` (toolchain/editor/project specifics, building and shipping games), `apis/` (one file per engine/gameplay API area). `gotchas.md`, `patterns.md`, `performance.md` and `error-codes.md` are cross-cutting and stay at the root.

| File | Read when your code involves… |
|---|---|
| `reference/language/syntax.md` | block forms (`:` + newline, `.`, `{}`), indentation and line continuation, comments, reserved words, qualifiers, evaluation order |
| `reference/language/operators.md` | precedence, arithmetic and `int`/`float` mixing, comparisons, `and`/`or`/`not`, `?`, `..`, compound assignment, operator overloading |
| `reference/language/primitives.md` | `int`/`float`/`rational`/`logic`/`char`/`string`, literals, numeric conversion (`Floor`/`Ceil`/`Round`/`Int`), `NaN`/`Inf`, strings and interpolation, equality across types |
| `reference/language/containers.md` | arrays, maps, tuples, options, `weak_map`, generators: construction, failable access, methods, updates, iteration order |
| `reference/language/mutability.md` | `:=`, `var`/`set`, value vs reference semantics, nested `set`, module-scope state, the no-shadowing rule |
| `reference/language/functions.md` | parameters (named, default, tuple), overloading, extension methods, generic functions, function types and values, what replaces closures |
| `reference/language/control-flow.md` | `if`, `for`, `loop`/`break`, `case`, `first`, `block`, `defer`, `return`, `profile` |
| `reference/language/failure.md` | failable expressions, failure contexts, `[]` vs `()`, `<decides>`, `option{}`/`logic{}`/`not`/`or`, rollback, `Err`, `result` |
| `reference/language/effects.md` | any effect specifier, the default effect and the pairing rules, no_rollback contexts, effects on overrides and function types, `<predicts>` and `dictate` |
| `reference/language/classes.md` | classes, construction and `<constructor>`, class specifiers, inheritance and `<override>`, field defaults, interfaces, casting, structs, enums |
| `reference/language/types.md` | the type hierarchy (`any`, `comparable`, …), subtyping and variance, refinement types, parametric types and their known bugs, metatypes (`subtype`, `concrete_subtype`, `castable_subtype`), function types |
| `reference/language/modules-access.md` | modules and `using`, paths and qualifiers, access specifiers, `@editable` attributes, `<localizes>` messages |
| `reference/language/concurrency.md` | `<suspends>`, `sync`/`race`/`rush`/`branch`, `spawn`/`task`, cancellation, `event`/`listenable`, `Sleep`, runtime limits, concurrency patterns |
| `reference/language/persistence-evolution.md` | persistent `weak_map(player, …)` data, persistable types, limits, schema growth, what may change after publishing |
| `reference/language/verse-org.md` | the `/Verse.org` native API: `Print`/`Err`, math, strings/arrays, event & async interfaces, `result`, `agent`/`player`/`session`/`team`, tags, `@editable` family, SpatialMath, colors, assets, random |
| `reference/uefn/toolchain.md` | API digests, the build/verify loop, build/LSP staleness, project & module layout (reserved folders, asset-folder modules, `modules.verse`), publishing contract, persistence limits, the two VMs |
| `reference/uefn/building-games.md` | structuring a whole game or mode Scene Graph-first: composing components, players and late join, rounds, Epic devices as gameplay-API access points, what to deliver for a game request |
| `reference/uefn/island-and-publishing.md` | Island Settings that affect Verse games, Launch Session vs private version, limits, publishing and persistence-evolution rules |
| `reference/uefn/debugging.md` | `Print` vs `log`, where output goes, runtime errors and limits, `debug_draw`, networking expectations, Blueprint/GAS → Verse mapping |
| `reference/uefn/editor-mcp.md` | **only when the UEFN editor MCP is connected**: the 44.10 toolsets, build loop, entities/components and prefabs, sessions and reading Verse output, tool transforms, editor Python, setting properties, placing/binding Epic devices |
| `reference/uefn/widget-authoring.md` | building a HUD or menu from a widget blueprint: Verse fields and how they reflect, bindings and conversions, view conditions, clickable buttons, animations, sliced art, UI and font materials |
| `reference/uefn/asset-reflection.md` | how project assets surface in `Assets.digest.verse`: material parameters, mesh material slots, Niagara user params, WBP variables, prefabs, audio; skipped-parameter and name-collision gotchas |
| `reference/apis/scene-graph.md` | entities, components, lifecycle and runtime behavior (edit session, rounds, where code runs), hierarchy queries, scene events, `tick_events`, collision/overlap/sweep, tags, transforms, the two SpatialMath namespaces, built-in components (mesh/light/sound/particle/interactable/stackable/keyframed-movement), skeletal animation |
| `reference/apis/characters-combat.md` | `fort_character`, damage/health/shield, playspaces, teams, round manager, animation, player movement components, cosmetics/outfits, vehicles, respawn/lobby |
| `reference/apis/health.md` | the Scene Graph health pipeline: `health_component`, health pools, damage/healing adjustments, multipliers and modifiers (coexists with `fort_character` damage/health) |
| `reference/apis/ai.md` | NPCs: `npc_behavior`, `npc_actions_component` (navigation, focus, idle; the old `navigatable`/focus/leash interfaces are deprecated), guard actions/awareness/alert levels/tethering, sidekicks, spark mode, NPC spawner devices |
| `reference/apis/perception-navigation.md` | (experimental) `/Verse.org/Perception` sight/hearing/touch detectors and emitters, custom senses, and `/Verse.org/Navigation` pathfinding (`FindPath`) |
| `reference/apis/abilities.md` | the gameplay-ability system: `ability`/`ability_effect_component`, `fort_template_ability` timelines, projectiles, item-granted abilities, custom timeline logic (`fort_ability_point`/`fort_ability_span`), `/Verse.org/Timeline` |
| `reference/apis/cameras.md` | camera components (`perspective_/orthographic_/physical_`), `camera_director_component`, `camera_modifier` stacks, the stackable `/Fortnite.com/SceneGraphCameras` modifiers (boom arm, collision, offset, framing, interpolation) |
| `reference/apis/itemization.md` | inventories/items (`inventory_component`/`item_component`), Fortnite hotbars/rarities, weapons (Armory), item/weapon prefab catalogs (subclassable), loot pools (experimental) |
| `reference/apis/marketplace.md` | in-island transactions: offers/bundles, entitlements (grant/consume/changed-event), `price_vbucks`, age/region gating, `offer_interactable_component` |
| `reference/apis/devices.md` | `creative_device`/`creative_prop`, the device catalog (194 + 17 Patchwork, categorized), runtime tags (`has_tags`), CreativeAnimation, Patchwork |
| `reference/apis/ui.md` | UI widgets (canvas/stack_box/text_block/…), `player_ui`, HUD control, styled buttons, custom minimap/map layers (`/Fortnite.com/UI/Map`) |
| `reference/apis/input.md` | player input: `GetPlayerInput`, `input_action(t)`/`input_mapping` assets, `input_events` state machine, built-in mappings (weapon/traversal/UI/hotbar), `ControlInput`, input-method detection, viewport project/deproject, client-predicted `<predicts>` handlers, Scene Graph input routing and priorities (experimental) |
| `reference/apis/client-prediction.md` | running Verse on clients with `<predicts>`: the events that start predicted code (input, component ticks), what it can affect, the server-only `dictate` block, transform access on a client, limits and per-platform cost, troubleshooting |
| `reference/apis/engine.md` | `log`/`debug_draw`, curves, the older X/Y/Z SpatialMath, JSON, WebAPI, basic shapes, `SortBy` |
| `reference/apis/conversations.md` | LLM NPCs: `persona_component` (prompt/say/moderation events), `ai_session` (history, `Prompt`, `RegisterAction` tool binding), `@ai_description`, voices, `ai_error` |
| `reference/apis/progression.md` | quests: the objective lifecycle, `quest`/`basic_quest`, participants and memberships, `progress_objective`, the reward pipeline, the Fortnite quest log |
| `reference/error-codes.md` | a compiler or runtime error code/message the user pasted: code → cause → fix |
| `reference/gotchas.md` | quick lookup of the mistakes that most often break Verse code (and the right idiom) |
| `reference/performance.md` | where server time goes: copies of `var` arrays, building arrays, scene-wide queries, and what the clock cannot measure |
| `reference/patterns.md` | idiomatic plumbing patterns (event-reactive component skeleton, cancelable subscriptions, manager lookup, per-player data association incl. the state-entity proxy workaround, typed results, declarative UI, input, recursive sync/race, utils helpers) |

## Naming conventions

Types `snake_case` (`player_manager`, `door_component`). Functions, variables, parameters and fields `PascalCase` (`GetCurrent`, `TargetEntity`). Every name must be unique among everything visible where it is defined (rule 7), which includes `using`-imported names and Content Browser asset folders, since folders are modules. Pick distinct names first; qualify (`(my_component:)Towers`, at the definition and at every use) only when a colliding name is forced. Details: `reference/language/mutability.md`.

## House style

- **Comments:** 1-2 lines, only the non-obvious why — never narrate what the code already says. Section separators plain: `# --- Queries ---`.
- **Localized messages:** every static player-facing string is a dedicated module-level `Msg*<localizes>:message` field; templates are parameterized `<localizes>` functions; widget-facing APIs pass `message`, not `string`. Never `S2M("literal")`. A parameterized `<localizes>` function always has default effects (any specifier you write on it is ignored), so call it outside failure contexts from unannotated code; interpolants must be parameters or literals (3652). Details: `reference/language/modules-access.md` → Localization.
- **Gameplay beats perf-ideal:** when feel and runtime cost conflict, ship the gameplay-correct design and expose a cost knob (interval/radius/lookahead) rather than defaulting to the cheap option. Never-poll remains the rule for pure plumbing.
- **Use the API before hand-rolling:** grep the project digests for an existing function (e.g. `SortBy` in `/UnrealEngine.com/Temporary`) before writing algorithm helpers.

## Flavor tags

**Creator code runs on the Blueprint VM (BPVM) and compiles as Verse language version 1.** `[BPVM]` marks behavior specific to that runtime (for example, integer overflow is a runtime error). `[VVM]` marks VerseVM behavior, which creators do not get; features that exist only there (nested functions and closures, live variables, `union`) are listed under "Not available to creators" in each language file. When the two differ, write the form that is safe on both.

Written for UEFN 44.10 (API files checked against the digests of the public 44.10 build, `++Fortnite+Release-44.10-CL-61568780`); APIs and rules are described as they are on that build. "Measured on a 44.10 Launch Session" marks runtime behavior observed in a session on a 44.10 build shortly before the public one; "measured on a 42.30 Launch Session" / `[42.30]` marks behavior observed on 42.30 and not yet re-checked. "Seen in the 44.10 editor" marks what the editor, its tools or a 44.10 build showed and no session confirmed. "(Epic docs)" marks a statement taken from Epic's 44.10 documentation and not re-measured here. Check the user's project digest for their build.

## External resources

- **The Verse book** — <https://verselang.github.io/book/> — the most complete public language reference (chapters: expressions, primitives, containers, operators, mutability, functions, control, failure, structs/enums, classes/interfaces, types, access, effects, concurrency, live variables, modules, persistable, evolution). Authoritative for language semantics. **Caveat:** it marks `first`, nested functions, and live variables as "unreleased" (some, like `first`, do work on current builds), and states the default effect is `<transacts>` (the actual default adds `no_rollback`; see `reference/language/effects.md`). Where the book and the 44.10 compiler disagree, the reference files follow the compiler.
- **Project API digests** — the generated `*.digest.verse` files for your build are the source of truth for exact API signatures; `grep` them. Regenerate when a symbol seems missing. Details: `reference/uefn/toolchain.md`.
