# UEFN Editor MCP (optional)

Read this only when the UEFN editor's MCP server is connected (its tools are `list_toolsets`, `describe_toolsets`, `describe_tools` and `call_tool`). Without it, write the code and say it's unverified (`toolchain.md`). Everything here was measured on UEFN 44.10 except what is marked `[42.30]`: that was measured on 42.30 and not re-checked, and a tool named in it may have been renamed since.

## Setup

- **Enable:** turn on the UEFN MCP server in Project Settings (and **Experimental Access → Enable Project Python Scripts** for editor Python; `island-and-publishing.md`). Available toolsets depend on your build and account permissions, so always start with `list_toolsets`. Connect your MCP client to `http://127.0.0.1:8000/mcp` (for example in Claude Code: `claude mcp add --transport http --scope user <name> http://127.0.0.1:8000/mcp`).
- **Only one editor serves port 8000** `[42.30]` (normally the first one opened). A fresh editor launch needs a new MCP session (reconnect, i.e. a new `initialize`); the old session silently stops working.
- **Preflight:** `list_toolsets`. Without project Python scripts enabled, Python and some scene/object toolsets may be missing `[42.30]`.
- **Ground rules:** work only in the user's chosen project; name scratch files and entities `zz_…`; only one agent drives the editor at a time. Editor tools do not drive player input in a session, so test with event- or timer-driven Verse and give the user a short manual test script for the input parts.

## Toolsets

- **Discover, then call:** `list_toolsets` → `describe_toolsets {toolset_names}` for a toolset's tools → `describe_tools {tool_names: ["<Toolset>.<Tool>"]}` for a tool's argument schema → `call_tool {toolset_name, tool_name, arguments}`.
- **Names change between builds.** The core toolsets were all renamed between 42.30 and 44.10, so read a tool's schema before its first call instead of trusting a name or an argument list from this file.

| Toolset | Tools | For |
|---|---|---|
| `SolarisEditor.VerseSourceEditorSubsystem` | `ReadFile`, `WriteFile`, `Replace`, `SearchFiles`, `ListFiles`, `Move`, `Delete`, `GetProjectInfo`, `GetWorkspaceFolders`, `BuildAll`, `GetLastBuildDiagnostics` | `.verse` files and the build |
| `EntityEditor.SceneGraphEditorSubsystem` | `CreateEntity`, `ListEntities`, `GetEntityTransform`, `SetEntityTransform`, `AddComponent`, `GetComponents`, `ListComponentClasses`, `AddEntityTags`, `CreatePrefab`, `GetPrefab`, `ListPrefabs`, `DescribePrefab`, `ApplyPrefabEdits` | Entities, components, prefabs |
| `ValkyrieFortniteToolset.SessionToolset` | `StartSession`, `StopSession`, `GetSessionStatus`, `StartGame`, `StopGame`, `PushChanges`, `GetVerseOutput`, `ListClients`, `GetClientLogEntries` | Launch Session |
| `EditorToolset.ObjectToolset` | `GetProperties`, `SetProperties` | Properties of any object, by path |
| `EditorToolset.LevelToolset` | `FindActors`, `AddToSceneFromAsset`, `TraceWorld`, `SaveCurrentLevel` | Level actors, traces |
| `EditorToolset.AssetToolset` | `SaveAsset` | Assets |
| `editor_toolset.toolsets.python_scripting.PythonScriptingTools` | `read_me`, `search_symbols`, `get_symbol`, `execute_python` | Editor Python |
| `CreativeDeviceTools.CreativeDeviceSubsystem` | (read them with `describe_toolsets`) | Epic devices |

- **Also used:** `EntityEditor.SceneGraphEditorSubsystem` has `ListEntityClasses`, `GetPrefabOverrides` and `GetEntityBounds` too, and `EditorToolset.ObjectToolset` has `SearchSubclasses`. Other toolsets: `VerseTagsEditor.VerseTagsEditorSubsystem` (`ListTags`), `EditorToolset.StaticMeshToolset` (`GenerateConvexCollisions`), `EditorToolset.EditorAppToolset` (`OpenEditorForAsset`), `SceneCaptureToolset.SceneCaptureToolset` (`CaptureEditorViewport`, `Capture`). In running text below, the last name of the toolset stands for the whole.
- **On 42.30 these were named** `ValkyrieToolset.{VerseToolset, EntityToolset, SessionToolset, DeviceToolset}`, `ObjectTools.get_properties`/`set_properties`, `SceneTools.trace_world`/`find_actors`, `AssetTools.save_assets` and `ProgrammaticToolset.execute_tool_script` (replaced by `execute_python`).
- **Object arguments** are `{"refPath": "<object path>"}`.

## Paths

- **Files vs Verse:** the file tools address the project as `/<project-guid>/…` (`GetProjectInfo` returns it as `rootPath`). Verse `using` paths start at the project's Verse path instead (`toolchain.md` → Project & module layout).
- **Verse class** (for `AddComponent`, `refPath` values and `unreal.load_class`): `/<project-guid>/_Verse.<Module>-<class>`. Nested modules are joined with `-`: `_Verse.<Module>-<SubModule>-<class>`.
- **A mesh asset's component class:** `/<project-guid>/_Verse/Assets.<Module>-<SubModule>-<mesh asset>`.
- **`<localizes>` message object:** `/<project-guid>/_Verse.Default__<Module>-<SubModule>:__verse_0x<hash>_<MessageName>`.
- **Prefab class:** the prefab's object path with `_C` appended (`/<project-guid>/<Folder>/EP_Trap.EP_Trap_C`).
- **Engine classes:** the base entity is `/EntityFramework/_Verse/VNI/Entity.entity`, the cube mesh `/VerseEngineAssets/_Verse/VNI/VerseEngineAssets.BasicShapes_cube`.
- **A component on an entity:** `<entity path>.<Module>-<component class>_0`. Its Verse fields appear as `__verse_0x<hash>_<Field>` in sub-object paths and in error messages.
- **Verse tag:** its Verse path, `/InvalidDomain/<Project>/<tag>` (not the GUID path), as `VerseTagsEditorSubsystem.ListTags` lists it.
- **New assets reflect only after they are saved** (`asset-reflection.md` → Gotchas): until then `ListComponentClasses` has no class for the asset. Save (see Assets), then rebuild.

## Verse files and the build loop

- **Files:** `ReadFile`, `WriteFile`, `Replace`, `SearchFiles`, `ListFiles`, `Move`, `Delete`. Arguments on 42.30: `WriteFile(path, content, bCreateIfMissing)`, `Replace(path, oldString, newString)`. A folder is a module.
- **Digests:** `GetWorkspaceFolders` lists the project's own package, its asset digest and `/Built-in Digests`, the last two read-only; read the digests there with the file tools. A digest's header names the build (`Generated from build: ++Fortnite+Release-44.10-CL-…`).
- **Build:** `BuildAll` (about 3 s `[42.30]`) returns the diagnostics; `GetLastBuildDiagnostics` returns the last build's again. Loop: write → `BuildAll` → fix → repeat. No errors only means it compiles.
- **Never delete or move `.verse` files on disk while the editor is open.** Builds then fail with "Error getting text contents of snippet". Use the `Delete` and `Move` tools (on a folder only when everything in it is a `.verse` file) or the Verse Explorer.

## Entities, components and prefabs

- **Create:** `CreateEntity(entityClass = /EntityFramework/_Verse/VNI/Entity.entity, transform, name, parentEntity?)`; the transform is described under Transforms, the other argument names are the 42.30 ones. The base `entity` works even though `ListEntityClasses` doesn't list it `[42.30]`. Your own `class(entity)` subclasses can be created once built `[42.30]`.
- **Find classes:** `ListComponentClasses(nameFilter)` and `ListEntityClasses(nameFilter)`; on 42.30 each result carried a `bIsPrefab` flag.
- **Add components:** `AddComponent` with the component's class path (see Paths). `GetComponents` lists an entity's components.
- **Properties:** `ObjectToolset.GetProperties`/`SetProperties` on the component's path (see Properties). `@editable` values set this way are what the session runs with. On 42.30 the entity toolset had its own `ListComponentProperties` and `SetComponentProperty`.
- **Tags:** `AddEntityTags` with the tag's path (see Paths).
- **Prefabs:** `CreatePrefab` makes one, and its `parentClass` derives it from an entity class such as an item template. `DescribePrefab` lists a prefab's components, inherited ones included. `GetPrefabOverrides` lists what a placed instance overrides. Also there: `ListPrefabs`, `GetPrefab`, `ApplyPrefabEdits`.
- **Listed prefabs** `[42.30]`: many are internal. A disallowed one makes `StartSession` fail validation, so validate before relying on one.
- **One File Per Entity works per top-level entity.** Each top-level entity of the level is a package under `Content/<Map>/` that holds its whole subtree; child entities share the root's package (Python `is_package_external()` is false on them).
- **Check placement:** `LevelToolset.TraceWorld` traces from a start to an end point against the level and returns the hit distance; `GetEntityBounds` returns an entity's bounds. To look at the result, `SceneCaptureToolset.CaptureEditorViewport` captures an editor viewport and `Capture` renders the level offscreen from a given camera (on 42.30 `EditorAppToolset.CaptureViewport {captureTransform}` returned a PNG, and the editor view showed hidden things too).

## Transforms

- **Shape:** the Scene Graph tools take `transform: {translation, rotation, scale3D}`, with the rotation as pitch, yaw and roll in degrees.
- **Tool transforms are engine FRU** (X forward, Y right, Z up), whatever the editor is set to display. `CreateEntity`, `SetEntityTransform`, `GetEntityTransform` and `TraceWorld` take and return FRU values even while the editor shows LUF. Tool Y is Right, the opposite of Verse's `Left` (`../apis/scene-graph.md` → Transforms).
- **Roll +90° turns local Up to +Y** (-90° to -Y, 180° to -Z). A child entity given roll +90° so that its Up would point along -Y pointed along +Y, and Verse code that read that Up axis as a surface normal got it inverted.
- **Check an orientation before relying on it,** in `execute_python`: `unreal.MathLibrary.get_up_vector(unreal.Rotator(roll=90, pitch=0, yaw=0))` returns `(0, 1, 0)`. The Python toolset's `read_me` describes the frames and has `luf.*` conversion helpers.
- **Cube:** to rest a BasicShapes cube (100 cm, centre pivot: `../apis/scene-graph.md`) on ground at height `G`, place it at `G + 50 × scale.z`.
- **Actors** `[42.30]`: `ActorTools.set_actor_transform` with only a rotation moves the actor to the world origin, so always pass location, rotation and scale.

## Properties

`ObjectToolset.GetProperties` and `SetProperties` work on any object path: an actor, a component on an entity, a sub-object, an asset.

- **`values` is a JSON string,** not an object: `"{\"debug\": true}"`.
- **Keys are the field names with a lower-case first letter** (`ItemRules` → `itemRules`, `NPCBehaviorScript` → `nPCBehaviorScript`), which is how `GetProperties` returns them. A Verse field's PascalCase name was accepted on a write too.
- **A rejected value** comes back as an error that names the property and the shape it expects, e.g. `… expected shape: {"refPath":"<object path of existing …>"}`.
- **Read back after writing.** `true` does not mean every key was applied (next bullet).
- **Instanced sub-object** (an `@editable` field that already holds a Verse class instance): set its fields on the sub-object's own path, `<component path>.__verse_0x<hash>_<Field>` (read the field with `GetProperties` to get it). A nested `{"profile": {"debug": true}}` written to the owner returned `true` and changed nothing, while another key in the same call was applied.
- **A Verse class-typed `@editable` field accepts only an existing object.** The tool's class wrapper `{"refPath": "<class path>", <fields>}`, which should create an instance, is rejected for a single field with no default and for an array element alike, even though `SearchSubclasses` lists the class under that path. Create the object in `execute_python` with the component as its outer, then reference it:

  ```python
  obj = unreal.new_object(
      unreal.load_class(None, '/<project-guid>/_Verse.<Module>-<class>'),
      outer=unreal.load_object(None, '<component path>'), name='FloorRule')
  obj.get_path_name()
  ```

  `SetProperties(<component>, {"rule": {"refPath": "<that path>"}})` then returns `true`, and the new object's own fields are set with `SetProperties(<that path>, …)`.
- **A placed instance of a prefab that holds script-created objects fails to save.** The prefab itself saves. For preset objects on a prefab that gets placed in a level, declare them in Verse instead, as the field's default in a component subclass (`F<override>:t = …`, `../language/classes.md`).
- **On an asset's own instanced property the class wrapper works,** nested too. One write created an NPC character definition's behavior modifier and, inside it, an instance of the Verse behavior class: `{"behavior": {"refPath": "<modifier class>", "nPCBehaviorScript": {"refPath": "/<project-guid>/_Verse.<Module>-<behavior class>"}}}` (which modifier class: `../apis/ai.md`).
- **Class reference:** a field that holds a prefab class took the class path as a plain string (see Paths).
- **`message` field** (e.g. `description_component`'s `Name`, `Description`, `ShortDescription`): a plain string is rejected, because the field holds a message object. Declare a module-level message in Verse (`MsgItemName<public><localizes>:message = "Floor Trap"`), build, and point the field at its object: `{"name": {"refPath": "/<project-guid>/_Verse.Default__<Module>:__verse_0x<hash>_MsgItemName"}}`. Find the exact path by scanning `unreal.ObjectIterator` for the message's name in `execute_python`. The text stays localizable.
- **A map keyed by an object can't be written as text.** `CosmeticLoadout` on a `fort_player_character` prefab's cosmetic loadout component maps a category object (`OutfitCosmeticCategory`, a module-level Verse value with the same path form as a message object) to an outfit class. `SetProperties` answers that the category object "is not allowed to be referenced by property …". In `execute_python`, `set_editor_property('__verse_0x<hash>_CosmeticLoadout', {<category object>: <outfit class>})` on the component sets the map and records a prefab override, and the saved prefab keeps it; the property is addressed by its mangled name. What the loadout does: `../apis/characters-combat.md`.
- **Item icon:** set `icon` on the item's `icon_component`, `{"icon": {"refPath": "<texture path>"}}` (`../apis/itemization.md`). The texture wrapper object under the component can't be written; its asset field is locked.
- **Device reference:** see Epic devices.

## Python

`PythonScriptingTools` has `read_me` (call it once first), `search_symbols`, `get_symbol` and `execute_python`.

- **`script` is a code-block object,** not a string: `{"script": {"language": "Python", "content": "…"}}`. A bare string fails with `Parameter error: Unable to import JSON value into property script`.
- **The result is the script's final expression.** Top-level `await` works.
- **Batch tool calls** with `await call_tool('<Toolset>.<Tool>', **kwargs)`.
- **Scripts have the editor's `unreal` module,** which reaches what the tools don't: creating objects (`unreal.new_object`), finding loaded objects by name (`unreal.ObjectIterator`), writing properties the tools refuse (`set_editor_property`), engine math (`unreal.MathLibrary`), asset operations (`unreal.EditorAssetLibrary`).

## Assets

- **Save:** `AssetToolset.SaveAsset` saves one asset and `LevelToolset.SaveCurrentLevel` the level. From Python, `unreal.EditorAssetLibrary.save_directory('/<project-guid>/<Folder>', only_if_is_dirty=True, recursive=True)` saves a folder in one call.
- **Duplicating a prefab** with `unreal.EditorAssetLibrary.duplicate_asset` keeps its instanced sub-objects, and they still point at the original's prefabs, messages and icon. Repoint them in the copy.
- **Simple collision for a generated mesh:** `StaticMeshToolset.GenerateConvexCollisions(hullCount=1)` gives a Geometry Script mesh a box simple collision, which blocks everything by default.
- **Collision for a mesh with an opening:** one convex hull closes the opening (an arch blocked capsule traces across its doorway). Setting the mesh to use its complex collision as simple did not change what capsule traces hit on a placed entity; `unreal.StaticMeshEditorSubsystem.set_convex_decomposition_collisions` did, on a newly created instance. An instance that was already placed kept its old collision in the editor until the next session cook.

## Sessions

- **Start:** `StartSession`. It validates the island and **saves the level and its external actors**, so remove scratch actors first `[42.30]`. The first start took about 96 s, most of it cooking and loading the island.
- **Long calls time out while the editor carries on.** `StartSession` and `PushChanges {"bVerseOnly":false}` returned `The operation timed out.` to the MCP client and still ran to completion in the editor. Don't send them again: poll `GetSessionStatus` until it reads `Connected`.
- **State** `[42.30]`: once connected, `GetGameState` = CanStart or Running; the match may start on its own. `StartGame` errors with "not in a startable state" while a match is running and "not currently available" while loading. `StopGame` → `StartGame` restarts the round in about 1 s.
- **Iterate:** a running session keeps the old code until pushed. `PushChanges {"bVerseOnly":true}` hot-pushes Verse (about 10 s) `[42.30]`; `{"bVerseOnly":false}` pushes level and property edits too and restarts the round (50–80 s on 42.30).
- **Mid-match, the Verse-only push answers `The Refresh command is not currently available.`** `StopGame`, then push with `bVerseOnly:false`.
- **The round restarts on the old code first.** After `StopGame` and a full push, the match restarted on the previous code, and the new content started loading about 20 s later. Confirm a new startup `Print` tag before trusting a test.
- **Don't `BuildAll` mid-session** `[42.30]`: `StopSession` first, or hot-push with `PushChanges`.
- **Modal dialog:** while the editor shows one, every call returns at once with `Not run: the Unreal Editor is showing a modal dialog, which blocks editor tools. This call made no changes. …` (on 42.30 the calls hung). The refusal can be transient: a batch of calls sent during a round restart got it with no dialog on screen, and the same calls succeeded a minute or two later. Retry once, then ask the user to close the dialog.
- **Slow task:** while the editor is busy with a long operation (a big save, a cook), calls return `Not run: the Unreal Editor is running a slow task`. Wait and retry. On 42.30 a big level save blocked every call for about 2 minutes instead.
- **Validation failure** `[42.30]`: `StartSession` returns "Validation failed" and UEFN opens a modal "Unable to Play" dialog. The reasons ("Disallowed reference to …") are in the editor log file.
- **End:** `StopSession`, which leaves the Fortnite client open `[42.30]`. There's no publish tool `[42.30]`: the user clicks Upload to Private Version, after you save (see Assets).

## Reading output

- **Server `Print` output:** `SessionToolset.GetVerseOutput` returns it as structured entries with a cursor. The same messages are in the editor log as `LogVerseFramework: : <message>` (the category was `LogVerse` on 42.30).
- **Editor log on disk:** `%LOCALAPPDATA%\UnrealEditorFortnite\Saved\Logs\UnrealEditorFortnite.log`. When filtering log text via any tool, keep patterns narrow because some engine lines are huge, and use plain-text tags (regex-special characters such as `[` break regex filters).
- **Client log** (`GetClientLogEntries`): no server prints; only prints of `<predicts>` code that ran on that client (`debugging.md` → Where output goes).
- **After an `Err`** (observed once) `[42.30]`: after a deliberate Verse `Err` in a session, the editor stopped answering MCP calls and later closed. Don't trigger runtime errors unattended; if calls hang, ask the user to check the editor.

## Island Settings

`ObjectToolset.GetProperties`/`SetProperties` on the `IslandSettings_0` actor (find it with `LevelToolset.FindActors`). Seen `[42.30]`: `totalRounds`, `respawnTime`, `roundWinCondition`, `eliminationsToEnd` + `eliminationsToEnd_Override`, `roundTimeLimit` + `roundTimeLimit_Override` (set both of each pair). Reading an unknown property name errors `[42.30]`.

## Epic devices (gameplay API access points)

Place an Epic device when it's the way to reach a gameplay API that Scene Graph doesn't cover yet (e.g. `team_settings_and_inventory_device.TeamMemberSpawnedEvent` for respawns), and reference it from an `@editable` field.
- **Place:** `LevelToolset.AddToSceneFromAsset` with the device's asset path, e.g. `/CreativeCoreDevices/SetupAssets/PID_Device_TeamSettings.PID_Device_TeamSettings`. The device is then a level actor, `/<project-guid>/…:PersistentLevel.Device_TeamSettings_V2_C_UAID_…`. On 42.30 `DeviceToolset.ListDeviceAssets(nameFilter)` gave the asset path (e.g. `PID_Device_CreatureSpawner_V2`, `PID_CP_Devices_RoundSettings_V2`), `PlaceDevice(assetPath, transform)` placed it and `ActorTools.set_label` named it.
- **Bind it to a component's `@editable` device array:** the elements are the device actors' paths, with no wrapper. For `Spawners:[]team_settings_and_inventory_device`, `SetProperties(<component>, {"spawners": [{"refPath": "<device actor path>"}]})` returned `true` and read back with the device.
- **A Verse device's field** `[42.30]` was bound through the field's sub-object instead: `GetDeviceProperties(holder, [Field])` returned `<actor>.<folder>-<class>_0.__verse_0x…_<Field>`, and `set_properties` on that path with `{"savedActor":{"refPath":"<device actor path>"}}` returned `true` and survived rebuilds. `SetDeviceProperty` rejected device actors there.
- **Configure:** `ObjectToolset.GetProperties`/`SetProperties` on the device actor. Many settings come in `X` + `X_Override` pairs, so set both `[42.30]`.

## Widget blueprints

Creating widgets, Verse fields, bindings and animations through the tools: `widget-authoring.md`.
