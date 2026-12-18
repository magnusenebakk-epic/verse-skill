# Verse

An agent skill (built for [Claude Code](https://code.claude.com/docs/en/skills) and usable with any coding agent that supports `SKILL.md`) for the Verse programming language and the UEFN Scene Graph, including the Verse/UnrealEngine/Fortnite APIs.

Your agent loads `SKILL.md` on its own when a task touches Verse or UEFN, and reads the deeper reference files as needed. They are organized into three folders — `language/` (the Verse language itself, one file per topic, plus the `/Verse.org` native API), `uefn/` (toolchain, project specifics, building and shipping games), and `apis/` (one file per engine/gameplay API area) — with four cross-cutting files at the root:

- `reference/language/syntax.md`: block forms, indentation and line continuation, comments, reserved words
- `reference/language/operators.md`: precedence, arithmetic and numeric mixing, comparisons, logic operators, operator overloading
- `reference/language/primitives.md`: numbers, logic, chars, strings, literals, numeric conversion
- `reference/language/containers.md`: arrays, maps, tuples, options, weak_map, generators
- `reference/language/mutability.md`: var/set, value and reference semantics, the no-shadowing rule
- `reference/language/functions.md`: parameters, overloading, extension methods, function values, replacing closures
- `reference/language/control-flow.md`: if, for, loop, case, first, defer, return
- `reference/language/failure.md`: failure as control flow, failure contexts, [] vs (), rollback, Err, result
- `reference/language/effects.md`: effect specifiers, the default effect and pairing rules, no_rollback contexts, predicts
- `reference/language/classes.md`: classes, construction, inheritance, interfaces, casting, structs, enums
- `reference/language/types.md`: type hierarchy, variance, refinement and parametric types, metatypes
- `reference/language/modules-access.md`: modules, using, qualifiers, access specifiers, attributes, localization
- `reference/language/concurrency.md`: structured concurrency, spawn and tasks, events, Sleep, runtime limits
- `reference/language/persistence-evolution.md`: persistent player data, persistable types, limits, schema and API evolution
- `reference/language/verse-org.md`: the `/Verse.org` native API — core functions, math, events, simulation, SpatialMath, input
- `reference/uefn/toolchain.md`: API digests, the build/verify loop, project and module layout, publishing, the two VMs
- `reference/uefn/building-games.md`: structuring whole games Scene Graph-first — components, players, rounds, Epic devices as API access points
- `reference/uefn/island-and-publishing.md`: Island Settings, Launch Sessions, limits, publishing rules
- `reference/uefn/debugging.md`: Print/log, runtime errors and limits, debug_draw, networking, Blueprint/GAS → Verse
- `reference/uefn/editor-mcp.md`: driving the UEFN editor through its MCP server (optional)
- `reference/uefn/widget-authoring.md`: widget blueprints with Verse fields — bindings, view conditions, buttons, animations, UI materials
- `reference/uefn/asset-reflection.md`: how project assets reflect into Verse — material params, WBP variables, Niagara user params
- `reference/apis/scene-graph.md`: entities, components, lifecycle, queries, scene events, transforms
- `reference/apis/characters-combat.md`: fort_character, damage/health, playspaces, teams, animation, movement, cosmetics, vehicles
- `reference/apis/health.md`: the Scene Graph health pipeline — health components, pools, damage/healing adjustments
- `reference/apis/ai.md`: NPCs — behaviors, npc_actions_component, guard actions/awareness, sidekicks, spawner devices
- `reference/apis/perception-navigation.md`: sight/hearing/touch perception and pathfinding (experimental)
- `reference/apis/abilities.md`: the gameplay-ability system (fort_template_ability, timelines, projectiles)
- `reference/apis/cameras.md`: camera components, camera director, camera modifier stacks and the stackable Fortnite modifiers
- `reference/apis/itemization.md`: inventories and items, weapons (Armory), item catalogs, loot pools
- `reference/apis/marketplace.md`: in-island transactions — offers, entitlements, V-Bucks pricing, purchase gating
- `reference/apis/devices.md`: creative_device, creative_prop, the categorized device catalog (194 + 17 Patchwork)
- `reference/apis/ui.md`: UI widgets, player_ui, HUD control, custom map layers
- `reference/apis/input.md`: player input — actions/mappings, input events, built-in mappings, input-method detection, client-predicted handlers
- `reference/apis/client-prediction.md`: running Verse on clients with predicts — supported events, the dictate block, transform rules, limits
- `reference/apis/engine.md`: diagnostics/debug_draw, JSON, WebAPI, curves, SortBy
- `reference/apis/conversations.md`: LLM NPCs — persona_component, ai_session, tool binding, voices
- `reference/apis/progression.md`: quests — objectives, rewards, participants, quest log
- `reference/error-codes.md`: compiler and runtime error codes → cause → fix (cross-cutting)
- `reference/gotchas.md`: common mistakes and the right idiom (cross-cutting)
- `reference/performance.md`: where server time goes and how to avoid it (cross-cutting)
- `reference/patterns.md`: component and system patterns (cross-cutting)

## Install

For all your projects:

```bash
git clone https://github.com/magnusenebakk-epic/verse-skill.git ~/.claude/skills/verse
```

For a single project, so everyone who clones it gets the skill:

```bash
git clone https://github.com/magnusenebakk-epic/verse-skill.git <project>/.claude/skills/verse
```

The skill triggers on its own when you work on Verse code. Invoke it explicitly with `/verse`. Update with `git pull`.

## Notes

- Written for UEFN 44.10 (the public build, `++Fortnite+Release-44.10-CL-61568780`): API files were checked symbol by symbol against that build's digests, and the language files against the compiler. Runtime behavior marked "measured on a 42.30 Launch Session" hasn't been re-checked yet; "measured on a 44.10 Launch Session" was measured on a 44.10 build shortly before the public one. "(Epic docs)" marks statements taken from Epic's 44.10 documentation. APIs still `@experimental` (which blocks publishing) are marked as such. Functions default to `<transacts><no_rollback>` (heap access, no rollback), so every `<decides>` function needs an explicit `<computes>`, `<reads>` or `<transacts>`.
- Some helpers in `patterns.md` (`RecursiveSync`, `GetFirstDescendantComponent`, ...) are utils-file extension methods, not engine APIs. Their definitions are included so any project can adopt them.
- The generated `*.digest.verse` files for your build are the source of truth for exact API signatures.
- Updating for a new UEFN build: `python tools/digest-diff.py diff <old Digests/BuiltIn> <new Digests/BuiltIn> --out <dir>` writes a per-module symbol diff; `python tools/digest-diff.py refs <old> <new>` lists API names in these docs that the new build removed.
