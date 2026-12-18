# Containers

Arrays, maps, tuples, options, `weak_map` and generators: construction, access, iteration, methods, updates through `set`, equality, the typing of literals and variance. Failure contexts are in `failure.md`; `var`/`set` and value semantics in `mutability.md`; `for` and `first` in `control-flow.md`; strings (arrays of `char`) in `primitives.md`; persistent `weak_map`s in `persistence-evolution.md`; joins and variance in full in `types.md`.

## Mental model

- **Containers are immutable values.** No method changes an array or map in place: every "modifying" method returns a new container. Change over time comes from a `var` that holds the container and from `set`, which replaces the variable's value or one part of it. So two variables never share an array, and a function cannot edit its caller's map (`mutability.md`).
- **A missing element is failure, not `null` and not an exception.** Indexing an array, looking up a key and unwrapping an option may have no answer, so each is a failable expression and must sit in a failure context. The usual shape is to test and bind in one step: `if (X := Items[I]):`.
- **Brackets tell you whether access can fail.** `A[I]` and `M[K]` can, so they use `[]`. A tuple's size is part of its type and its index is a literal, so `T(0)` is checked at compile time, cannot fail, and uses `()`.
- **An option is a container of zero or one value**, and `false` is the empty one. `option{…}` turns a failable expression into a stored value; `?` turns the value back into success or failure.
- **Equality is structural and ordered.** Two containers are equal when they hold equal elements in the same order. Maps remember insertion order, and that order is part of their value.
- **A literal is typed from its elements, not from where it is going.** `array{…}` and `map{…}` take the join of their element types. When elements share no useful supertype the result is `[]comparable` or `[]any`, and the annotation on the left does not rescue it.
- **`for` is the one consumer.** Arrays and maps are indexed, sliced and iterated; a generator can only be iterated; a `weak_map` cannot even be iterated: it answers one key at a time.

## Core forms

Reading an array: indexing binds in a condition, `for` visits elements in index order and returns the array of its body values:

```verse
Loadout:[]string = array{"Pickaxe", "Rifle", "Medkit"}

FirstItem(Items:[]string):string =
    if (Item := Items[0]):
        Item
    else:
        "Empty"

NameLengths(Items:[]string):[]int =
    for (Item : Items):
        Item.Length

LongNameIndices(Items:[]string):[]int =
    for (Index -> Item : Items, Item.Length > 5):
        Index
```

Changing an array held in a `var`: append by concatenation, replace an element through its index, rebuild with a method:

```verse
inventory := class:
    var Slots:[]string = array{}

    Add(Item:string):void =
        set Slots += array{Item}

    Replace(Index:int, Item:string)<decides><transacts>:void =
        set Slots[Index] = Item                         # fails when Index is out of range

    Drop(Item:string)<decides><transacts>:void =
        Remaining := Slots.RemoveFirstElement[Item]     # methods return a new array
        set Slots = Remaining

    Has(Item:string)<decides><reads>:void =
        Slots.Find[Item]
```

A map in a `var`: insert or overwrite, update-or-create, lookup with a default, ordered iteration, removal by rebuilding:

```verse
scoreboard := class:
    var Scores:[string]int = map{}

    Record(Name:string, Points:int):void =
        if (set Scores[Name] = Points) {}

    AddPoints(Name:string, Points:int):void =
        if (set Scores[Name] += Points) {} else if (set Scores[Name] = Points) {}

    PointsOf(Name:string):int =
        Scores[Name] or 0

    Leaders(Threshold:int):[]string =
        for (Name -> Points : Scores, Points >= Threshold):
            Name

    Remove(Gone:string):void =
        var Kept:[string]int = map{}
        for (Name -> Points : Scores, Name <> Gone):
            if (set Kept[Name] = Points) {}
        set Scores = Kept
```

Tuples: several results from one function, literal indices, and spreading over a parameter list:

```verse
MinMax(A:int, B:int):tuple(int, int) =
    if (A < B) then (A, B) else (B, A)

Spread(A:int, B:int):int =
    Range := MinMax(A, B)
    Range(1) - Range(0)

Distance(X:int, Y:int):int = Abs(X) + Abs(Y)
Cell:tuple(int, int) = (3, -4)
FromOrigin():int = Distance(Cell)       # the tuple fills both parameters
```

Options: an empty or filled field, unwrap with a default, unwrap-and-bind, and wrapping a failable expression:

```verse
weapon := class:
    Damage:int = 10

fighter := class:
    var Equipped:?weapon = false          # `false` is the empty option

    Equip(W:weapon):void =
        set Equipped = option{W}

    Unequip():void =
        set Equipped = false

    Power():int =
        Equipped?.Damage or 1

    Stronger(Other:fighter)<decides><reads>:weapon =
        Mine := Equipped?
        Theirs := Other.Equipped?
        if (Mine.Damage >= Theirs.Damage) then Mine else Theirs

FirstScore(Scores:[]int):?int =
    option{Scores[0]}
```

A `weak_map` is read and written one key at a time; a generator is consumed by `for`:

```verse
visit_log := class:
    var Visits:weak_map(string, int) = map{}

    Count(Name:string):int =
        Visits[Name] or 0

    Visit(Name:string):void =
        Next := Count(Name) + 1
        if (set Visits[Name] = Next) {}

Collect(Gen:generator(t) where t:type):[]t =
    for (Item : Gen):
        Item
```

## Rules and edge cases

A type mismatch is 3509 at an initializer or argument and 3510 at a function result; the bullets cite one of the two.

### Arrays: construction and element type

- The type is `[]t`, the literal `array{A, B, C}` or `array:` with one element per line; nest as `[][]int`. Other spellings fail: `[1, 2, 3]` is 3100, `array(1, 2, 3)` and `array(int)` are 3502, a trailing comma (`array{1, 2,}`) is 3100.
- Separate elements with commas. `array{1; 2}` also has two elements, but mixing changes the result: `array{1, 2; 3}` is not a three-element `[]int`.
- `array{}` takes its element type from the expected type. With none it is still usable: `array{} + array{1}` works.
- An untyped literal has the join of its element types:
  - subclasses of one class give that class; classes sharing exactly one interface give the interface;
  - classes sharing two interfaces, or sharing a superclass plus an interface that the superclass does not implement, give `[]any`;
  - `int` with `float`, or any other mix of comparable types, gives `[]comparable`; `int` with `rational` gives `[]rational`;
  - anything mixed with a non-comparable type gives `[]any`.
- The expected type does not change this: `Xs:[]float = array{1.0, 2}` is 3509, and so is `Ws:[]walker = array{NpcA, NpcB}` when the join is `[]any`. Give the elements the type instead: bind them as `walker` first, or write `array{walker(NpcA), walker(NpcB)}`.
- A bare `false` among options counts as `logic`: untyped `array{option{1}, false}` is `[]comparable`, and `Xs[0]?` on it is 3509. Annotate: `Xs:[]?int = array{option{1}, false}`.
- A tuple converts to an array when every element fits the element type: `Xs:[]int = (1, 2, 3)`. An array never converts to a tuple (3509).
- `false` is accepted as an empty array: `Xs:[]int = false`.

### Arrays: access, slices, iteration

- `A[I]` is failable: it fails for `I < 0` and `I >= A.Length`. Outside a failure context it is 3512, also in a `for` body. The index is an `int` (a `float` is 3509).
- `A.Length` is a field, written without parentheses (`A.Length()` is 3509). There is no `Count`, `Num` or `IsEmpty` (3506); test emptiness with `A.Length = 0`.
- `A[I] or Default` gives a fallback value.
- `for (X : A)` visits elements in index order; `for (I -> X : A)` also binds the index. To walk indices: `for (I := 0..A.Length - 1, X := A[I])`.
- `A.Slice[Start, Stop]` returns elements `Start` to `Stop - 1` and fails unless `0 <= Start <= Stop <= A.Length`; `A.Slice[Start]` runs to the end; `A.Slice[N, N]` is the empty array.
- `A?` is 3509: `?` works on options and `logic` only.

### Array methods

Every method returns a new array; none changes its receiver. `[]` marks the failable ones.

| Call | Result | Fails when |
|---|---|---|
| `A.Find[X]` | index of the first element equal to `X` | no element equals `X` |
| `A.Last[]`, `A.Last[N]` | last element; `N`-th from the end (`Last[0]` is the last) | empty array; `N < 0` or `N >= A.Length` |
| `A.Slice[Start, Stop]`, `A.Slice[Start]` | sub-array | see above |
| `A.Insert[I, Elems]` | `Elems` (an array) inserted before index `I` | `I < 0` or `I > A.Length` |
| `A.RemoveElement[I]` | without the element at `I` | `I` out of range |
| `A.Remove[Start, Stop]` | without elements `Start` to `Stop - 1` | unless `0 <= Start <= Stop <= A.Length` |
| `A.RemoveFirstElement[X]` | without the first `X` | no element equals `X` |
| `A.RemoveAllElements(X)` | without every `X` | never |
| `A.ReplaceElement[I, X]` | element at `I` replaced | `I` out of range |
| `A.ReplaceFirstElement[Old, New]` | first `Old` replaced | no element equals `Old` |
| `A.ReplaceAllElements(Old, New)` | every `Old` replaced | never |
| `A.ReplaceAll(Pattern, Replacement)` | every run equal to the array `Pattern` replaced by the array `Replacement` | never |
| `A + B`, `Concatenate(A, B, C)` | concatenation | never |

- All are `<computes>` (plus `<decides>` where failable) except `ReplaceAll`, which is `<transacts>`: calling it from a `<computes>` function is 3512.
- The wrong bracket is 3511: `A.Find(X)`, `A.RemoveAllElements[X]`.
- `Find`, `RemoveFirstElement`, `RemoveAllElements`, `ReplaceFirstElement`, `ReplaceAllElements` and `ReplaceAll` compare elements, so the element type must be `comparable` (3509 otherwise).
- `Insert` takes an array, not an element: `A.Insert[1, X]` is 3509. `Remove` takes a range: `A.Remove[I]` is 3509; one index is `RemoveElement[I]`.
- There is no `Add`, `Push`, `Append`, `Contains`, `Reverse` or sort on arrays. Membership is `A.Find[X]`. `Shuffle` and `SortBy` are library functions: `verse-org.md`, `../apis/engine.md`.

### Updating arrays

- Updates need a `var`; `set` on a parameter or plain binding is 3509 (`mutability.md`).
- `set A[I] = V` replaces one element. It fails when `I` is out of range, so it needs a failure context (3512 otherwise), and it cannot grow the array.
- Compound forms work on elements: `set A[I] += 1`.
- Append with `set A += array{V}`, or several with `set A += (V1, V2)`. `set A += V` and `A + V` are 3509.
- An append returns a new array, so appending in a loop copies the growing array on every pass; on a hot path let a `for` produce the array (`../performance.md`).
- Nested arrays update through a path: `set Grid[Row][Col] = V`, failing if either index is out of range.
- A failable expression on the right of `set` is 3502 (`set A = A.Slice[1]`): bind the result first, then `set`.

### Maps: construction and keys

- The type is `[k]v`, the literal `map{K1 => V1, K2 => V2}` or `map:` with one pair per line; `map{}` is empty. `map{"a": 1}` is 3509, `map(string, int)` is 3502, and `false` is not an empty map (`M:[string]int = false` is 3509).
- The key type must be `comparable`. Usable keys: `int`, `float`, `rational`, `logic`, `char`, `char32`, `string`, enums, `<unique>` classes, options and tuples of these, structs whose fields are all comparable, and `comparable` itself.
- Not usable as keys: arrays other than `string`, maps, and tuples containing them (3502, "not yet implemented"); classes without `<unique>`, interfaces, `any`, `type`, structs with a non-comparable field (3509).
- The value type is unrestricted. Key and value types of a literal are joins, as for arrays.
- Duplicate keys in a literal: the last pair wins, and the key sits where its last occurrence is. `map{0 => "a", 1 => "b", 0 => "c"}` equals `map{1 => "b", 0 => "c"}`.
- A failable value expression makes the literal failable (3512 outside a failure context). A failable key expression is 3502: bind the key first.
- Float keys follow float equality: `0.0` and `-0.0` are one key, and `NaN` is a usable key.

### Maps: access, iteration, order

- `M[K]` is a failable lookup (3512 outside a failure context); `M[K] or Default` gives a fallback. A tuple key may be written `M[X, Y]`.
- `M.Length` is the number of pairs. There is no `Keys`, `Values`, `Contains` or `Find` for maps: test membership with `if (M[K])`, collect keys with `for (K -> V : M) { K }`.
- Iteration is in insertion order. `for (K -> V : M)` binds key and value; `for (V : M)` binds the value only.
- Order is observable in equality: `map{0 => "a", 1 => "b"} <> map{1 => "b", 0 => "a"}`.
- `ConcatenateMaps(A, B)` takes exactly two maps (three arguments are 3509; maps have no `+`). Pairs of `B` win, and a key present in both moves to its position in `B`.
- A lookup accepts a key typed as a supertype of the key type; `set` requires the key type itself (3509).

### Updating maps

- `set M[K] = V` inserts or overwrites and succeeds for every key, but the compiler still treats it as failable: outside a failure context it is 3512. Write `if (set M[K] = V) {}`, or put it in a `<decides>` function.
- A new key goes to the end; overwriting keeps the key's position.
- `set M[K] += V` updates an existing entry and fails when `K` is absent. Update-or-create is `if (set M[K] += V) {} else if (set M[K] = V) {}`.
- Nested containers update through a path (`set M[K][I] = V`, `set M[K1][K2] = V`) and fail when an outer key is missing: create the inner container first.
- Maps have no remove operation (`M.Remove[K]`, `M.RemoveKey[K]` do not exist). Rebuild the map without the key, as in `Remove` above.
- Updates made in a failure context that then fails are rolled back: `failure.md`.

### Tuples

- The literal is `(A, B, …)` with at least two elements, the type `tuple(t1, t2, …)`; elements may differ in type and tuples nest. `()` is the empty tuple, of type `tuple()`.
- `(X)` is grouping, not a tuple, and nothing produces a one-element tuple: `T:tuple(int) = (5)` and `T:tuple(int) = array{5}` are both 3509.
- `T(0)` reads an element. The index must be an integer literal (a variable or expression is 3509), in range (3536), in parentheses (`T[0]` is 3511). A call result indexes directly: `MinMax(A, B)(0)`.
- A tuple has no `Length` (3506), cannot be iterated (3524) and its elements cannot be `set` (3509). Convert it to an array to iterate, replace the whole tuple to change it.
- There is no destructuring definition: `(A, B) := T` is 3549, also as a `for` variable. Bind the tuple and index it. Parameters can destructure: `functions.md`.
- `,` builds a tuple and `;` sequences: `(1, 2)` is a tuple, `(1; 2)` is `2`.
- Calls flatten in both directions (`functions.md`): a tuple fills a matching parameter list, and several arguments fill one tuple parameter.
- The same mechanism feeds an array parameter: `Total(Nums:[]int)` accepts `Total(1, 2, 3)`, `Total((1, 2, 3))` and `Total()`. A single argument is not a tuple: `Total(1)` is 3509, write `Total(array{1})`.
- `+` treats tuples as arrays: `(1, 2) + (3, 4)` is `array{1, 2, 3, 4}`.

### Options

- The type is `?t`, prefix (`O:int?` is 3509). `option{V}` holds a value, `false` is empty. There is no `null`, and `option{}` is 3622.
- A value is not its own option: `O:?int = 5` and passing `5` to a `?int` parameter are 3509. An option is not a `logic` either (3510).
- `O?` unwraps and fails when empty, so it needs a failure context (3512 otherwise). `if (O)` is 3513: write `if (O?)`, or bind with `if (V := O?):`.
- `O? or Default` supplies a fallback. `O?.Field` and `O?.Method()` continue only when a value is present; `set O?.Field = V` writes through it.
- `option{E}` evaluates a failable `E` and yields `option{value}` or `false`; it is the standard way to store "may be missing". Inside the braces `;` sequences and `,` builds a tuple: `option{1; 2}?` is `2`, `option{1, 2}?` is `(1, 2)`.
- Options nest without collapsing: `??int` is a distinct type, `option{false}` of that type is non-empty, and `O??` unwraps both levels.
- `O = 5` compiles and never succeeds (an option is not equal to its content). Compare the content: `O? = 5`. `O = false` tests for empty.
- An option is not iterable: `for (X : O)` is 3524.

### `weak_map`

- `weak_map(k, v)` is a map without enumeration. It supports `W[K]`, `set W[K] = V` and compound updates, exactly as a map does, including the failure-context requirement.
- It has no `Length` (3506), cannot be iterated (3524), cannot be compared (3509) and is not accepted by `ConcatenateMaps` (3509).
- There is no `weak_map{}` literal (3502). Initialize it from a map value: `map{}`. A `[k]v` converts to `weak_map(k, v)` implicitly; nothing converts back (3510).
- It may be a local variable or a class field, but its purpose is module scope: a module-scope `var` must be a `weak_map` keyed by `player` or `session` (3502 otherwise). Those rules, persistence and limits: `persistence-evolution.md`.

### Generators

- `generator(t)` is a sequence produced on demand by an API, such as the Scene Graph `Find…` queries (`../apis/scene-graph.md`). Your code receives generators; an array does not convert to one (3510).
- The only operation is iteration: `for (X : Gen)`, with filters like any `for`. `first` takes the first match (`control-flow.md`).
- There is no indexing (`Gen[0]` is 3509), no `Length` (3506), no equality (3509), and a generator is not an array (3510).
- To index, count or reuse the elements, collect them once into an array: `Items := for (X : Gen) { X }`.
- A generator value can be stored, passed and returned like any other value.

### Equality

- `=` and `<>` work on arrays, maps, tuples and options whose element types are `comparable`; otherwise 3509.
- Arrays and tuples are equal when they have the same length and equal elements in order; maps when they have the same pairs in the same order; options when both are empty or both hold equal values.
- A tuple equals an array with the same elements. All empty containers equal each other and `false` (`primitives.md`).

### Variance

- Arrays, options, tuples and generators are covariant in their element types: `[]kid` is accepted where `[]base` is expected. Maps are covariant in both key and value.
- There is no numeric conversion inside containers: `[]int` is not a `[]float` (3510).
- `[k]v` is a subtype of `weak_map(k, v)`. The full rules, including function types and `var` fields, are in `types.md`.

## Common mistakes

| You write | What happens | Write instead |
|---|---|---|
| `X := Items[0]` in a plain function | 3512: indexing can fail | `if (X := Items[0]):` or `Items[0] or Default` |
| `Items[0] = 5` | a comparison, not an assignment (3512 at statement level) | `if (set Items[0] = 5) {}` on a `var` |
| `set Items[I] = V` as a statement | 3512 | `if (set Items[I] = V) {}` |
| `Items.Add(X)`, `Items.Push(X)` | no such method | `set Items += array{X}` |
| `set Items += X` | 3509 | `set Items += array{X}` |
| `Items.Length()`, `Items.Count` | 3509, 3506 | `Items.Length` |
| `Items.Find(X)` | 3511 | `Items.Find[X]` |
| `Items.Remove[I]`, `Items.Insert[I, X]` | 3509 | `Items.RemoveElement[I]`, `Items.Insert[I, array{X}]` |
| `set Items = Items.Slice[1]` | 3502 | `Rest := Items.Slice[1]`, then `set Items = Rest` |
| `[1, 2, 3]`, `array{1, 2,}` | 3100 | `array{1, 2, 3}` |
| `Xs:[]float = array{1.0, 2}` | 3509: the literal is `[]comparable` | `array{1.0, 2.0}` |
| `map{"a": 1}` | 3509 | `map{"a" => 1}` |
| `set Scores[Name] = 1` as a statement | 3512 | `if (set Scores[Name] = 1) {}` |
| `Scores.Remove[Name]` | no such method | rebuild the map without the key |
| `Pair[0]` | 3511 | `Pair(0)` |
| `Pair(I)` with a variable | 3509 | a literal index, or use an array |
| `(A, B) := Pair` | 3549 | `A := Pair(0)`, `B := Pair(1)` |
| `for (X : Pair)` | 3524 | `Xs:[]int = Pair`, then iterate `Xs` |
| `Total(1)` for a `[]int` parameter | 3509 | `Total(array{1})` |
| `O:?int = 5` | 3509 | `O:?int = option{5}` |
| `option{}`, `null` | 3622, 3506 | `false` |
| `if (Opt)` | 3513 | `if (Opt?)` |
| `Opt = 5` | compiles, never succeeds | `Opt? = 5` |
| `for (K -> V : Saved)` on a `weak_map` | 3524 | keep the keys you need in an array |
| `Found[0]` on a generator | 3509 | collect with `for`, or use `first` |
