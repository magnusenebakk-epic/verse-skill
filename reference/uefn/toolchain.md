# UEFN Toolchain & Project Reference

Verse-in-UEFN specifics: the build/verify loop, API digests, project/module layout, editor integration, and toolchain-version caveats. Language semantics live in `../language/`; API surfaces in `../apis/`.

## The three API layers

- `/Verse.org/*` — core language libs (native to Verse; documented in `../language/verse-org.md`, plus `/Verse.org/SceneGraph` in `../apis/scene-graph.md`).
- `/UnrealEngine.com/*` — engine: UI, itemization, diagnostics (`../apis/ui.md`, `../apis/itemization.md`, `../apis/engine.md`).
- `/Fortnite.com/*` — gameplay: characters, damage, devices, weapons (`../apis/characters-combat.md`, `../apis/devices.md`, `../apis/itemization.md`).

## Digest = source of truth, and it's versioned

The authoritative signatures live in the generated `*.digest.verse` files for your project's build (`Verse.digest.verse`, `UnrealEngine.digest.verse`, `Fortnite.digest.verse`, plus your project's `Assets.digest.verse`). UEFN writes them per project to `%LOCALAPPDATA%\UnrealEditorFortnite\Saved\VerseProject\<Project>\Digests\` (`BuiltIn\{Verse,UnrealEngine,Fortnite}\` + `<Project>-Assets\` — the asset folder may be named after a GUID instead); each file's header names its build (`Generated from build: ...`). This skill was verified against the public 44.10 build, `++Fortnite+Release-44.10-CL-61568780`. **If a symbol/overload isn't in your digest, regenerate the digests from the current build** before assuming it's missing — the engine adds APIs frequently, and many carry `@available{MinUploadedAtFNVersion := N}` gates and `@experimental` (experimental APIs can't ship in a published island; absence of `@experimental` alone does not establish publishing eligibility for a project). To find a symbol fast, `grep` the digest rather than reading it whole (44.10: Fortnite ~14k lines, Verse ~4.6k, UnrealEngine ~2.6k). Bundled digests often lag the build a project targets. Updating this skill for a new build: `tools/digest-diff.py` (repo root) diffs two digest sets symbol by symbol and flags API names in these docs that no longer exist. How project assets (materials, meshes, Niagara, WBPs, prefabs, …) reflect into `Assets.digest.verse` as Verse classes/constants: `asset-reflection.md` (same folder).

## Build & verify loop

Never report Verse as compiling without building it. With the UEFN editor's MCP server connected (`editor-mcp.md`): `SolarisEditor.VerseSourceEditorSubsystem.BuildAll` → fix `Error` diagnostics → repeat. Without the MCP, say the code is unverified.

**Runtime truth:** `Print` output from a UEFN Launch Session is read with `SessionToolset.GetVerseOutput`, or in the **editor** Output Log under category `LogVerseFramework`. A running session keeps the old code until changes are pushed (`SessionToolset.PushChanges`). (Measured on a 44.10 Launch Session; details: `editor-mcp.md` → Sessions, Reading output.)

**Build/LSP state goes stale in BOTH directions** — the LSP misses errors the in-editor build catches, and the build can re-report errors whose fix is already on disk (byte-identical error text to a previous wave is the tell). Before debugging a "surviving" error, rebuild fresh; if it persists, restart the editor. Only then treat it as real. (Parametric-type code can even hide errors and crash the preview session on start — see `../gotchas.md`.)

## Toolchain effect default (current build)

Unannotated functions default to `transacts|no_rollback` — they may read, write and allocate, but can't be called from `<transacts>`/`<computes>` code or any failure context. So every `<decides>` function needs an explicit `<transacts>`, `<computes>` or `<reads>`, and so does every helper called from a rollback context. This is the single most build-breaking toolchain fact; the full rules are in `../language/effects.md`. Unchanged through 44.10.

## Project & module layout

- **A folder is a module**; declare the nested tree in a `modules.verse` (`Gameplay := module: Stats := module: ...`). Full module semantics: `../language/modules-access.md`.
- **`Content/Collections` is not usable as a Verse module folder** — it's UE's reserved asset-collections directory. Same caution for other editor-reserved roots (`Developers/`, `__ExternalActors__/`, ...).
- **UEFN Content Browser asset folders are modules too** (package `<Project>/Assets`) — an asset folder named `UI` or `Towers` collides with any code identifier of the same name (3532/3588). See `../gotchas.md` → Mutability & bindings.
- Declare every folder module whose types appear in public APIs as `<public>` in `modules.verse`, or you'll hit 3593 (see `../gotchas.md` → Modules & evolution).
- Packages publish under `/yourname@fortnite.com/ProjectName/...` — cross-package imports use that full path.
- **A project's Verse path is not its file path.** With no Verse domain assigned, the Verse path is `/InvalidDomain/<Project>` (the `# Verse path:` line of `Assets.digest.verse` prints it), and absolute `using` paths to the project's modules start there: `using { /InvalidDomain/<Project>/Towers/Traps }`. The editor's file tools address the same project as `/<project-guid>/…` (`editor-mcp.md` → Paths).

## Editor integration

- **`@editable`** fields surface in the UEFN details panel; the attribute family lives in `/Verse.org/Simulation` (`../language/verse-org.md`). Required editable references on components stay uninitialized; `<concrete>` inline-instantiated classes need defaults on every field (`../gotchas.md`).
- `session.Environment()` distinguishes `Edit`/`Private`/`Live`.
- **Before renaming or deleting a Verse class, search the levels as well as the prefabs.** A component added to a placed prefab instance is stored only in that level, not in the prefab. Assets hold the class path as plain text, `<Module>-<SubModule>-<class>` (`Towers-Traps-my_trap_component`), so a `grep -rl` over the `.umap` and `.uasset` files under `Content/` lists every user.

## Publishing & persistence constraints

- **Saved data is a permanent contract.** Once an island version is public, its persistable schema can only grow (new class fields with defaults, new values in `<open>` enums, new types and maps), and the build is checked against the published version. On 44.10 that check covers saved data only; the wider rules for how a published public definition may change are in `../language/persistence-evolution.md` → Published public definitions.
- **Persistent `weak_map` limit: 6 player-keyed** (4 before 43.00), counted per project; session-keyed `weak_map`s don't count. At most 3 may have non-class value types. (Server config, hotfixable.) Write costs and the per-transaction dedup model: `../gotchas.md` → Scene Graph / engine specifics; persistable types and schema rules: `../language/persistence-evolution.md`.

## The two VMs

**Creator Verse runs on BPVM**; `[VVM]`-flagged features in `../language/` aren't available to creators. Rejected for creators on any VM: nested functions/closures (3502) and `live`/`await`/`upon`/`when`/`batch` (3506). `union` is 3506 on BPVM. A bound method as a value (`G := C.M; G(1)`) is fine. BPVM-specific behaviour: int overflow is a runtime error, enums are limited to 256 enumerators (3552), and a losing `race` arm still running when the race resolves drops its `defer`s if the enclosing task has finished by the arm's next suspend; per-feature notes are flagged `[BPVM]` in `../language/`.
