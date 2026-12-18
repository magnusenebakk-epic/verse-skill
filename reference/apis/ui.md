# Screen UI & HUD

Widgets (`/UnrealEngine.com/Temporary/UI`), the Verse side of widget blueprints, Fortnite widgets + HUD control (`/Fortnite.com/UI`), custom minimap/full-screen map layers (`/Fortnite.com/UI/Map`), and the player-input event layers. Building a widget blueprint (UMG) in the editor: `../uefn/widget-authoring.md`.

> **Digest = source of truth.** Exact signatures live in your build's generated digests; `grep` them. See `../uefn/toolchain.md`.

## `/UnrealEngine.com/Temporary/UI` — widgets (build screen UI)

`GetPlayerUI[Player]<transacts><decides>→player_ui`:

- **`player_ui`**: `AddWidget(W)` / `AddWidget(W, Slot:player_ui_slot)`, `RemoveWidget(W)`, `SetFocus(W)` (target must be focusable; a `SetFocus` before `AddWidget` applies when the widget is added, unless another widget got focus in between).
- **`widget`** (abstract base): `SetVisibility(widget_visibility)`/`GetVisibility()`, `SetEnabled(logic)`/`IsEnabled()`, `GetParentWidget[]`/`GetRootWidget[]` (both `<transacts><decides>`, fail when not in a `player_ui`).

Concrete widgets:

- Containers: `canvas` (runtime `AddWidget(canvas_slot)`/`RemoveWidget(widget)`; `canvas_slot{Anchors, Offsets:margin, SizeToContent:logic, Alignment:vector2, ZOrder, Widget}`; `MakeCanvasSlot(W, Position, ?Size, ?ZOrder, ?Alignment)<computes>` for fixed-position slots — no `Size` ⇒ `SizeToContent`), `stack_box{Orientation}` (+`stack_box_slot{Widget, HorizontalAlignment, VerticalAlignment, Padding, Distribution:?float}` — set `Distribution` to share space proportionally instead of desired size), `overlay` (stacked on top of each other, +`overlay_slot`), `button` (single-child `button_slot`; `OnClick():listenable(widget_message)`, `HighlightEvent()`/`UnhighlightEvent()` (hover), `var TriggeringInputAction:?input_action(logic)` to trigger Click from an input action).
- Leaves: `text_base` (**abstract** — the concrete `text_block` lives in `/Fortnite.com/UI`, below): `SetText(message)`/`GetText():string`, `SetTextColor/Size/Opacity`, `SetJustification(text_justification)`, `SetOverflowPolicy`, `var AutoWrap:logic`/`var WrapWidth:float` (≤0 = no wrap)/`var WrappingPolicy:text_wrapping_policy`; `texture_block` (`SetImage(texture)`, `SetTint(color)`, `SetDesiredSize(vector2)`, `SetTiling(image_tiling, image_tiling)` `Stretch`/`Repeat`); `material_block` (the same over a `material`, without `SetTiling`); `color_block` (`SetColor`/`SetOpacity`/`SetDesiredSize`).
- Layout types: `anchors{Minimum,Maximum:vector2}` ((0,0)=top-left … (1,1)=bottom-right), `margin{Left,Top,Right,Bottom}` (**units: 1.0 = one pixel at 1080p**), `horizontal_alignment`/`vertical_alignment` (`Center`/`Left|Top`/`Right|Bottom`/`Fill`), `orientation`, `widget_visibility` (`Visible`/`Collapsed` (no layout space)/`Hidden` (keeps layout space)), `text_justification` (`Left`/`Center`/`Right`/`InvariantLeft`/`InvariantRight` — Left/Right flip under RTL cultures), `text_overflow_policy` (`Clip`/`Ellipsis`), `text_wrapping_policy` (`LineBreak`/`PerCharacter`), `player_ui_slot{ZOrder, InputMode:ui_input_mode}` (`None`/`All` — whether the widget consumes input), `widget_message{Player, Source}` (the payload of every widget `listenable`).
- **`color` is not sRGB.** `SetTextColor`, `SetTint`, `SetColor` and `SetShadowColor` take a Verse `color` (ACES 2065-1, linear); `color{R := …}` filled with sRGB numbers is a different color. Convert picker values with the `MakeColorFrom…` functions (`../language/verse-org.md` → Colors).
- **`vector2`/`vector2i` are defined in `/UnrealEngine.com/Temporary/UI` itself** (`X`/`Y`, `float`/`int`), together with their math: `+ -`, scalar `*` (by `float`/`int`; no component-wise `vector2 * vector2`), `/` (`vector2` only: scalar or component-wise), unary `-`, `Length`/`LengthSquared`, `MakeUnitVector[]`, `Distance`/`DistanceSquared`/`DotProduct`, `Lerp`, `IsAlmostEqual[]`/`IsAlmostZero[]`/`IsFinite[]`, `ReflectVector[]`, `Equals[]` (`vector2i`), `ToVector2`/`ToVector2i[]`, `ToString`. UI code needs no SpatialMath import for them. `/UnrealEngine.com/Temporary/SpatialMath`'s `vector2`/`vector2i` are now **aliases of the UI types** (same type, values pass freely). `/Verse.org/SpatialMath` still has no `vector2`. Untested whether importing both `Temporary/UI` and `Temporary/SpatialMath` makes a bare `vector2` ambiguous. If the compiler complains, drop the SpatialMath import or write `(/UnrealEngine.com/Temporary/UI:)vector2`. Files importing both the old and the `/Verse.org` SpatialMath must still qualify shared names (`(/UnrealEngine.com/Temporary/SpatialMath:)vector3`).

UI is usually built declaratively in a `<constructor>` with a `let:` block (see `../patterns.md` §6). Widget-facing APIs take `message`, not `string` — every static player-facing string is a dedicated `<localizes>` field (see `../language/modules-access.md` → Localization). Dynamic text comes from a parameterized `<localizes>` function (`ScoreText<localizes>(Score:int):message = "Score: {Score}"`), called from unannotated code outside failure contexts. A `message` isn't comparable; to tell whether a text changed, compare the rendered text (`../language/modules-access.md` → Localization). **Player names:** `PlayerName<localizes>(Agent:agent):message = "{Agent}"` renders the display name in `text_block` and `billboard_device.SetText` (measured on 42.30). No API returns the name as a `string`.

**Measured on 42.30:**
- **Re-showing:** `Collapsed` → `Visible` didn't re-show an `overlay` in a `canvas_slot`. Toggle `Hidden` ↔ `Visible` instead, and tag delayed hides with an id/counter so an old timer can't hide a newer popup.
- **Variable-length lists** (leaderboards, rosters): don't collapse and re-show rows. Rebuild: `RemoveWidget` the old one and `AddWidget` one with exactly N rows.
- **Clickable menus** need `AddWidget(W, player_ui_slot{InputMode := ui_input_mode.All})`, which shows the cursor; close them with `RemoveWidget`. HUD overlays use `ui_input_mode.None` so they don't take gameplay input.
- **`Print` is on screen** for players in sessions and private versions. Gate it behind a debug flag (`../uefn/debugging.md`) and never use it as player UI.
- **Refined-float parameters:** `SetTextOpacity`/`SetOpacity` take `type{_X:float where 0.0 <= _X, _X <= 1.0}`. A helper that forwards a plain `float` is 3509, so give the helper parameter the same refined type.

## Widget blueprints (UMG) from Verse

A widget blueprint with Verse fields reflects as a `class(widget)` in the project's asset digest: construct it with an archetype, add it like any widget and drive it by setting its fields (the generated class: `../uefn/asset-reflection.md`). Fields, bindings, animations, buttons and art are authored in the blueprint: `../uefn/widget-authoring.md`.

- **Button clicks** reach Verse through an `event` field that the blueprint binds to a button. A field without parameters reflects as `PlayClicked<public>:event(tuple()) = external {}`. Subscribe a `():void` method, `Sub := Menu.PlayClicked.Subscribe(OnPlayClicked)` (it returns a `cancelable`), or `Await()` the field in a coroutine (`../language/concurrency.md`). Add the widget with `player_ui_slot{InputMode := ui_input_mode.All}`, as for any clickable menu (above). (Seen in the 44.10 editor; a click was not followed through a session.)

## `/Fortnite.com/UI`

- **`text_block`** — the concrete text widget (`class<final>(text_base)`); adds drop-shadow: `SetShadowOffset(?vector2)`/`SetShadowColor(color)`/`SetShadowOpacity`.
- **Styled buttons**: `text_button_base` (abstract: `DefaultText<localizes>`, `OnClick():listenable(widget_message)`, `SetText(message)`/`GetText()`, `var TriggeringInputAction:?input_action(logic)`) → `button_loud` / `button_regular` / `button_quiet`.
- **`slider_regular`**: fields `DefaultValue`/`DefaultMinValue`/`DefaultMaxValue`/`DefaultStepSize`, + `SetValue`/`SetMinValue`/`SetMaxValue`/`SetStepSize` and the matching `Get*` (setters clamp/enforce min ≤ max), `OnValueChanged():listenable(widget_message)`.
- **HUD control**: `fort_playspace.GetHUDController()` → `fort_hud_controller` with all-player `ShowElements`/`HideElements`/`ResetElementVisibility` and per-player `ShowElementsForPlayer`/`HideElementsForPlayer`/`ResetElementsForPlayer` (all take `[]hud_element_identifier`; **player-specific rules override general ones** and only `ResetElementsForPlayer` clears them). The old `player_ui.ShowHUDElements`/`HideHUDElements`/`ResetHUDElementVisibility` are `@deprecated` (they affected all players).
- **`hud_element_identifier` catalog**: `creative_hud_identifier_*` (`all`, `build_menu`, `crafting_resources`, `elimination_counter`, `equipped_item`, `experience_level`/`_supercharged`/`_ui`, `health`, `health_numbers`, `hud_info`, `interaction_prompts`, `map_prompts`, `minimap`, `pickup_stream`, `player_count`, `player_inventory`, `round_info`, `round_timer`, `shield_numbers`, `shields`, `storm_notifications`, `storm_timer`, `team_info`), `player_hud_identifier_all`, `hud_identifier_world_resource_*` (`wood`/`stone`/`metal`/`permanite`/`gold_currency`/`ingredient`), `hud_identifier_visual_sound_effect_*` (`weapons`/`loot`/`movement`/`vehicle`/`healing`/`all`). (The digest also ships misspelled duplicates `mimimap`/`shileds` — use the correctly-spelled ones.)

## `/Fortnite.com/UI/Map` — custom map layers

Replace the island map (minimap and full-screen map) for a group of agents. Same shape as `/Verse.org/Chat` channels: an `agent_group` decides who sees it, and you register the layer on the simulation entity.

- **`map_layer(member_info)`** (`class<final><unique>(enableable)`, `member_info:subtype(has_map_member_info)`): `Group:agent_group_interface(member_info)` (who sees it; required), `var View:map_source` (image plus the area it covers), `var Appearance:map_appearance`, `var Priority:float`. `Enable()`/`Disable()`/`IsEnabled[]` turn it on and off without unregistering. `IsActiveFor[Agent]<decides><reads>` succeeds when this layer is the map that agent currently sees.
- **Layers don't stack.** Each agent sees one map: the enabled layer with the highest `Priority` whose group holds them. On equal priority, the source that most recently became active for that agent wins (registered, enabled, or the agent joined its group later). Map Controller devices compete in the same ordering. With no winning layer the agent sees the island map.
- **Registration** on the simulation entity (`Entity.GetSimulationEntity[]`): `Sim.AddMapLayer(Layer):result(void, add_map_layer_error)` (error if the layer is already registered or the entity isn't in a world), `RemoveMapLayer(Layer):result(void, remove_map_layer_error)` (error if not registered), `GetMapLayers()<reads>:[]map_layer(has_map_member_info)`. Add/Remove have no effect specifiers (default `no_rollback`), so call them outside failure contexts and `<transacts>` code. **Registered layers are dropped when the round ends. Add them again each round.**
- **`map_source`** (abstract): `Center:(/Verse.org/SpatialMath:)vector3` (world space, required) and `Width:float` (side length in cm of the **square** area covered, > 0). Concrete sources: `map_capture_source` (rendered live from the world), `map_texture_source{Image:texture}`, `map_material_source{Material:material}`.
- **`map_appearance`** (struct; the winning layer supplies all of it): `Zoom:map_zoom` (`map_zoom_fixed{Factor}`, > 0, larger zooms in further; or `map_zoom_full_frame{}`, which fits the whole map in the minimap panel), `Shape:map_shape` (`Default` (player setting)/`Square`/`Circular`), `RotationMode:map_rotation_mode` (`Default`/`On` (rotates with facing)/`Off`), `Opacity:float` (clamped to 0–1), `WalkingOpacity:?float` (opacity while the character moves; unset keeps the default), `ShowInfoPanel:logic` (the game info panel on the full-screen map), `MaskedMaterial:?material` (mask over the map image; the live capture ignores it).
- **Per-member override:** your member-info class implements `has_map_member_info` (a `member_info_interface`), whose `Appearance:?map_appearance` replaces the layer appearance for that member when set.
- **Bad values are silently ignored** (the set has no effect): a `View` with a non-finite `Center` or a non-finite or non-positive `Width`, an appearance with NaN/Inf opacity, walking opacity or zoom, or a zoom `Factor` ≤ 0, and a NaN/Inf `Priority`. An invalid member `Appearance` falls back to the layer appearance.

```verse
using { /Fortnite.com/UI/Map }
using { /Verse.org/AgentGroup }
using { /Verse.org/Assets }
using { /Verse.org/SceneGraph }
using { /Verse.org/Simulation }
using { /Verse.org/SpatialMath }

map_member := class(has_map_member_info){}

ShowMap(Sim:entity, MapImage:texture, Player:player):void =
    Viewers := agent_group(map_member){}
    Layer := map_layer(map_member):
        Group := Viewers
        View := map_texture_source{Image := MapImage, Center := vector3{}, Width := 20000.0}
        Appearance := map_appearance{Zoom := map_zoom_full_frame{}, Shape := map_shape.Square, Opacity := 1.0}
        Priority := 10.0
    Sim.AddMapLayer(Layer)                 # re-add after every round end
    Viewers.AddMember(Player, map_member{}) # Player sees it unless a higher-priority source wins
```

## Player input

The full input stack — `/Verse.org/Input`, `/UnrealEngine.com/ControlInput`, asset types, built-in action/mapping catalogs (incl. the UI-mode mappings with default bindings), viewport↔world bridging, and the experimental Scene Graph input routing with `Modal`/`Menu`/`HUD`/`Game` priority bands (for menus that swallow input) — lives in **`input.md`**. Widget-relevant knobs here: `player_ui_slot{InputMode:ui_input_mode}` (`None`/`All`) controls whether a widget consumes input, and `button`/`text_button_base` can auto-trigger from an action via `var TriggeringInputAction:?input_action(logic)`.
