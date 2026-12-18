# Progression & Quests

The quest system, layered across all three API namespaces. The 44.10 digests do not mark the quest system `@experimental`. Reworked since 42.x: quests are now objectives with a lifecycle, and joining moved from the collection onto the quest (old-name map at the end).

> **Digest = source of truth.** Exact signatures live in your build's generated digests; `grep` them. See `../uefn/toolchain.md`. Verified against build 44.10.

## The three layers — what you author against

| Layer | Role |
|---|---|
| `/Verse.org/Progression` | Objective lifecycle (`objective`), plus participation: `quest` (an objective), `quest_collection`, participants, memberships |
| `/UnrealEngine.com/Progression` | The authorable "do X, get Y" machinery: `basic_quest`, `progress_objective`, rewards, quest-UI presentation |
| `/Fortnite.com/Progression` | Surfacing in the Fortnite quest log: `fort_quest_collection`, `fort_quest_category` |

You subclass `basic_quest` (+ `has_quest_presentation` for the UI), give it an objective (usually `progress_objective`) and `quest_reward` subclasses, home it in a `fort_quest_collection`, `Activate()` it and `Join` participants.

## `/Verse.org/Progression` — objectives

- **`objective`** (`class<abstract><castable><unique>`): trackable work with a lifecycle — read-only `State:objective_state` (`Inactive`/`Active`/`Complete`, `enum<open>`). No `IsComplete[]`: test `O.State = objective_state.Complete`.
  - Commands, all `<final><transacts>:result(void, []objective_error)`: `Activate()` (error if already running), `Deactivate()` (error if not running), `Complete(Reason:complete_objective_reason)`.
  - Guards, `<reads>:result(void, []objective_error)`, default succeeds — override to veto by returning errors: `CanActivate()`, `CanDeactivate()`, `CanComplete(Reason)`.
  - Hooks (`<protected><transacts>`): `OnActivate()`, `OnDeactivate()`, `OnComplete(Reason)`. **`OnComplete` may run more than once**, so keep overrides idempotent.
  - Progress: override `GetProgress()<reads>:message` (e.g. "3 / 10"); call `SignalProgressEvent()` (`<final><protected>`) whenever it changes.
  - Events: `ActivateEvent`/`DeactivateEvent`/`ProgressEvent:listenable(objective)`; `CompleteEvent:listenable(objective_complete_event_data)` (`.Objective`, `.Reason`).
- **Reasons**: `complete_objective_reason` (abstract, castable) → `succeed_objective_reason{}` (work accomplished) / `fail_objective_reason{}` (can no longer be accomplished).
- **Errors**: `objective_error`, `quest_error` (and UE's `quest_reward_error`) are `class<abstract><computes><castable>`. Subclass them (`my_error := class<computes>(quest_error){}`; the `<computes>` lets you construct them in `<reads>` guards) and veto with `MakeError(array{my_error{}})`.
- **`has_objective`** (interface): `var<protected> Objective:objective` (no default, so supply it at construction) + `SetObjective(InObjective)<transacts>`.
- **`has_objective_contributors`** (interface, implement on an objective): `AddContributor(Agent)`/`RemoveContributor(Agent)` `<transacts>`; `var<protected> Contributors:[]agent` holds one record per `AddContributor` call, so duplicates are possible.

## `/Verse.org/Progression` — quests & participation

- **`quest`** (`class<abstract>(objective)`): a quest **is an objective**. It inherits identity, the lifecycle, `Complete(Reason)`, `CompleteEvent` and `State`, and completes once (terminal).
  - `Collection:quest_collection`: **required at construction** (no default). `SetCollection(C)<transacts>` moves the quest and its memberships without firing join/abandon events or collection hooks.
  - `Join(Participant, Info)<transacts>:result(quest_membership, []quest_error)` and `Abandon(Participant)<transacts>:result(void, []quest_error)`. A refusal, or a `CanJoin`/`CanAbandon` veto, comes back as errors.
  - Guards (`<reads>:result(void, []quest_error)`): `CanJoin(Participant, Info)`, `CanAbandon(Participant, Info)` (`Info` = the membership being dropped). Hooks (`<protected><transacts>`): `OnJoin(Participant, Info)`, `OnAbandon(Participant, Info)`, `OnComplete(Reason)`.
  - `JoinEvent` (sends the new membership) / `AbandonEvent` (sends the removed one) `:listenable(quest_membership)`.
- **`quest_collection`** (`class<unique>`, concrete: `quest_collection{}`): the source of truth for participation. Use one per scope (per player, per team, or session-wide). Read-only maps `Quests:[quest][]quest_membership` and `Participants:[quest_participant][]quest_membership`. Events: `JoinEvent`/`AbandonEvent:listenable(quest_membership)`, plus `CompleteEvent:listenable(quest_complete_event_data)` (`.Quest`, `.Reason`; once per quest). Subclass hooks: `OnJoin(Membership)`/`OnAbandon(Membership)` (not called for `SetCollection` moves) and `OnComplete(Quest, Reason)`.
- **`quest_participant`** (`class<abstract><unique><castable>`): an identity that holds memberships. Events: `JoinEvent`/`AbandonEvent:listenable(quest_membership)`, `CompleteEvent:listenable(quest_membership_complete_event_data)` (`.Membership`, `.Reason`). Hooks: `OnJoin(Quest, Info)`, `OnAbandon(Quest, Info)` (runs before the membership is removed), `OnComplete(Quest, Info, Reason)`.
  - **`agent_quest_participant`** (`Agent:agent`; no longer `<final>`) is the single-agent participant. For a team or whole-match participant, subclass `quest_participant` and enroll its agents yourself from `OnJoin`/`OnAbandon` (e.g. `AddContributor` on the objective). `basic_quest` only auto-enrolls `agent_quest_participant`s.
  - **Participants compare by identity.** Create one participant per player and reuse it. A fresh `agent_quest_participant{Agent := P}` is a *different* participant: `Abandon` and the `Participants` map key by instance.
- **`quest_participant_info`** (`class<castable>(member_info_interface)`, the `/Verse.org/AgentGroup` interface): flags `Contribute` (may progress), `Observe` (may see quest state; the quest log shows the quest to observers) and `Receive` (gets rewards). They are read-only `logic`s, **all `true` by default** (`quest_participant_info{}`). Change them live with `SetContribute`/`SetObserve`/`SetReceive(logic)<transacts>`, which enroll or withdraw the participant on the quest. Subclass it to carry per-membership data, then downcast it in `CanReceive`.
- **`quest_membership`** (`class<final><epic_internal>`, engine-made; you get it from `Join` or from events): fields `Quest`, `Participant`, and `Info` (the live info object).

## `/UnrealEngine.com/Progression` — "do X, get Y"

- **`basic_quest`** (`class<abstract>(quest, has_objective, has_quest_rewards)`): **auto-completes** when its `Objective` is or becomes `Complete`. On a **succeeding** completion (`succeed_objective_reason` only), it **grants `Rewards` once** over the live memberships.
  - `Activate`/`Deactivate` propagate to the objective. `CanActivate`/`CanDeactivate`/`CanComplete` return the quest's own errors plus the objective's.
  - `OnJoin` enrolls `agent_quest_participant`s whose `Info.Contribute` is true as contributors, but only if the objective implements `has_objective_contributors`. `OnAbandon` withdraws them.
  - `SetObjective(O)` swaps the objective on a live quest: it moves contributors over, activates `O` if the quest is running, and completes the quest if `O` is already complete.
  - **No longer implements `has_icon`/`has_description` itself.** Implement `has_quest_presentation`, which brings both, or the quest log won't show it.
- **`progress_objective`** (`class(objective)`, not abstract): a numeric counter.
  - `RequiredProgress:float` is **required at construction** (authored value not clamped; `0` reads complete from activation). An authored `Progress` is clamped to `[0, RequiredProgress]` at activation.
  - `SetProgress(InProgress:float)<transacts>` clamps to `[0, RequiredProgress]`. `SetRequiredProgress(F)` turns a negative or NaN value into `0`; lowering it below `Progress` re-clamps `Progress` and fires `ProgressEvent`.
  - Complete when `Progress >= RequiredProgress`; `GetProgress()` renders "X / Y". A commanded `Complete(Reason)` succeeds at any progress without advancing it.
  - `SetProgress` takes no agent, so gating progress by `Info.Contribute` is your job. It doesn't implement `has_objective_contributors`; subclass it to add that.
- **`has_quest_rewards`** (interface; `basic_quest` implements it):
  - `var<protected> Rewards:[]quest_reward` (defaulted; settable at construction) + `SetRewards(R)<transacts>`. Setting rewards grants nothing and fires no event; on `basic_quest` it also refreshes the quest UI.
  - `GrantRewards(Memberships)<transacts>:result([quest_reward][]quest_membership, []quest_reward_error)` pays each reward, in array order, to memberships with `Info.Receive` that `CanReceive` accepts. It returns the recipients of each successful reward. On error, rewards that already succeeded stay granted, and the errors are concatenated.
  - `PreviewRewards(Memberships)<reads>` is a dry run. Override `CanReceive(Membership, Reward)<reads>:result(void, []quest_reward_error)` to drop someone from one reward; a refusal is not an error.
- **`quest_reward`** (`class<abstract><unique><castable>(has_icon, has_description)`):
  - **You must implement `OnGrant(Memberships:[]quest_membership)<transacts>:void`** (`<protected>`, abstract); it does the actual payout.
  - Optional guards: `CanGrant()<reads>` vetoes the whole reward (the only way `Grant` returns an error); `CanReceive(Membership)<reads>` drops one recipient.
  - `Grant(Memberships)` (`<final>`) runs `CanGrant`, filters by `CanReceive`, dedupes, calls `OnGrant`, then fires `GrantEvent:listenable(quest_reward_grant_event_data)` (`.Reward`, `.Recipients`; may be empty). `Grant` does **not** check `Info.Receive`; `GrantRewards` does. `Preview(Memberships)<reads>` is a dry run.
  - `OnGrant` is `<transacts>`, so device methods with no effect specifier (e.g. `item_granter_device.GrantItem`, which is no-rollback) can't run in it. Record what's owed and pay from default-effect code, e.g. a `GrantEvent` subscriber.
- **`entitlement_quest_reward`**: `Entitlement:concrete_subtype(entitlement)` + `Quantity:int` (default `1`, not clamped or validated), both immutable (set at construction). Grants via the platform entitlement service, skipping memberships whose participant isn't a player agent. Marketplace tie-in: see `marketplace.md` for entitlement semantics and the disclosure rules that still apply.
- **`quest_category`** (`class<abstract><unique><castable>(has_icon, has_description)`): subclass to define quest-UI categories. `SortOrder:rational` is required (lower sorts first); `Parent:?quest_category` defaults to `false` (top level).
- **`has_quest_presentation`** (`interface(has_icon, has_description)`, implement on your quest): `ShowNotification:logic` (HUD toasts on granted/progress/completed), `AllowFavorite:logic` (pin to the HUD tracker) and `Categories:[]quest_category` (empty = uncategorized).
  - All three **have no default, so supply them at construction**; they're read-only afterwards. Change them with `SetShowNotification`/`SetAllowFavorite`/`SetCategories(...)<transacts>`, which refresh the quest UI (an unchanged write does nothing).
  - It also brings `has_icon` (`Icon:texture`, a project texture asset) and `has_description` (`Name`/`Description`/`ShortDescription:message`).

## `/Fortnite.com/Progression` — the quest log

- **`fort_quest_collection`** (`class<final>(quest_collection)`, concrete: `fort_quest_collection{}`): quests homed here show in the Fortnite quest UI, but **only quests implementing `has_description`**. `has_icon`, `has_objective` and `has_quest_rewards` supply the badge, progress and rewards it shows. No engine accessor exists; create and share the instance yourself (e.g. on a manager component).
- **`fort_quest_category`** (`class<abstract>(quest_category)`): subclass for Fortnite quest-log categories.

## Worked example — "pick up 5 apples, get gold"

```verse
using { /Verse.org/Assets }
using { /Verse.org/Simulation }
using { /Verse.org/Progression }
using { /UnrealEngine.com/Progression }
using { /Fortnite.com/Progression }

AppleQuestName<localizes>:message = "Apple Picker"
AppleQuestDesc<localizes>:message = "Pick up 5 apples."
GoldName<localizes>:message = "100 Gold"

apple_quest := class(basic_quest, has_quest_presentation){}

gold_reward := class(quest_reward):
    var Owed<public>:[]agent = array{}          # paid out later by default-effect code
    OnGrant<override>(Memberships:[]quest_membership)<transacts>:void =   # abstract: required
        for (M : Memberships, P := agent_quest_participant[M.Participant]):
            set Owed += array{P.Agent}

# QuestLog: one shared fort_quest_collection{}; Me: this player's cached agent_quest_participant.
StartAppleQuest(QuestLog:fort_quest_collection, Me:agent_quest_participant, GoldIcon:texture, AppleIcon:texture)<transacts>:?apple_quest =
    Gold := gold_reward{Icon := GoldIcon, Name := GoldName, Description := GoldName, ShortDescription := GoldName}
    Quest := apple_quest:
        Collection := QuestLog                                      # required
        Objective := progress_objective{RequiredProgress := 5.0}    # required
        Rewards := array{Gold}
        Icon := AppleIcon
        Name := AppleQuestName
        Description := AppleQuestDesc
        ShortDescription := AppleQuestDesc
        ShowNotification := true
        AllowFavorite := true
        Categories := array{}
    # all <transacts>: if Join is refused, the Activate rolls back too
    if (Quest.Activate().GetSuccess[], Quest.Join(Me, quest_participant_info{}).GetSuccess[]) then option{Quest} else false

# From a pickup handler. At 5/5 the quest auto-completes and grants Gold to receiving members.
AddApple(Quest:apple_quest)<transacts>:void =
    if (Apples := progress_objective[Quest.Objective]):
        Apples.SetProgress(Apples.Progress + 1.0)
```

## Wiring & gotchas

- **Lifecycle calls return `result`.** `Activate`, `Complete`, `Join`, `Abandon`, `Grant` and `GrantRewards` all do: call them with `()` and check `.GetSuccess[]`/`.GetError[]`. "Cannot join" is an error value, not Verse failure.
- **Failing a quest:** `Quest.Complete(fail_objective_reason{})` is terminal and pays no rewards.
- **Driving progress:** call `SetProgress` from gameplay events (`DamagedEvent`, eliminations, pickups). `damage_result.Source:?game_action_causer` tells you *what* did the damage.
- **Nothing persists automatically.** Save progress yourself in a persistent `weak_map`. After re-creating the quest each session, restore it by authoring `Progress` (clamped at activation) or by calling `SetProgress`.
- **Battle Pass XP is NOT this API.** Real XP comes from the calibrated `accolades_device` (`Award(Agent)`; see `devices.md`).
- **Don't confuse `objective` (this API) with `objective_device`.** The no-code route for simple goals is the `tracker_device`/`objective_device`/`timed_objective_device` devices (`devices.md`). This API is for quests whose logic, display and rewards you own in Verse.
- **Old names (pre-rework code):** `quest_objective` → `objective`; `progress_quest_objective{RequiredCount}`/`SetRequiredCount` → `progress_objective{RequiredProgress}`/`SetRequiredProgress`; `IsComplete[]` → `State = objective_state.Complete`; `Complete()` → `Complete(Reason)`; `quest_collection.JoinQuest(Q, P, I)`/`AbandonQuest(Q, P)` → `Q.Join(P, I)`/`Q.Abandon(P)` (+ required `Collection`); info `var Contributes`/`Observes`/`Receives` → `Contribute`/`Observe`/`Receive` + setters; `quest_reward.GetRecipients`/`GrantReward` → `CanReceive` + `OnGrant`; `GetContributors` → `has_objective_contributors`; `join/abandon_quest_error`/`grant_quest_reward_error` → `quest_error`/`quest_reward_error`.
