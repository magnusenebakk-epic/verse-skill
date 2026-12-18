# Widget Blueprints with Verse Fields

Building a HUD or menu as a UMG widget blueprint that Verse drives through Verse fields: widgets, fields, bindings and conversions, view conditions, clickable buttons, animations, sliced art, UI and font materials, mostly through the editor MCP tools and editor Python. Read it only when a HUD or menu is built from a widget blueprint. Widgets built in code and the Verse calls: `../apis/ui.md`. The reflected class: `asset-reflection.md`. The tools themselves (finding and calling them, `ObjectToolset`, `execute_python`): `editor-mcp.md`. Everything here was observed in the 44.10 editor and its builds (tool results, digests, designer previews); only what is marked was also measured in a Launch Session.

## How Verse drives a widget blueprint

Verse works with the blueprint's **Verse fields**, which reflect as members of the blueprint's `class(widget)`. Inside the blueprint, the View Bindings connect each field to the widget tree:

| Purpose | Field | Connection in the blueprint |
|---|---|---|
| Show a value (text, opacity, image, visibility) | a value field (`message`, `float`, `material`, `bool`, …) | a view binding to a widget property, through a conversion function when the types differ |
| Play or stop an animation | a value field, usually an `int` | a view condition that calls `QueuePlayAnimation` or `QueueStopAnimation` |
| Report a click | an `event` field | a view event binding on the button |

The tools are in three toolsets: `UMGEditor.WidgetBlueprintEditorSubsystem` (widget tree, animations, previews), `VerseFieldsToolset.VerseFieldsToolset` (fields) and `MVVMToolset.MVVMToolset` (bindings, conversions, conditions). Brush, font and keyframe details that the tools don't reach are set with editor Python.

## Widgets

- `CreateWidgetBlueprint` creates the asset, and `CreateAndAddWidget` adds a widget of a given `widgetClass` to its tree.
- **Text** is the UEFN text block: `CreateAndAddWidget` with `widgetClass` `/Game/Valkyrie/UMG/UEFN_TextBlock.UEFN_TextBlock_C` adds it directly. From Python its template has the usual text-block properties (`font`, `color_and_opacity`, `shadow_offset`, `justification`). The default font is `/FortUILibrary/Fonts/BurbankSmall`, typeface `Black`.
- **Buttons:** `UIFrameworkCustomButtonWidget` (Clickable buttons, below).

## Verse fields

`AddVerseField` declares a field, and `GetSupportedVerseFieldTypes` lists the types. The types and the generated class: `asset-reflection.md` → Widget Blueprint Verse fields.

- **An empty `defaultValue` makes the field required.** A `material` or `float` field added that way reflects without a default, so every archetype has to give it (`WBP_Hud{BarFill := MI_Bar_Red{}, BarOpacity := 0.0}`); a field with a default can be left out. Which fields reflect with `= external {}`, and the `_entity` form: `asset-reflection.md` → Widget Blueprint Verse fields.
- **A field can't have the name of a widget** in the same blueprint: `AddVerseField` fails with "A variable named 'Glow' already exists on this Widget Blueprint or a parent class". Name the two apart (widget `Glow`, field `GlowOpacity`).
- **Reflecting a tool-created blueprint:** add the fields → `EditorAppToolset.OpenEditorForAsset {assetPath}` → compile the blueprint → save it (`AssetToolset.SaveAsset`) → `BuildAll`. Until the blueprint's editor has been opened once, compiling and saving don't make the fields reflect (the symptom: `asset-reflection.md` → Gotchas).
- **Unsaved field changes reflect at once.** Every `BuildAll` in that editor sees them, saved or not, so a half-finished field edit reaches builds that don't expect it. Save the blueprint before building against it.

## Bindings and conversions

`ListBindableWidgetProperties` lists the properties of a widget that accept a binding. `ListBindingConversionOptions` lists the ways to bind a field to one of them, with `bDirectlyCompatible: true` when no conversion is needed. `CreateViewBinding` makes the binding, and its `conversionName` selects a conversion.

| Field | Widget property | Conversion |
|---|---|---|
| `message` | `Text` of a `UEFN_TextBlock` | none |
| `float` | `RenderOpacity` | none |
| `material` | `Brush` of an `Image` | `MakeImageBrushFromSoftMaterial` (listed under Widget\|UEFN) |
| `bool` | `Visibility` | `Conv_BoolToSlateVisibility` |

- **An `Image` takes a material only through `Brush`.** Binding to `SetBrushFromMaterial` is refused: "not allowed for MVVM bindings in this project".
- **Size a material-bound image by layout.** The conversion's `ImageSize` argument is a 2D vector, which the tools cannot set. Let the image fill an `Overlay` slot, or wrap it in a `SizeBox`.
- **Materials are Verse-settable values.** Every scalar and vector parameter of a UI material reflects as a `var` on the material's class (`var Progress<public>:float`), and each material instance reflects as a class of its own (the shapes: `asset-reflection.md` → Reflection shapes by asset kind). Verse constructs an instance (`Bar := MI_Bar_Red{}`), passes it as the `material` field's value and keeps the handle; `set Bar.Progress = 0.5` on that handle compiles.
- **A `color` field is not an sRGB picker value.** A Verse `color` is ACES 2065-1 with linear components (`../apis/ui.md`), so build the field's value with `MakeColorFromSRGB` or `MakeColorFromHex`, or keep colors in the widget or in a material.

## View conditions: animations driven from Verse

A view condition (`AddViewCondition`) compares a source value, such as a Verse field, with a constant and calls a function of the widget when the comparison holds. `QueuePlayAnimation` and `QueueStopAnimation` are both accepted as the function. A condition was seen firing in a Launch Session with a viewmodel flag as its source (below); conditions on Verse fields were built and compiled in the 44.10 editor and not run in a session.

- **Link the animation argument.** A new condition calls its function with default arguments, so the `InAnimation` argument of `QueuePlayAnimation` or `QueueStopAnimation` still has to be linked to the animation. No tool links it. By hand: the link icon next to `InAnimation` in the View Bindings panel. Scripted (seen in the 44.10 editor):
  1. Read the condition's pins: `ObjectToolset.GetProperties(condition, ["savedPins"])`.
  2. Set the `InAnimation` pin's `path` to `{"paths":[{"bindingReference":{"memberName":"<AnimName>","memberGuid":"00000000-0000-0000-0000-000000000000","bSelfContext":true},"bindingKind":"Property"}],"source":"SelfContext","bDeprecatedSource":true}`. With `bDeprecatedSource` false the path is dropped as invalid. Literal pins take `defaultString` (`NumLoopsToPlay` `"0"` loops forever).
  3. Write the pins through the view object, because the condition itself is read-only: `ObjectToolset.SetProperties(<WBP>:MVVMWidgetBlueprintExtension_View_0.MVVMBlueprintView_0, {"conditions[i]": {"savedPins": [...]}})` (the shape of `values`: `editor-mcp.md` → Properties).
  4. `FixupMVVMData`, then compile. Without `FixupMVVMData` the next compile drops the link.
- **Conditions have no edge detection** (measured on a 44.10 Launch Session). A condition ran again on notifications that did not change its source value: on a quickbar slot widget, `IsFocused == 0 → QueuePlayAnimation(HighlightOut)` played `HighlightOut` on every unfocused slot at each hotbar switch.
- **One-shot effects: a counter.** Compare an `int` field with `> 0` and increment it from Verse (`set Hud.CoinGains += 1`), so that each play is a change of the field.
- **In/out pairs: a state `int` in which 0 means "never shown".** 1 = shown (the condition `== 1` plays the "in" animation), 2 = hidden (`== 2` plays the "out" animation). No condition holds for 0, the value of a widget that hasn't been shown yet.
- **Key "out" animations from the resting values** when the source can't be a state `int` (a viewmodel flag such as `IsFocused`). The "out" condition then also runs on widgets that were never "in", and an animation keyed from the active look back to rest flashes on every idle widget. Keyed at the resting values only, it changes nothing there, at the price of the fade on the widget that does leave the active state. The alternative is to drive the resting state with a binding.

## Clickable buttons

1. Add a `UIFrameworkCustomButtonWidget`.
2. Add a Verse field of type `event` without parameters.
3. `CreateViewEventBinding(eventPropertyPath='OnButtonClicked', destinationPropertyPath=<field>, eventContext=<button>)`.

How the field reflects, subscribing to it from Verse and the input mode the widget needs: `../apis/ui.md` → Widget blueprints.

## Animations from Python

`AddWidgetToAnimation` (a `UMGEditor` tool) binds a widget to a widget animation. Tracks and keys are then written with editor Python:

- **The binding:** `anim.get_bindings()` returns `MovieSceneBindingProxy` objects; find the widget's by `get_name()`.
- **Transform:** `add_track(unreal.MovieScene2DTransformTrack)` on the binding, then `set_property_name_and_path('RenderTransform', 'RenderTransform')` on the track. The channels are named `Translation.X`, `Translation.Y`, `Angle`, `Scale.X`, `Scale.Y`, `Shear.X`, `Shear.Y`. `SetTransformMask2D` limits a section to the channels that are keyed.
- **Opacity:** `unreal.MovieSceneFloatTrack` with the property `RenderOpacity`.
- **A parameter of a brush material:** `unreal.MovieSceneWidgetMaterialTrack` with `SetWidgetMaterialTrackBrushPropertyPath(['Brush'])`. Its section is a `MovieSceneParameterSection`: `add_scalar_parameter_key` creates the parameter's channel, `get_all_channels()` then returns that channel under the parameter's name, and `add_key(..., interpolation=AUTO)` on it writes the keys.
- **Time base:** the animations had a tick resolution of 60000 and a display rate of 20 fps.
- **Reading animations back:** `WidgetBlueprintEditorSubsystem.list_widget_animations(bp)` (each entry's `.animation`) and `get_widget_animation_bindings(anim)`. `WidgetBlueprint.animations` is protected in Python.

## Slicing art (frames, bars, panels)

- **Box brushes don't fit high-resolution art.** Box margins don't follow the size the image is drawn at: an `Image` with `draw_as=BOX` and 12% margins on an 843×256 texture drew 52 px end caps on a 56 px-tall bar, where 22 px was expected.
- **Use one `Image` per slice,** each showing its part of the same texture through the brush's UV region. 3-slice: a horizontal `StackBox` whose middle slot is `SlateChildSize(FILL)`. 9-slice: a `GridPanel` whose rows and columns have fill 0 / 1 / 0.
- **Set the UV region through the brush's text form.** Python doesn't expose it: `get_editor_property('uv_region')` fails, and `unreal.Box2D(..., is_valid=True)` isn't accepted. Instead take `t = brush.export_text()`, replace `UVRegion=(Min=(X=..,Y=..),Max=(X=..,Y=..),bIsValid=True)` in it, call `brush.import_text(t)` and set the brush back on the `Image`. The region reads back with `bIsValid=True`.

## UI materials and font materials

- **Widget opacity already reaches a UI material.** An additive User Interface material that emits 0.6 grey drew 0.6 at `RenderOpacity` 1 and 0.18 at `RenderOpacity` 0.3, and also 0.18 with `ColorAndOpacity.A` at 0.3. A translucent one behaved the same. Don't multiply by `VertexColor.A` in the material as well, or every fade is applied twice.
- **Font material:** set the text block's `Font.FontMaterial` to a translucent User Interface material with Emissive = gradient × `VertexColor.RGB` and Opacity = `VertexColor.A`. The glyph shapes and the outline stay intact, and `TexCoord0` runs from 0 to 1 across the whole text, so vertical gradients and shine sweeps work. Make the text color white and let the material color it.

## Previews

`ExportWidgetPreviewToPNG` renders the designer view of a blueprint to a PNG. It draws `Collapsed` widgets too: to leave a branch out of a preview, set its `RenderOpacity` to 0.
