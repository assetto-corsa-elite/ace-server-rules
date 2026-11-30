# Owner decisions - authoritative workflow and rights

**Current scheduling and approval authority:** read [SCHEDULE.md](SCHEDULE.md). Its owner-confirmed timings and explicit validation/round-closure gates supersede older scheduling or timeout wording.
These decisions supersede conflicting earlier recommendations in this directory.

## Identity and permissions

Use the configured organizer Discord user ID as the **owner identity**. Compare actual user IDs, not display names or a generic admin permission.

| Action | Authorized actor |
| --- | --- |
| Attribute a decision through Apply a penalty | League Stewards or Super Admins |
| Cancel an attributed penalty through Cancel a penalty | Super Admins |
| Close/finalize a round review | Owner only |
| Approve, hold, advance, resume or replay publication | Owner only |
| Configure sequence/message destination channel IDs | Owner through CM's existing UI |
| Browse public poster carousels | Members able to view/interact with the message |

The person using the sanction UI is responsible for the decision. Do not add a steward-voting requirement or a rule forbidding decisions on one's own case. Recheck the applicable roles or owner identity on every interaction.

Report submission, evidence collection, report edits, late reports and their handling are managed by **MEE6 and the existing steward process**, outside this integration. Sunday 15:00 CET remains the contextual report deadline. CM's UI attributes the decisions already reached; it does not rebuild the MEE6 report workflow or infer consensus from it.

## Permanent panel

Keep the sanction history with player, reason, penalty, race date and round name.

Buttons:

- **Apply a penalty** - League Stewards and Super Admins.
- **Cancel a penalty** - Super Admins.

Use private actor-bound wizards. Unauthorized users receive an ephemeral denial. Public button visibility does not replace server-side authorization.

## Duplicate-case warning

Before Apply, warn when the selected round/player and supplied report or case reference match a decision already attributed. Show the existing case, actor, sanctions and state. The actor may acknowledge and continue for a deliberate additional decision; a retry of the same accepted operation must reuse its idempotency key and never apply twice. Do not invent a MEE6 integration: use an existing case reference when available or show potentially matching local cases as a warning, without claiming they are confirmed duplicates.

## Cancel a penalty

1. Select player from ENTRANTS and retained historical identities.
2. Select the exact active penalty to cancel. Label entries with round/date, incident type, sanction/value, case ID and application status. A bundle's separate components remain individually identifiable.
3. Open a required **Reason for cancellation** modal.
4. Show the selected sanction, supplied reason and projected reversal effects.
5. Press **Apply**. Revalidate Super Admin role, decision state and draft revision.

Append a cancellation event with actor, reason, timestamp and a unique cancellation ID. Mark the original decision cancelled without deleting it. Repeated Apply or retries reuse the accepted cancellation.

If the original time/points adjustment was applied, automatically reverse that exact component through ACSM and verify read-back. Preserve every other sanction on the player/case. An ambiguous in-flight application must be reconciled before reversal. Persist before/after snapshots and receipts, and update the same sanction-summary message.

Cancellation invalidates unpublished affected results until regenerated and verified. For already-published results, create a tracked correction to their existing messages and posters, subject to owner publication control. Do not silently create another full sequence or repeat everyone.

Preserve outstanding history and **Max outstanding reached X/2** events. Do not erase completed cycles or automatically lift a manual ban when cancelling an older decision. Show the proposed current-counter effect from the decision ledger before confirmation. A correction to a completed-cycle history entry or manual ban is an explicit owner-controlled administrative action, rather than an inferred consequence of ordinary cancellation.

## Outstanding and ban enforcement

Awards may be 1, 2 or 3. Each reached maximum of three immediately resets the active counter to zero; surplus units carry into the next cycle. Persist the completed-cycle history as **Max outstanding reached 1/2**, then **2/2**.

At the first maximum, surface the required round-ban decision. At the second maximum, surface the required league-ban decision. Reset the counter independently of enforcement. Once the decision is authorized, CM schedules and verifies enforcement via the existing Blocklist workflow in [ACSM-Penalties-POST.md](ACSM-Penalties-POST.md). Keep other ban types on the existing manual workflow.

Practice remains allowed before the round-ban window. Servers and Discord bans remain manual.

## Owner closure enables final-results readiness

The owner alone closes the current round's Stewarding Review in the CM Stewarding feature, including an explicit zero-penalty closure when applicable. Use an owner-only **Close Stewarding Review** action bound to championship, round and current review revision. It confirms that the owner has finished deciding the round and enables its final-results readiness; it does not replace the notification's separate Publish decision. Merely applying an individual sanction, viewing a panel, reaching Sunday evening or receiving no response does not close the round.

This supersedes the former one-hour no-response publication window. Disable/cancel those timers; **no automatic validation or closure by silence**. Sunday 23:00 remains an operational finalization target, never authorization. There is no separate fixed final-publication hour and no additional one-hour wait after valid closure.

Persist the actor, closed review revision, championship/round, closure timestamp and verified result fingerprint. Serialize closure, amendments and publication under the same round lock. A changed decision/result revision invalidates the old closure and stale content; require owner closure of the new review revision. Repeated clicks/restarts must not duplicate release or penalties. Reconcile pending numeric operations before release; use official refreshed classifications and matching ChatGPT-produced assets. Closure does not bypass unavailable/stale content: show Awaiting content producer or the actual verification blocker, then continue when the matching package arrives without fabricating a new review decision.

After closure, verified final-content readiness and the owner's separate Publish decision, deliver Qualifying Report → Race Results → Stewarding Review → Race Insights → Driver/Team Standings → Next-Round Forecast. Send the three-message Results Announcement only after complete final-sequence delivery. The owner notification includes Publish / Hold and current sanctions/blockers. Only Publish authorizes the exact current version; it starts no countdown. The [webhook/process section](VSC_INTEGRATION.md#github-publication-to-owner-notification--current-process) is the single configuration and diagnostic entry point.

## CM destination fields

VSC must expose channel-ID fields in CM's existing UI for every configurable sequence/message destination required by the spec. Include Results, Announcements, steward panel, sanction summaries and owner notifications. Map each sequence/post to a logical destination key; permit owner-configured overrides when individual destinations are needed. Resolve and freeze the actual IDs for a started sequence so links and resume behavior remain consistent.

CM's existing application access/authentication and unrelated bot configuration are outside this task. Reuse them rather than creating another configuration-permission subsystem.

## Implementation acceptance checks

Verify authorization on each button, select menu, modal submit and final Apply, including role removal during a wizard. Drafts belong to their initiating actor; another user cannot continue them.

Check cancellation during pending ACSM application, repeated Apply, concurrent steward decisions and restart after a partially verified reversal. Keep accepted events and audit history intact.

Check owner-only round closure, zero-penalty closure, no-release without closure, changed review revisions, pending numeric verification, missing/stale content, repeated closure clicks and restart. Silence and clock time never authorize release.

The repository supplies this contract and the reference feed checks. VSC must implement the real Discord handlers, persistent timer, permissions, cancellation transaction and ACSM adapter in the existing CM application.
