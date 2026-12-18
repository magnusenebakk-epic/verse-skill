# Island Settings, testing and publishing

Official UEFN rules that shape a Verse game but aren't device configuration, from the public docs plus public Launch Sessions (marked "measured": 42.30 unless it says 44.10). Architecture: `building-games.md`. Output and errors: `debugging.md`. Editor automation: `editor-mcp.md`.

## Island Settings that change how Verse behaves

Details-panel names on the Island Settings device. State the values in every game's setup.

| Group | Settings | Why Verse cares |
|---|---|---|
| Mode | Max Players; Teams (Free for All, Cooperative, Custom, 2–100); Team Size (Dynamic, Split Evenly, 1–4); Total Rounds | Teams = Custom with Team Size = Dynamic breaks matchmaking. Team *n* is element *n*−1 of `GetTeamCollection().GetTeams()` (measured). Total Rounds > 1 means the round reset runs between rounds |
| Game Start | Auto Start; Game Start Countdown; Force Start at Max Players | Auto Start other than Off works only on published islands. The countdown also runs before each round |
| Spawning | Spawn Location (Spawn Pads, Sky, Current Location, Do Not Spawn); Spawn Pad Selection; Respawn Type (Individual, Wave); Respawn Time; Spawn Immunity Time (needs Override Spawn Immunity Time = Yes); Only Allow Respawn if Spawn Pads Found; Spawn Limit; After Last Spawn Go To | Spawn Limit counts the first spawn (two respawns = limit 3). A pad holds one player, so place at least Max Players pads. Do Not Spawn leaves spawning to Verse (`player_spawner_device.SpawnPlayer`) |
| Join in Progress | Spawn on Next Round, Spawn, Spectate, or a team | With Spawn on Next Round a joiner has no `fort_character` until the next round |
| Round and game end | Round End Condition (Time Limit, Eliminations / Objectives / Stat to End, …); Round Win Condition + Tiebreakers; Last Standing Ends Game; Game Win Condition (Most Round Wins, Most Score Wins) | If Verse ends rounds, leave the conditions off or call `round_settings_device.DisableEndRoundConditions()` after round start. Read back the round time limit: its override may be on by default |
| Debug | Verse Debug Draw; Fast Iteration Mode; Test Players Added at Game Start | Development only; never affects a published island |

**Override order:** Island Settings < Team Settings & Inventory < Class Designer. A Team Settings & Inventory device overrides Island Settings for its team, and a Class Designer overrides both for its class. An uncustomized level inherits from the one below, so a fresh Team Settings device changes nothing.

## Project Settings that Verse depends on

Set in the editor's Project Settings, not on the Island Settings device. When a game relies on one, say so in its setup.

- **Beta Access → Custom Items and Inventory:** with it off, `inventory_component` queries under a `player` or its character find nothing; with it on, the player's inventories are there (measured on a 44.10 Launch Session; `../apis/itemization.md` → `/Fortnite.com/Itemization`). On 44.10 it is listed under Beta Access, not Experimental Access.
- **Experimental Access → Scene Graph Animation:** with it on, animation sequences reflect as `skeletal_animation` classes, and `PlaySkeletalAnimation` plays them on a Scene Graph skeletal mesh (measured on a 44.10 Launch Session; `../apis/scene-graph.md`). That API is `@experimental`, so it blocks release (Publishing, below).
- **Experimental Access → Use Skeletal Meshes as Mesh Components:** makes skeletal meshes reflect as `mesh_component` classes (`asset-reflection.md`).
- **Experimental Access → Enable Project Python Scripts:** editor Python for the project (`editor-mcp.md`).
- **Brand Selection → the Character Template picker:** where a `fort_player_character` prefab is chosen as the level's Character Template (`../apis/characters-combat.md`). The choice is saved per level, with that level's Island Settings (seen in the 44.10 editor).

## Launch Session vs private version

- **Environment:** `GetSession().Environment()` is `Edit` in a Launch Session, `Private` in a private version or playtest, `Live` when published. Don't gate saving on `Live` alone, or you can't test it.
- **Persistence (measured):** every Launch Session starts players as new users, even though the edit-session persistence option reads Import Live Data. Saves load back after Stop Game → Start Game within one session; a full Push Changes resets players to new users. Test returning-player flows in a private version.
- **Game end (measured):** when the game ends in a Launch Session (e.g. an End Game device fires), it goes straight back to pre-game with no victory screen. Test end screens and winners in a private version.
- **Leaving (measured):** stopping the session leaves the client in the game, so `PlayerRemovedEvent` doesn't fire. Leave/rejoin needs a second real player.
- **First spawn (measured):** a session started at a given location (MCP `StartSession` with a location) skips spawn pads for the first spawn; start the game again to test pads.
- **Published only:** Auto Start, the Pre-Game Only device phase and matchmaking functions.
- **`Print` shows on screen** in sessions and private versions; gate it behind a debug flag.
- **More players:** teammates join through Join Party; Debug → Test Players fill slots (whether they count as `player` is unverified); playtests run from a private version (up to 50 playtesters).

## Pushing changes

- A running session keeps the old code until you push. **Push Verse Changes** sends only `.verse` changes and is faster. **Push Changes** sends everything (level edits, placed entities' component values, device and Island Settings) and restarts the round (measured). The session option **Auto Push Verse Changes** pushes after every successful compile.
- Print a version tag at startup and check it before trusting a test.

## Limits

- **Memory:** 100,000 units for any area; over it blocks publishing. Project → Launch Memory Calculation uploads a private version that must pass before you can submit (Push Changes first). Devices cost in every cell, but extra copies of one device are cheap. The 42.20 notes announced a 300 MB display for the same budget.
- **AI per island:** 30 guards, 30 wildlife, 90 AI enemies in total (creatures, guards and wildlife).
- **Props:** `SpawnProp` allows 100 per Verse device and 200 per island (`../apis/devices.md`).
- **Verse runtime and persistence limits:** `debugging.md`, `toolchain.md`.

## Runtime errors

A runtime error (`Err`, integer overflow, a Verse limit, a departed player as a module `weak_map` key) rolls back and terminates the active content scope; the docs say all further Verse stops. Failure (`[]`, casts) isn't an error. On published islands, call stacks are in the Content Service Portal → your project → Verse tab, kept 30 days (`debugging.md`).

## Publishing

- **Who and where:** you must be 18+. You publish from the Creator Portal, not UEFN; UEFN's Upload to Private Version makes a private version (unmoderated, for you and your playtesters).
- **Release:** Creator Portal → Projects → Private Versions → Create release (validation runs here) → Game Details (up to 4 tags, change notes) → the **mandatory IARC questionnaire** → thumbnails and logo → visibility (Listed or Unlisted). A release that fails moderation leaves the last approved one live.
- **Ratings:** maximums include IARC 16+, ESRB Teen and PEGI 16. Exceeding a region's maximum blocks that region; exceeding all of them blocks publishing. Retake the questionnaire when content changes.
- **Experimental blocks release:** any `@experimental` API (warning 2304, `../error-codes.md`) and any experimental device (Project Settings → Experimental Access). Beta devices (e.g. NPC Spawner) can publish but may break in updates.
- **`@editable concrete_subtype` (42.10+):** a field whose `concrete_subtype` holds non-`<concrete>` types fails validation when you republish.
- **Persistence evolution:** once the island is public, persistable data can only gain class fields with defaults; the backward-compatibility check runs at publish. A player whose saved data fails to load can't join the island (`../language/persistence-evolution.md`).
- **On 44.10 only saved data is checked against the published version.** The wider rules for changing published public definitions: `../language/persistence-evolution.md` → Published public definitions.
