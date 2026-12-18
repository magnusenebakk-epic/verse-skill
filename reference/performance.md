# Performance — where server time goes

Rules for Verse that runs often (every tick, every NPC step, every tile of a search), each with its reason and the file behind it. Creator Verse runs on the server (`uefn/debugging.md` → Networking expectations), so a slow call is a hitch in the game. Measured examples are from 44.10: an Unreal Insights trace of the session server with Verse sampling, which attributes samples to Verse source lines.

## Copies

- **A `var` array field passed to a function is copied on every call.** Arrays are values: reading the `var` yields a snapshot, and each call gets its own (`language/mutability.md` → Value and reference semantics). Measured on a 44.10 Launch Session: a flood fill that called `IsBlocked[Blocked, Tile]` once per tile, with `Blocked` a `var` field of about 2,000 `logic`, took about 200 ms per pass, most of it on that line. The same call did not register where the array was a parameter of the calling function, and neither did indexing the field in place (`Blocked[Tile]?`). Take one snapshot in a local before the loop and pass that.

```verse
IsBlocked(Closed:[]logic, Tile:int)<computes><decides>:void =
    Closed[Tile]?

tile_grid := class:
    var Blocked:[]logic = array{}            # one entry per tile

    # Slow: `Blocked` is copied for every call, so the cost grows with tiles × tiles.
    OpenTilesSlow(Tiles:[]int)<reads>:[]int =
        for (Tile : Tiles, not IsBlocked[Blocked, Tile]):
            Tile

    # One snapshot before the loop; every call receives the same value.
    OpenTiles(Tiles:[]int)<reads>:[]int =
        Closed := Blocked
        for (Tile : Tiles, not IsBlocked[Closed, Tile]):
            Tile

    # Indexing the field in place needs no snapshot.
    IsOpen(Tile:int)<reads><decides>:void =
        not Blocked[Tile]?
```

- **`set A += array{X}` in a loop is quadratic.** `+` returns a new array (`language/containers.md` → Array methods), so every append copies what is already there. Let a `for` produce the array: its result is the array of its body values, built in one pass (`language/control-flow.md` → `for`). A header clause may be a `set`, so bookkeeping such as a visited map is updated while the elements are chosen, and later iterations see it.

```verse
# Breadth-first reachability over tile indices. Each pass builds the next frontier with one `for`;
# the clause that marks a tile visited keeps it from being yielded twice.
Reachable(Neighbors:[][]int, Start:int)<transacts>:[int]logic =
    var Visited:[int]logic = map{Start => true}
    var Frontier:[]int = array{Start}
    loop:
        if (Frontier.Length = 0):
            break
        set Frontier = for:
            Tile : Frontier
            Adjacent := Neighbors[Tile]
            Neighbor : Adjacent
            not Visited[Neighbor]
            set Visited[Neighbor] = true
        do:
            Neighbor
    Visited
```

## Lookups instead of searches

- **No scene-wide query on a hot path.** A `FindDescendant…` call from the simulation entity visits the whole scene. Query once and keep the result, or link the objects to each other (`apis/scene-graph.md` → Hierarchy queries).
- **Key a tile grid by lattice coordinates.** "Nearest tile" by distance scans every tile for every caller. With tile centres on a lattice, store the tiles in a map keyed by their rounded cell coordinates: the tile under a position is then one lookup (`language/containers.md`).

```verse
cell := tuple(int, int)

# The cell that holds a position, for tile centres at multiples of CellSize.
CellAt(X:float, Y:float, CellSize:float)<reads><decides>:cell =
    (Round[X / CellSize], Round[Y / CellSize])

TileAt(Tiles:[cell]int, X:float, Y:float, CellSize:float)<reads><decides>:int =
    Tiles[CellAt[X, Y, CellSize]]
```

- **Re-plan only what a change touches.** When the world changes (a blocker placed or removed), do not interrupt every NPC and recompute every route. Signal the change and let each NPC test whether it touches the route it is following before it plans again; the cost then follows the number of NPCs affected, not the number alive.

## Measuring

- **Two clock reads cannot time code.** `GetSecondsSinceEpoch()` returns the same value throughout a transaction (stated in its digest comment), so the difference around a piece of work is zero (`language/verse-org.md`). Take a server trace as above; without one, count the work: elements touched per call × calls per second. The `profile` expression exists, but its output has not been observed in a session (`uefn/debugging.md` → profile).

## Related

- Integer division: `Quotient`/`Mod`, not `Floor(A / B)`, which allocates a `rational` per call (`gotchas.md` → Numbers).
- Hard limits on loop iterations, running time and call depth (`language/concurrency.md` → Runtime limits).
- A persistent `weak_map` write serializes the whole value at each commit (`gotchas.md` → Scene Graph / engine specifics).
- Polling loops: wait for the event instead (`gotchas.md` → Scene Graph / engine specifics, `language/concurrency.md`).
