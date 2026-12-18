# Modules, access, attributes, localization

How code is split into modules and named by path, who may use a definition, the `@` attributes creators can apply, and `<localizes>` messages. Reserved UEFN folders and asset-folder modules: `../uefn/toolchain.md`. The no-shadowing rule: `mutability.md`. Class specifiers and overriding itself: `classes.md`. What a published definition may change later: `persistence-evolution.md`.

## Mental model

**Every definition has one path.** A project's code sits under one root path, `/<owner>/<Project>` (the compiler prints it in diagnostics). Each folder below the root is a module, each module is a path segment, and a definition's path is its chain of enclosing modules and types: `/<owner>/<Project>/Combat/Rules/damage_kind`. Modules exist only at compile time, as namespaces. They are not values, have no type and run no code, which is why a module body holds definitions only.

**Seeing a name and being allowed to use it are separate checks.** *Scope* decides which bare names a file may write: those of its own module (every file of the folder), of every enclosing module, and of the modules its own `using` lines add. `using` is per file and is never forwarded. A qualifier `(Scope:)Name` imports nothing: it picks one candidate among names already in scope. Because Verse forbids shadowing, every name a `using` adds is also a name you can no longer define (`mutability.md`), so import narrowly.

*Access* decides whether you may use a definition you can name. An access level is a set of places: `<public>` everywhere, `<internal>` (the default) the enclosing module and everything inside it, `<protected>` the class and its subclasses, `<private>` the class alone, `<scoped{M}>` the defining module plus the listed ones. Reaching `A.B.C` needs access at every step, so a `<public>` member of an internal module is effectively internal. One consistency rule follows: nothing may be more accessible than what its users must also name, so a definition cannot out-reach the types in its signature, and a constructor cannot out-reach the fields it requires. Almost every 3593 is either "you may not use this" or "you exposed something less accessible".

Unlike C++ or C#, the default is not `private`, and "internal" means a module subtree, not a whole program: a nested folder is internal to its *parent folder* until declared `<public>`.

**Specifiers `<…>` are checked language contract; attributes `@…` are metadata** for tools such as the UEFN editor. Attribute classes come from Epic: creators apply them and cannot define them.

**A `message` is not a string.** It is a localization key with default text and typed arguments, produced only by a `<localizes>` definition so the text can be extracted and translated. Hence the literal-only initializer, the parameter-only interpolation, and the absence of any `string` to `message` conversion.

## Core forms

Declaring the module tree, in a file at the project root (conventionally `modules.verse`); the folders `Combat/` and `Combat/Rules/` exist on disk:

```verse
# Folders are modules already. This file widens their access and adds a code-only module.
Combat<public> := module:
    Rules<public> := module{}

Tuning := module:
    MaxLevel<public>:int = 50
    ClampLevel<public>(Level:int):int = if (Level > MaxLevel) then MaxLevel else Level
```

A file in `Combat/Rules/`; its definitions live at `/<owner>/<Project>/Combat/Rules`:

```verse
damage_kind<public> := enum:
    Fire
    Ice

FriendlyFire<public>:logic = false
```

Importing, in a file of another folder:

```verse
using { /Verse.org/Simulation }    # absolute path
using { Combat }                   # a module visible from this file, by name
using { Rules }                    # found through the line above: order matters
using { Tuning }

ShownLevel(Level:int):int = ClampLevel(Level)
DefaultKind():damage_kind = damage_kind.Fire
```

Qualifiers and a module alias:

```verse
using { /Verse.org/SpatialMath }
using { /UnrealEngine.com/Temporary/SpatialMath }
using { Tuning }

LUF := import(/Verse.org/SpatialMath)

# Both SpatialMath modules export vector3, so every use is qualified.
Origin():(LUF:)vector3 = (LUF:)vector3{}
LegacyOrigin():(/UnrealEngine.com/Temporary/SpatialMath:)vector3 =
    (/UnrealEngine.com/Temporary/SpatialMath:)vector3{}

unit := class:
    Describe():string = "unit"
hero := class(unit):
    Describe<override>():string = "hero, " + (super:)Describe()

# Tuning exports MaxLevel; (local:) lets a parameter carry the same name.
Raise((local:)MaxLevel:int):int = (local:)MaxLevel + (Tuning:)MaxLevel
```

Local `using`: an object's members become bare names for the rest of the block:

```verse
audio_settings := class:
    var Volume:float = 1.0
    var Muted:logic = false
    Label:string = "Master"

ResetAudio(Settings:audio_settings):string =
    using { Settings }
    set Volume = 1.0        # Settings.Volume
    set Muted = false
    Label                   # Settings.Label
```

Access levels, the read/write split and the factory idiom:

```verse
Combat<public> := module:
    fighter<public> := class<internal>:          # public type, module-only constructor
        Name<public>:string
        Seed:int                                 # internal, the default
        var<private> Health<public>:int = 100    # read anywhere, written only by fighter
        var<protected> Armor<public>:int = 0     # subclasses may write too
        Hit<public>(Amount:int):void =
            set Health = Health - Amount
        Roll<private>():int = Seed

    MakeFighter<public>(Name:string):fighter = fighter{Name := Name, Seed := 7}

Arena := module:
    Duel():int =
        Champion := Combat.MakeFighter("Ada")
        Champion.Hit(30)
        Champion.Health
```

`<scoped{…}>`: a grant to named modules only:

```verse
Inventory<public> := module:
    item<public> := class<scoped{Crafting}>:     # constructed only by Inventory and Crafting
        Id<public>:int = 0
        var<scoped{Crafting}> Durability<public>:int = 100

Crafting<public> := module:
    Craft(Id:int):Inventory.item = Inventory.item{Id := Id}
    Repair(Item:Inventory.item):void = set Item.Durability = 100
```

The `@editable` family; tooltips and categories are messages:

```verse
using { /Verse.org/Simulation }

TipSpeed<localizes>:message = "Units per second"
CatMovement<localizes>:message = "Movement"

patrol_settings := class:
    @editable
    Enabled:logic = true
    @editable{ToolTip := TipSpeed, Categories := array{CatMovement}}
    var Speed:float = 300.0
    @editable_number(int){MinValue := option{1}, MaxValue := option{10}}
    Laps:int = 3
    @editable_slider(float){MinValue := option{0.0}, MaxValue := option{1.0}, SliderDelta := option{0.05}}
    Aggression:float = 0.5
    @editable_text_box{MultiLine := true, MaxLength := 200}
    Notes:string = ""
    @editable_container{AllowReordering := true}
    Waypoints:[]int = array{}
```

Localized messages: a static message per string, a parameterized template, an overridable class member, and a `message`-typed API:

```verse
MsgReady<localizes>:message = "Ready"
MsgSeparator<localizes>:message = " | "
MsgScore<localizes>(Name:string, Score:int):message = "{Name} scored {Score}"
MsgLives<localizes>(?Lives:int = 3):message = "{Lives} lives left"

objective := class<abstract>:
    Title<localizes>:message
collect_objective := class(objective):
    Title<localizes><override>:message = "Collect the coins"

SetBanner(Text:message):void = {}    # stands for a widget call

Announce(Name:string, Score:int):void =
    SetBanner(MsgScore(Name, Score))
    SetBanner(Join(array{MsgReady, MsgLives(?Lives := 1)}, MsgSeparator))

Preview():string = Localize(MsgReady)
```

## Rules and edge cases

### Modules and files

- A folder is a module: its `.verse` files share one scope and need no `using` between them. Files of other types are not compiled, and a file's name matters only for processing order.
- The folder name is the module name, so it must be an identifier (an ASCII letter or `_`, then letters, digits or `_`).
- `Name := module:` (or `module{}`) defines a module in code, at module scope only (inside a class: 3502). A code module with a folder's name and parent *is* that folder's module; this is how a `modules.verse` sets folder access. The body may be empty: `module{}`, or a `module:` line with nothing indented under it.
- A module may be defined in code once: a second definition is 3532 ("Duplicate explicit module definition").
- A folder with no code definition is `<internal>` to its parent. Top-level folders are thus usable project-wide, but `Combat/Rules` is hidden outside `Combat` (3593, "Invalid access of internal module … Consider setting the module's access specifier to <public>") until `Rules<public> := module{}` is declared inside `Combat`.
- A module body holds definitions only: typed data with a value, functions, classes, interfaces, structs, enums, type aliases, nested modules, `using`. An expression is 3560, a call 3585, `X := 1` 3547 (no inference), `X:int` without a value 3601, a `var` that is not a `weak_map` 3502 (`persistence-evolution.md`).
- A module-scope data initializer is effect-free: literals, operators, containers, `<computes>` constructors. Calling your own function is 3582.
- That initializer may read data defined earlier in the same file or in a different module. Data defined later in the file, or in another file of the same module, is 3502.
- Processing order: a folder's files in case-insensitive path order (digits and `_` before letters), then its subfolders in the same order; within a file, top to bottom. Functions and ordinary types may be used before their definition. The data rule above depends only on the position inside one file.
- On 44.10 a parametric type or a type alias used in a type position ahead of its definition in that order is 3502 ("Can't access a function from a preceding type." / "Can't access a type alias from a preceding expression."). Define the type earlier: higher in the file, in a file that sorts first, or in a parent folder (`types.md`).
- Modules are not values: `X := Combat`, a parameter `M:Combat` and a tuple of modules are 3502.
- A module cannot share its name with another definition visible there, including its parent module (3532).
- A module's name is itself in scope, with no `using`, throughout its parent module and everything nested there. A new folder can therefore break existing fields, parameters and locals of the same name (`mutability.md` → Shadowing: what collides).

### `using`

- Three path forms: absolute (`using { /Verse.org/Simulation }`), a module name visible at that point (`using { Combat }`), a dotted chain (`using { Combat.Rules }`). There are no relative paths: `../X` is 3101, `A/B` is 3502.
- Exactly one path per `using`, in every block form (`using { X }`, `using. X`, `using:` plus an indented line). Two paths are 3544.
- A file-level `using` covers the whole file, nested module bodies included, wherever it is written. Inside a `module:` body it covers that body only. Other files of the folder do not inherit it (3506).
- Not transitive: importing `B` does not import what `B` imports, and importing `A.B` does not import `A`.
- `using` lines resolve in order: `using { Rules }` works only after `using { Combat }` (3506 otherwise).
- Importing a module also brings the names of its public submodules into scope, where they can collide like any other name.
- Members of enclosing modules are visible without `using`; members of a child module are not (3506): write `Child.Name` or `using { Child }`. `/Verse.org/Verse` is always in scope.
- Errors: unknown absolute path 3587, unknown name 3506, not a module 3614, an inaccessible module anywhere on the path 3593, inside a class body 3537.

### Paths and qualifiers

- `Module.Name` and `Outer.Inner.Name` reach an accessible definition without `using`, provided the first module name is itself visible.
- In `(Q:)Name`, `Q` is a module name, a module alias, an absolute path, a class or interface name (for its members), `super` or `local`. `module` is not a qualifier (3502).
- A qualifier selects, it does not import: `(/Verse.org/Simulation:)agent` without the matching `using` is 3506.
- `(Tuning:)MaxLevel` without `using { Tuning }` is 3506 "Unknown identifier … Did you mean Tuning.MaxLevel": the dotted form `Tuning.MaxLevel` needs no `using`.
- Ambiguity is reported where the name is used: a name exported by two imports is 3588 for data and types, 3518 for a call both functions accept. Importing both without using the name is fine.
- Defining a name that an import already makes visible is 3532; inaccessible names do not count. Rename, or define it qualified (`(my_module:)Power:int = 7`) and qualify every use: a bare use is still 3588 (`mutability.md`).
- `(super:)Method()` calls the overridden implementation; `(base_class:)Member` names an inherited member by the class that defined it.
- `(local:)` is allowed only on parameters and function-local definitions (elsewhere 3612). It marks a local that may share a name with a visible outer definition; ambiguous uses are written `(local:)Name`.

### `import` aliases

- `Alias := import(/Absolute/Path)` names a module. The argument must be an absolute path (a bare name: 3509) and the definition must sit at module scope (in a function: 3502).
- An alias is a module-scope definition: every file of the module sees it, and it may be `<public>`.
- Use it as `Alias.Name`, in `using { Alias }`, or as a qualifier `(Alias:)Name`; the qualifier form still needs the module imported.
- Like the module it names, an alias is not a value (3502).

### Local `using { Object }`

- In a function body, `using { X }`, where `X` is a parameter or a non-`var` local holding a class or struct value, makes `X`'s members bare names for the rest of that block and its nested blocks, `set Member = …` included.
- Nothing is in scope before the `using` line or after its block (3506), and each member's access still applies (3593).
- Rejected contexts (3669): a `var` local, a member expression `A.B`, a constructor expression, a module.
- Also rejected: the same object twice (3666); inside a method, an object of that method's own class or a subclass (3667); an object whose class is a superclass of one already in use (3668; the opposite order is fine).
- A member name that also matches a member of another `using` object, a parameter or a member of `Self` is ambiguous: 3588 for data, 3518 for calls. Write `X.Member`.

### Access levels

- `<public>`: anywhere. `<internal>` (the default): the enclosing module and its nested modules. An unmarked module-level function or constant is therefore 3593 from any other module, the parent module included.
- `<protected>` and `<private>` exist only on class and interface members (at module scope: 3594). Protected: the class and its subclasses in any module, on any instance. Private: the declaring class only, on any instance; not subclasses, not functions of the same module, not extension methods.
- Struct fields are always public; any other level on a struct field is 3594.
- The specifier goes on the name (`Name<public>`), one per definition: two different levels are 3543, the same one twice 3642.
- No access specifiers on locals (3661; `var<…>` on a local 3641) or parameters (3596), as a prefix `@public`, or in effect position `F()<public>` (both 3596).
- An archetype `c{Field := V}` needs access to each field it names: a private or protected field from outside is 3593.
- `<epic_internal>` means Epic's own paths only; any creator reference to such a definition is 3593. `t<public> := class<epic_internal>` in a digest is a type you can hold and call but neither construct nor subclass.

### `var` read and write access

- `var<W> Name<R>:t`: `R` governs reading, `W` governs `set`. Without `<W>`, write access equals read access.
- A denied write is 3509 ("This assignment expects a value of type false …"); a denied read is 3593.
- `var<private>` cannot be set by subclasses; `var<protected>` can.
- Construction is not a write: `c{Field := V}` needs only read access to `Field`.
- Nothing checks that `W` is narrower than `R`: `var<public> X<private>` compiles, and the wider write is unusable.
- The split also works on a module-scope `var`: `var<internal> Scores<public>:weak_map(session, int) = map{}`. There, as for any module-scope definition, `<private>` and `<protected>` are 3594, on the name or on `var`.

### Constructors

- `class<L>` or `struct<L>` sets who may construct: the archetype expression and, for classes, subclassing. The default is the type's own access. `<public>`, `<internal>` and `<scoped{…}>` are allowed on both; `class<protected>` lets only subclasses construct; `<private>` and `struct<protected>` are 3594.
- Every field without a default must be at least as accessible as the constructor: 3593 ("Data member 'Hp' … which is less accessible than the constructor"). `unit<public> := class` with a bare `Hp:int` fails: make the field `<public>`, give it a default, or narrow the constructor. Interface fields follow the same rule.
- Factory idiom: `t<public> := class<internal>` plus a public `MakeT(…)`. Outside the module, `t{}` and `class(t)` are 3593 ("Invalid access of internal class constructor").

### What a definition may expose

- A definition may not be more accessible than any type in its signature: field type, parameter and result types, alias target, data type. 3593: "Definition … is accessible universally, but depends on …, which is only accessible from subpaths of …".
- The rule covers `<protected>` members of a public class, since subclasses anywhere use them. It does not cover private and internal members, function bodies or the superclass list.
- Access is judged along the whole path, so a `<public>` class inside an internal module counts as internal and may mention internal types.
- Typical trigger: a public field or function in a public module mentions a type from an undeclared (internal) folder module. Declare that folder `<public>`.

### Overrides

- An override takes its access from the member it overrides. Writing any access specifier on it, even the same one, is 3650; so is `var<…>` on an overriding `var` field.
- A member you cannot access cannot be overridden (3593, "cannot override an inaccessible parent definition"): private members, internal members of a class in another module, `<epic_internal>` members. Its name cannot be reused for a new member either (3532).
- An internal method of a public interface therefore cannot be implemented in another module: make interface members `<public>` or `<scoped{…}>`.

### `<scoped{…}>`

- `<scoped{A, B}>` grants the defining module plus modules `A` and `B` (names or absolute paths) and everything inside them. The parent of the defining module is not included.
- It applies to module-scope definitions (modules included), class members, `var<scoped{A}>` and constructors (`class<scoped{A}>`); not to struct fields (3594).
- A scope can be named, at module scope only (in a class: 3502): `crafters := scoped{Crafting, Shop}`, then `MakeItem<crafters>(…)`.
- The grant covers only the definition that carries it: members keep their own access, and every module on the path must still be accessible.
- Entries must be modules (3614), at least one (3544); an unknown name is 3506. The exposure rule applies: a public function returning a scoped type is 3593.

### Attributes

- Write `@attr` on the line before the definition, or on the same line before it; several stack. Options use archetype syntax, `@attr{Field := Value}`. `@attr; Def` is a parse error (3100) and `Name<editable>` is 3596.
- The creator-usable family lives in `/Verse.org/Simulation` (without the `using`: 3506) and applies to class and struct fields, `var` or not; on a method it is 3596. All members take `ToolTip:message` and `Categories:[]message`, plus:

| Attribute | Further options |
|---|---|
| `@editable` | none |
| `@editable_number(t)` | `MinValue`, `MaxValue`, `SpinBoxDelta`: `?t` |
| `@editable_slider(t)` | `MinValue`, `MaxValue`, `SliderDelta`, `SliderExponent`: `?t`; `MouseLinearDeltaSensitivity`, `MouseShiftMovePixelPerDelta`: `float` |
| `@editable_text_box` | `MultiLine:logic`, `MaxLength:int` |
| `@editable_vector_number(t)` | `ShowPreserveRatio`, `ShowNormalize`: `logic`; `MinComponentValue`, `MaxComponentValue`, `SpinBoxDelta`: `?t` |
| `@editable_vector_slider(t)` | as vector number with `SliderDelta` in place of `SpinBoxDelta`, plus `SliderExponent:?t` and the two mouse `float`s |
| `@editable_container` | `AllowReordering:logic` |

- `t` is `int` or `float`, matching the field (the component type for vectors). The parametric forms need both the type argument and braces, `@editable_number(int){}`: without braces 3553, without the type 3605.
- Option values are `option{…}` of the same numeric type: `MinValue := option{1}` on a `float` attribute, or a bare `MaxValue := 10`, is 3509. An unknown option name is 3506.
- `ToolTip` and `Categories` take parameterless `<localizes>` messages. A string is 3509; a call, including a `<localizes>` function, is 9005 ("Unsupported attribute value expression: invocation") plus 3512.
- Not every type is editable: `char`, `any`, `type` and type parameters are 3604. A class-typed editable field whose class has a non-editable field with no default is 3600.
- Epic-only attributes cannot be applied by creators. `@deprecated` and `@experimental` are 3593. `@available`, `@doc` and `@import_as` are unknown names (3506) unless the file has `using { /Verse.org/Native }`, and 3593 even then.
- In digests they annotate the API: `@available{MinUploadedAtFNVersion := N}` hides a definition from older projects (3506, "… only available at Fortnite version …"), using `@experimental` API warns 2304 and blocks publishing, using `@deprecated` API warns 2009.
- Creators cannot define attribute classes: inheriting from `attribute` or from an Epic attribute class is 3593 or 3552.
- Individual APIs publish further attributes, such as `@ai_description("…")` (`../apis/conversations.md`).

### Localization

- Two forms: `Name<localizes>:message = "text"` and `Name<localizes>(Params):message = "text {Param}"`. The `:message` type is required (3639) and the initializer is exactly one string literal (3638).
- There is no markup syntax for messages: a markup expression such as `<b;Text>` in place of the literal is also 3638, and tags typed inside the literal are ordinary characters, passed through unchanged.
- Allowed at module scope and as a class or interface member; a member may be abstract and is overridden with `<localizes><override>`. Not allowed on a local (3651).
- Parameter types: `string`, `int`, `float`, `message` and `agent` (with its subtypes). `logic`, options, arrays and classes are 3509. Named, defaulted and tuple parameters work.
- Interpolation accepts a parameter name only, optionally surrounded by spaces; a parameter may repeat or go unused. An expression, a member access or a qualified name is 3652. A name that is not a parameter compiles and is displayed literally, braces included.
- `{0u004d}` inserts a code point. `\{` and `\}` give literal braces, but `\{Param\}` around a real parameter name is still substituted when displayed.
- Numbers are formatted for the player's locale when displayed. In English an `int` is grouped (`1,200`); a `float` is grouped and rounded to at most three fraction digits (`3.14159` displays `3.142`, `0.00012` displays `0`, `2.0` displays `2`). For exact digits build a `string` and pass that.
- A parameterless message is a constant, usable anywhere: `<computes>` code, failure contexts, field defaults.
- A `<localizes>` *function* always has the default effects, and effect specifiers written on it are ignored. Calling it from `<computes>` or `<transacts>` code or in a failure context is 3512, and in a field default 3582. Build the message in unannotated code outside the failure context and pass it in (`effects.md`).
- `Localize(Msg)<reads>:string` renders a message; `Join(Messages, Separator)<transacts>:message` concatenates. A `message` is not comparable, cannot be string-interpolated (both 3509) and cannot be constructed as `message{}` (3593). To compare two messages, compare their text: `Localize(A) = Localize(B)`.
- Style: every static player-facing string is its own `<localizes>` message, at module scope unless a class needs to override it.
- Style: variable text is one parameterized template holding the whole sentence. Fragments glued together with `Join` or string concatenation cannot be reordered by translators.
- Style: never write a generic passthrough such as `ToMessage<localizes>(S:string):message = "{S}"`. It compiles, but the localization data then holds only `{S}` and the real strings are invisible to translation.
- Style: functions and fields that feed widgets take `message`, not `string`. A `string` enters a message only as a template argument (player names, numbers you formatted).

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `using { ../Ui }` | 3101: no relative paths | `using { Ui }` or the absolute path |
| `using { Combat, Magic }` | 3544: one path per `using` | two `using` lines |
| `(/Verse.org/Simulation:)agent` with no `using` | 3506: a qualifier does not import | add `using { /Verse.org/Simulation }` |
| `Power:int = 7` while an import exports `Power` | 3532 at your definition | rename, or `(my_module:)Power` everywhere |
| `Limit<private>:int = 3` at module scope | 3594: private and protected are for class members | leave it `<internal>` |
| `unit<public> := class` with `Hp:int` | 3593: field less accessible than the constructor | `Hp<public>:int`, a default, or `class<internal>` and a factory |
| `MakeUnit<public>():unit`, `unit` internal | 3593: "accessible universally, but depends on" | make `unit` public or the function internal |
| a type in `Combat/Rules/` used from `Ui/` | 3593: "Invalid access of internal module" | `Rules<public> := module{}` inside `Combat` |
| `Describe<override><public>()` | 3650: overrides inherit access | `Describe<override>()` |
| `set Champion.Health = 0` on `var<private>` | 3509: no write access | call a method of the class |
| `Title:message = "Hi"`, `SetBanner("Hi")` | 3509: no `string` to `message` conversion | a `<localizes>` message |
| `"Next: {N + 1}"` in a `<localizes>` text | 3652 | compute in the caller, pass a parameter |
| `F()<transacts>:message = MsgScore(…)` | 3512: `<localizes>` functions have default effects | build the message in unannotated code |
| `@editable{Categories := array{"Combat"}}` | 3509 (a call: 9005) | `CatCombat<localizes>:message = "Combat"`, `array{CatCombat}` |

## Not available to creators

- `<epic_internal>` on your own definitions (3593).
- Field accessors `<getter(…)>` / `<setter(…)>` (3593).
- Applying `@deprecated` or `@experimental` (3593), or `@available`, `@doc` or `@import_as` (3506 without `using { /Verse.org/Native }`, 3593 with it), and defining attribute classes (3593).
