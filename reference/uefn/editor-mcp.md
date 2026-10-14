# UEFN Editor MCP (optional)

Read this only when the UEFN editor's MCP server is connected (tools named like `ValkyrieToolset.VerseToolset`). Without it, write the code and say it's unverified (`toolchain.md`). Everything here was measured on public UEFN 42.30 unless marked.

## Setup

- **Enable:** Project Settings → turn on **Python Editor Scripting** and **UEFN MCP Toolsets**. Then register the server once: `claude mcp add --transport http --scope user <name> http://127.0.0.1:8000/mcp`.
- **Only one editor serves port 8000** (normally the first one opened). A fresh editor launch needs a new MCP session (reconnect, i.e. a new `initialize`); the old session silently stops working.
- **Preflight:** `ValkyriePythonToolset.IsPythonEnabledInUEFN`. Without Python, the Object/Actor/Scene toolsets are missing.
- **Ground rules:** work only in the user's chosen project; name scratch files and entities `zz_…`; only one agent drives the editor at a time. The MCP can't simulate player input (walking, pressing), so test with event- or timer-driven Verse and give the user a short manual test script for the input parts.

## Toolsets

| Toolset | Status | Use |
|---|---|---|
| `ValkyrieToolset.VerseToolset` | official | Read/write/grep `.verse` files, `BuildAll` |
| `ValkyrieToolset.EntityToolset` | official | Create entities, add components, set component properties and transforms |
| `ValkyrieToolset.SessionToolset` | official | Launch Session, start/stop game, push changes |
| `ValkyrieToolset.DeviceToolset` | official | Place Epic devices and bind them to `@editable` fields |
| `ValkyrieToolset.ValkyriePythonToolset`, `EditorToolset.{LogsToolset, EditorAppToolset}`, `editor_toolset.toolsets.{actor, asset, object, scene, material, static_mesh, texture, programmatic, …}`, Niagara/UMG/MVVM/VerseFields/WidgetAnimation/GameplayTags/Physics | **undocumented** | Logs, viewport capture, property access, scene queries, asset authoring. Names and arguments may change |

- **Argument shapes:** object args are `{"refPath": "..."}`; a transform is `{"location":{x,y,z}, "rotation":{pitch,yaw,roll}, "scale":{x,y,z}}`.
- `ObjectTools.set_properties` takes `values` as a **JSON string** (an object returns `false`). On a bad value it reports "the following properties could not be set: X" but still applies the others in the same call.
- `ProgrammaticToolset.execute_tool_script` runs a sandboxed Python `run()` that calls `execute_tool(name, json)` to batch calls. `run()` must return a dict, and one failing tool call aborts the whole script.

## Verse files and the build loop

- **Paths:** the project root is `/<project-guid>`. `ListFiles("")` lists the project package plus the read-only digests (`/Verse.org (Verse)/Verse.digest.verse`, …); the digest header shows the build (`Generated from build: ++Fortnite+Release-42.30-CL-…`).
- **Files:** `WriteFile(path, content, bCreateIfMissing)`, `Replace(path, oldString, newString)`, `ReadFile`, `Grep`, `CreateDirectory`, `Delete(path, bRecursive)`. A folder is a module.
- **Build:** `BuildAll` (about 3 s) returns a diagnostics array; `[]` means success. Each entry has severity, code, message, file and span. Loop: write → `BuildAll` → fix → repeat. `[]` only means it compiles.
- **Never delete or move `.verse` files on disk while the editor is open.** The editor keeps tracking them, and every build then fails with "Error getting text contents of snippet". Delete with `VerseToolset.Delete` (it works only on folders that contain nothing but `.verse` files) or the Verse Explorer.

## Entities and components

- **Create:** `EntityToolset.CreateEntity(entityClass = /EntityFramework/_Verse/VNI/Entity.entity, transform, name, parentEntity?)`. The base `entity` works even though `ListEntityClasses` doesn't list it. Your own `class(entity)` subclasses can be created once built.
- **Add components:** `AddComponent(entity, componentClass)`. A Verse component class is `/<project-guid>/_Verse.<folder>-<class>`; the cube is `/VerseEngineAssets/_Verse/VNI/VerseEngineAssets.BasicShapes_cube`. Find classes with `ListComponentClasses(nameFilter)` / `ListEntityClasses(nameFilter)` (each result has a `bIsPrefab` flag).
- **Properties:** `ListComponentProperties`, then `SetComponentProperty(component, "Collidable", "false")`, using friendly names. Values are strings: `"3.5"`, and `"\"text\""` for strings. `@editable` values set this way were used at runtime.
- **Transforms:** `Get/SetEntityTransform`. A BasicShapes cube is 100 cm with its pivot at the centre, so to rest it on ground at height `G`, place it at `G + 50 × scale.z`. `ActorTools.set_actor_transform` with only a rotation moves the actor to the world origin, so always pass location, rotation and scale.
- **Check placement:** `SceneTools.trace_world(start, end)` traces against the level. `EditorAppToolset.CaptureViewport {captureTransform}` returns a PNG; the editor view shows hidden things too.
- **Prefabs:** many listed prefabs are internal. A disallowed one makes `StartSession` fail validation, so validate before relying on one.

## Sessions

- **Start:** `SessionToolset.StartSession(location?, rotation?)`. It validates the island and **saves the level and its external actors**, so remove scratch actors first. The first cook can take more than 2 minutes. Once the session was torn down while the client cook was still pending; a retry connected within seconds.
- **State:** afterwards `GetSessionStatus` = Connected and `GetGameState` = CanStart or Running; the match may start on its own. `StartGame` errors with "not in a startable state" while a match is running and "not currently available" while loading. `StopGame` → `StartGame` restarts the round in about 1 s.
- **Iterate:** a running session keeps the old code until pushed. `PushChanges {"bVerseOnly":true}` (about 10 s) hot-pushes Verse; `{"bVerseOnly":false}` (about 50–80 s) pushes level and property edits too and restarts the round. Confirm a new startup `Print` tag before trusting a test. If the Verse-only push answers "The Refresh command is not currently available", `StopGame` and push with `bVerseOnly:false`.
- **Don't `BuildAll` mid-session:** `StopSession` first, or hot-push with `PushChanges`.
- **Validation failure blocks the editor:** `StartSession` returns "Validation failed" and UEFN opens a modal "Unable to Play" dialog. Until a person closes it, every MCP call hangs. The reasons ("Disallowed reference to …") are in the editor log file, not in `GetLogEntries`, so read the file and tell the user to close the dialog.
- **Big level saves** can block every MCP call for about 2 minutes.
- **End:** `StopSession`, which leaves the Fortnite client open. There's no publish tool: the user clicks Upload to Private Version, after you save with `AssetTools.save_assets {"asset_paths": []}` (saves every dirty asset).

## Reading output

- Verse `Print`/`log` output from the session is in the **editor** log, category `LogVerse`: `LogsToolset.GetLogEntries(category="LogVerse", pattern=…, maxEntries=…)`. Always pass a category (the default is "LogsToolset"; `""` means all). Keep patterns narrow because some engine lines are huge, and use plain-text tags: a regex-special pattern such as one starting with `[` returned nothing.
- On disk: `%LOCALAPPDATA%\UnrealEditorFortnite\Saved\Logs\UnrealEditorFortnite.log`.
- The Fortnite client log has no Verse prints, so `GetClientLogEntries` isn't the place for Verse output.
- **After an `Err` (observed once):** after a deliberate Verse `Err` in a session, the editor stopped answering MCP calls (probably a modal dialog) and later closed. Don't trigger runtime errors unattended; if calls hang, ask the user to check the editor.

## Widget blueprints with Verse fields (undocumented toolsets)

1. `UMGToolSet.CreateWidgetBlueprint {folderPath, assetName, parentClass:{"refPath":"/Script/UMG.UserWidget"}}`, then `AddWidget` a `/Script/UMG.CanvasPanel` root. Widgets are addressed as `<WBP path>:WidgetTree.<Name>`.
2. **Text:** native `TextBlock` is "not permitted in this project". Add an `Image`, then `ReplaceWidgetWithTemplate` with `/Game/Valkyrie/UMG/UEFN_TextBlock.UEFN_TextBlock_C` and `RenameWidget` it.
3. `VerseFieldsToolset.AddVerseField` (spec `{type, eventParameterTypes, defaultValue, visibility:"Public", writeAccess, bIsVar}`; `GetSupportedVerseFieldTypes` lists the types), then `BindWidgetPropertyToVerseField {verseFieldName, targetWidget, widgetPropertyPath:"Text", mode:"OneWayToDestination"}`. `MVVMToolset.ListBindableWidgetProperties` lists the valid paths (`Text`, `ColorAndOpacity`, `Visibility`, `RenderOpacity`).
4. **Reflect:** `EditorAppToolset.OpenEditorForAsset` → `UMGToolSet.CompileWidgetBlueprint` → `AssetTools.save_assets [WBP]` → `BuildAll`. Until the widget editor has been opened once, the digest class stays empty. The Verse side: `asset-reflection.md`.

## Island Settings

`ObjectTools.get_properties`/`set_properties` on the `IslandSettings_0` actor (find it with `SceneTools.find_actors {"name":"Island"}`). Seen: `totalRounds`, `respawnTime`, `roundWinCondition`, `eliminationsToEnd` + `eliminationsToEnd_Override`, `roundTimeLimit` + `roundTimeLimit_Override` (set both of each pair). Reading an unknown property name errors.

## Epic devices (gameplay API access points)

Place an Epic device when it's the way to reach a gameplay API that Scene Graph doesn't cover yet (e.g. `team_settings_and_inventory_device.TeamMemberSpawnedEvent` for respawns), and reference it from an `@editable` field.
- **Place:** `DeviceToolset.ListDeviceAssets(nameFilter)` gives the asset path (e.g. `PID_Device_CreatureSpawner_V2`, `PID_CP_Devices_RoundSettings_V2`; a Verse device class is `/<project-guid>/_Verse.<folder>-<class>`). `PlaceDevice(assetPath, transform)` returns the actor path; name it with `ActorTools.set_label`.
- **Bind it to an `@editable` field** (measured on a Verse device's field): `GetDeviceProperties(holder, [Field])` returns the field's sub-object `<actor>.<folder>-<class>_0.__verse_0x…_<Field>`. Then `ObjectTools.set_properties(instance = that path, values = '{"savedActor":{"refPath":"<device actor path>"}}')` returns `true`, and the binding survives rebuilds. `SetDeviceProperty` rejects device actors here. Binding a component's `@editable` device field this way wasn't measured; inspect it with `ListComponentProperties` first.
- **Configure:** `ObjectTools.list_properties`/`get_properties`/`set_properties` on the device actor. Many settings come in `X` + `X_Override` pairs, so set both.
