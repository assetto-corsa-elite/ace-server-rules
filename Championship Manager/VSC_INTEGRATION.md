# VSC implementation handoff: Post Results in Championship Manager

**Current scheduling and approval authority:** read [SCHEDULE.md](SCHEDULE.md). Its owner-confirmed timings and explicit validation/round-closure gates supersede older scheduling or timeout wording.
**Required reading before implementing or changing CM's league publishing integration.** This document is the implementation entry point. All user-facing CM labels and Discord copy must be in English.

## GitHub publication to owner notification — current process

This section is the single configuration/diagnostic entry point for the producer-to-CM signal. It supersedes older wording equating review closure with publication approval. The schedule starts **producer preparation**, not CM publication. ChatGPT produces the English files and PNGs; CM never rewrites or regenerates them.

### Producer publication and readiness

Source: `assetto-corsa-elite/ace-server-rules`, branch `main`, directory `Championship Manager/`. Keep the existing schema: change a finished manifest's `status` from `draft` to `ready`, update its revision and content/asset hashes, and update its matching entry and hash in `catalog.json` **in the same commit**. Complete text, PNGs, declared sizes, presentation, references and protected-phase source approvals must validate. Ready Final Results also require their approved source review/result references. No new schema state or manual “notify CM” command is introduced.

The `Notify Championship Manager` Actions workflow runs on content pushes automatically. Actions push payloads omit commit file lists: the sender resolves changed filenames through GitHub's comparison API at the exact `before` / `after` revisions before signing the signal. Documentation-only changes do not send an import signal. Draft/incomplete packages do not tag anyone. A later completing push triggers reevaluation. A missing/invalid sequence is diagnosed separately and cannot block unrelated complete sequences; actual `requires_sequences` delivery dependencies still block dependent publications, never unrelated ones.

### Webhook configuration

1. In CM, retain the existing championship-to-`league_id` and guild mapping. Configure **Results-ready alerts channel ID**, or **TEST alerts channel ID** for TEST. Select a channel or enter its snowflake; a forum post uses its thread ID. No destination is invented. Configure the TEST Stewarding panel destination separately or explicitly select the common TEST destination.
2. Set the private `CM_GITHUB_WEBHOOK_SECRET` environment variable on the CM host (at least 32 characters) before starting the installed executable. Set repository Actions secret **CM_WEBHOOK_SECRET** to that same value. Never commit or log it.
3. Provide an owner-controlled HTTPS relay/reverse proxy that forwards **only POST `/hooks/github/post-results`** to CM's loopback listener (`127.0.0.1:8766`). Do not expose the dashboard, `/api/`, ACSM, credentials or other applications. Set repository Actions secret **CM_WEBHOOK_URL** to the HTTPS import-only URL, ending exactly `/hooks/github/post-results`, without query credentials. Redirects are refused.
4. Enable Actions on the default branch. No self-hosted runner is required: the workflow uses GitHub-hosted Ubuntu. It sends `X-GitHub-Event: push`, a stable `actions-RUN_ID-RUN_ATTEMPT` delivery ID and `X-Hub-Signature-256` HMAC-SHA256 over the exact UTF-8 body.

This workflow is an outbound signed webhook transport; it is **not** a pre-existing GitHub repository Settings webhook. Adding the workflow does not provision an HTTPS relay, secrets or a running updated CM. Report those activation states separately.

### Reception, retries and diagnostics

CM authenticates before accepting the body, checks the exact repository/branch and affected content paths, and durably journals delivery ID and commit SHA before HTTP 202. This acknowledges **receipt**, not successful import or permission to publish. Duplicate IDs cannot change payload; duplicate SHA signals do not create another import operation.

The existing worker imports catalog/config/manifests/text/PNG at the received SHA, never mixing revisions. It records each sequence ID, league/round, status and validation errors. It rejects rollback/divergent history instead of replacing newer content. Global catalog/config failure retains the prior valid snapshot and blocks release; isolated package failures retain named diagnostics and let independent sequences progress.

Transport retries are bounded (10 attempts with backoff); Actions failures remain visible. The scheduled workflow reconciles current `main` every 15 minutes, so an unavailable host or superseded/dropped Actions run is recovered without a manual command. GitHub may delay scheduled jobs: this is not a hard deadline guarantee. Once received, CM persists import retry/backoff and leases across restart. The existing bounded refresh remains an additional discovery fallback; it does not prove webhook receipt.

After integrity and action-specific readiness checks, CM queues one owner notification through its existing durable delivery ledger. It contains the championship, exact round, sequence/revision and **Publish / Hold**. Only the actual configured owner account may act; every interaction is freshly checked and unauthorized clicks are ephemeral with no mutation. No intermediate preview workflow is required.

Keep a single guild/channel/message identity per sequence's readiness notification. A changed package invalidates approval and edits the receipted message without another owner ping; uncertain sends must be reconciled before retry, never blindly resent. Changing a receipted notification's destination requires controlled recovery. A restart or duplicate signal must not add a tag. Content edits are not new Discord publications.

For a missing tag, inspect in order: source `ready` and catalog hashes → Actions run/transport receipt → local authenticated `GET /api/post-results/webhook` delivery ID/SHA/import state/error → feed per-sequence validation and championship mapping → current-round closure/ACSM fingerprints for finals → configured alerts/thread and bot permissions → readiness job/delivery receipt or uncertain-send reconciliation. `/health` proves only service availability; `/api/state` is a broader dashboard query and is not used by the webhook or private bot endpoints.

### Round closure and TEST acceptance

Each permanent-panel page belongs to one round and shows only that round's history. **Open stewarding buttons** opens ephemeral Apply/Cancel choices. Apply: current verified ENTRANTS driver → incident → sanction → required reason for outstanding/bans → summary → Add another penalty or Apply. Apply rechecks League Stewards/Super Admin authorization, accepts one durable bundle and, in LIVE only, schedules verified ACSM effects. Cancel: driver/retained identity → exact active component → required cancellation reason → reversal summary → Apply; Super Admin only, append-only history and verified component reversal. No menu selection alone applies anything.

**Close Stewarding Review** is owner-only, names the displayed round/revision, shows unverified work and requires a private confirmation. It closes that round only, including zero penalties. It is **eligibility, not publication approval**. Final Results require both a complete current producer package and closure of the same current review, plus verified numeric effects/current source fingerprints. Package first: closure causes worker reevaluation without a new push. Closure first: package import causes reevaluation. Both orders converge on one notification with **Publish / Hold**; only Publish authorizes the exact version subject to schedule/dependencies. Hold persists; silence never grants approval.

TEST uses only `test-` sequence IDs and explicit TEST destinations. TEST review closure writes only the isolated simulation ledger, not LIVE review/sanctions. Every TEST notification/panel starts **TEST AUTOMATIC POST RESULTS**. Only a readiness notification may tag the owner; TEST result posts, driver mentions, everyone, navigation edits and sanctions remain suppressed. TEST readiness decisions do not automatically queue result publication. Keep generic simulation-ledger diagnostics distinct from validated producer-package readiness.

Acceptance must link source commit → webhook delivery ID → CM import acknowledgment → actual Discord jump URL, owner mention and visible buttons on the installed version. Test package-first/closure-first, draft/incomplete/no push, duplicate/restart, transport recovery and independent sequences. Let the owner click Open, then Close and confirm on the identified TEST round. Stop at Publish/Hold without publishing race results or creating a sanction. Mark the flow READY only after actual tagged-message/button evidence; offline tests and HTTP 200 are partial evidence.

## Read first

Read [PENALTY_SYSTEM.md](PENALTY_SYSTEM.md) for the current approved public penalty text. Preserve its native animated alert emoji. Keep the existing machine sanction keys and distinguish a no-action review decision from an applied sanction.

Read [DISCORD_RENDERING.md](DISCORD_RENDERING.md) for the mandatory shared writing engine and send/edit boundary. The reference code now includes native emoji serialization, late token-damage detection/repair and manual/TEST reuse. Apply it in the actual CM app; documentation/reference changes alone do not patch a local running bot.

Read this file, then OWNER_DECISIONS.md, CONSUMER.md, ANNOUNCEMENTS.md, CAROUSELS.md, STEWARDING.md and STEWARDING_WORKFLOW.md in full. Read [ACSM-Penalties-POST.md](ACSM-Penalties-POST.md) before implementing the ACSM adapter. Read schemas/sequence.schema.json, schemas/stewarding.schema.json and config/*.json for the data contract. Read [TEMPORARY_RESULTS.md](TEMPORARY_RESULTS.md) for the Saturday 19:30 CET temporary stage and its collection/delivery acceptance checks. PRODUCTION.md and EDITORIAL.md govern authored content. README.md identifies the reference validation commands.

OWNER_DECISIONS.md governs permissions, manual bans, owner finalization and publication approval. This handoff adds the native CM interface and assigns integration responsibilities. The local CM authorization rules below govern desktop actions. Keep the existing publication gates.

When working in a separate CM application repository, add this source URL and required-reading instruction to that repository's existing AGENTS.md or equivalent VSC project instructions. A file in this content repository is not automatically loaded by an editor working in another checkout. Preserve that application's existing instructions.

Canonical source: https://github.com/assetto-corsa-elite/ace-server-rules/tree/main/Championship%20Manager

## Authoring ownership — owner clarification

ChatGPT/Codex is the editorial producer: it analyses the source data, writes every post, designs/renders every poster and commits the finished publication packages. VSC implements the existing CM application's import, preview, scheduling, Discord delivery and stewarding functions. **Do not build or invoke a writing/poster-generation service in CM, and do not assign editorial production to VSC.** The repository tools used to produce images belong to ChatGPT's production workflow. The text renderer used by CM only resolves native identity/emoji bindings and serializes the supplied copy; it does not write or rewrite it.

CM may collect/export verified session and sanction data for the producer using the documented integration seam. If authored assets are missing or stale, show `Awaiting content producer`; preserve publication gates. Do not substitute locally generated text or posters. Ask the owner for any genuinely missing publication time. The full Results briefing has an owner-confirmed dependency instead: immediately after the same-round Practice Insights sequence completes delivery, not the separate 09:00 announcement.

## Responsibilities and boundaries

| Party/system | Owns | Must not assume |
| --- | --- | --- |
| ChatGPT/Codex content producer | Source-grounded analysis; English copy; posters and charts; identity tokens; ordered manifests, hashes and catalog updates; atomic content commits | Access to CM runtime, automatic generation outside an active session, or authority to invent steward decisions |
| VSC integration implementer | Inspect the existing CM application; connect this feed; build Post Results UI; persistent storage, workers, Discord interactions, ACSM adapter and deployment within that application's conventions | Editorial rewriting, invented results, invented API routes, duplicated entrant databases or report intake |
| CM runtime | Import/validate/cache; bind actual identities and channels; apply supplied numeric sanctions; track outstanding; show previews; enforce gates; schedule/send/resume; persist audit and delivery receipts | That a ready flag in GitHub alone grants publication or proves an ACSM update |
| Owner | Configure existing CM; finalize decisions, including zero penalties; review available package; approve/hold and control publication; manual bans | A new report-management process inside CM |
| League Stewards / Super Admins | Attribute already-decided sanctions; Super Admins may cancel sanctions | Owner-only review finalization or publication controls |
| MEE6 | Reports, evidence/intake and late-report handling | CM rebuilding or blocking on a new MEE6 report API |

This repository is the authored content feed, not the CM application source. VSC implements application code in the existing CM project. CM reads this repository; it does not require GitHub write permission. Never commit bot tokens, ACSM credentials, private channel configuration or private decision evidence here.

## Existing application inspection

Before coding, identify the existing left navigation framework, championship registry, ENTRANTS database and stable IDs, owner identity, authentication/role model, Discord client, persistence, background-job framework and actual ACSM editing mechanisms. Reuse these systems. Resolve concrete field mappings from application code rather than inventing names or endpoints.

Use existing championships as the authoritative tab source. Link each feed league_id to an existing championship ID explicitly. Never create a second championship/driver registry from the feed. Missing or ambiguous links are visible configuration issues.

## Navigation and championship scope

Add **Post Results** to CM's left sidebar. It must open a normal section of the existing application, not a Discord link or external placeholder.

Across its top, display one tab per existing championship using its current name. Update tabs when the championship registry changes. Use a scrollable accessible tab bar if needed. Preserve selection while navigating. An empty registry shows `No championships available`.

Within each championship, display these sub-tabs in this order:

| Sub-tab | Contents and main actions |
| --- | --- |
| Overview | Selected round; feed health; latest import; readiness blockers; deadlines; approval window; next publication; quick links to configuration and affected items |
| Sequences | Available packages and ordered message/poster previews; publication status and owner controls |
| Stewarding | Permanent-panel equivalent; attribute and cancel penalties; finalize round review |
| Penalty History | Searchable decision, cancellation, outstanding and manual-ban history |
| Publication History | Message-level delivery receipts, corrections, errors and owner-controlled recovery |
| Settings | Feed connection, championship mapping, Discord destinations and binding/permission status |

All queries and mutations must carry the selected championship and round explicitly. Changing a tab must not submit a draft or reuse another championship's selection. Mark a draft's original championship/round; require it to be reopened before submitting if context changed.

## Settings: fields the owner fills in

Reuse existing CM-wide fields and role bindings where available; show a link to them instead of requiring duplicate values. Keep inherited values visible. Per-championship settings are persisted in CM's private database.

| Field / English label | Requirement |
| --- | --- |
| Content repository | Default assetto-corsa-elite/ace-server-rules; read-only source |
| Branch | Default main |
| Content directory | Default Championship Manager |
| Championship mapping | Selected existing CM championship linked to feed league_id; required |
| Discord server | Existing guild selector or Guild ID field; required |
| Results channel ID | Default for ordinary sequences; required for those deliveries |
| Announcements channel ID | Race-day and three-message results announcement destination |
| Stewarding panel channel ID | Permanent Discord panel destination; optional if using CM-only stewarding |
| Sanction summaries channel ID | Destination for the existing per-case summary messages |
| Results-ready alerts channel ID | Required owner-tagged ready notification destination before its approval timer starts |
| Owner Discord user ID | Reuse the configured organizer identity; required to identify the owner in Discord workflows and tag the ready alert |
| League Stewards / Super Admins roles | Reuse actual guild role-ID bindings; never infer from display names |
| Sequence / message destination overrides | Select a known sequence, category or post ID and enter Channel ID; show inherited destination alongside override |
| Import refresh interval | Persist a bounded non-zero interval, default 300 seconds; manual Refresh now remains available |
| Automatic publishing | Owner-controlled switch, off on first connection; show missing prerequisites before enabling |

Provide Save settings, Test connection, Validate channels and Refresh now actions, with per-field errors and last successful check. Test operations must not send production posts or apply sanctions. A separate explicitly selected preview/test action may target a configured test channel and must show its destination first.

Verify channels exist in the selected guild, bot access, send/embed/attach permissions, emoji availability and applicable everyone permission. Validate action-specific permissions; do not ask for Administrator as a substitute. Preserve Discord IDs as strings.

Show resolved destinations for every message in a package. Freeze channel IDs and identity bindings once its delivery starts. Settings changes apply to unstarted deliveries; started deliveries require owner-controlled recovery to change destination.

A missing optional Discord steward panel must not disable the native Stewarding UI. A missing delivery/alert destination blocks only operations depending on that destination, with a named configuration error. Numeric sanctions accepted in CM must remain durable even if their Discord summary cannot yet be delivered; queue that summary separately and never repeat the numeric adjustment.

## Feed connection and readiness

Resolve main to one commit SHA. Fetch catalog, configuration, manifests, text and PNG assets at that same SHA. Download only the content subtree or requested files; avoid unrelated large video assets. Verify the complete snapshot using the existing contract and reference validator before accepting it. Retain the last valid snapshot when a new import fails.

Store last attempted/successful import, source commit, schema version and errors. Refresh now imports content, never publishes it. Respect API limits and conditional requests. Imported archived examples remain archived and cannot send on first connection.

Keep these states separate in the UI:

- Source state: draft, ready, archived or cancelled.
- Verification: valid, invalid, missing bindings, stale results or ACSM reconciliation required.
- Publication approval: awaiting owner, approved explicitly, approved by timeout or held.
- Delivery: scheduled, sending, partially sent, completed, failed or needs reconciliation.

Do not add unsupported states to the existing feed schema just to display runtime state. Store CM runtime states in CM's database.

If the post-race package is absent, show `Awaiting content producer`. If decisions/result fingerprints change, mark existing content stale and expose the required refreshed fingerprint/revision. VSC must provide a private integration seam or export of verified final data for the producer using the existing application architecture. Do not fabricate a live producer endpoint or promise autonomous AI regeneration as part of the feed reader. Publication stays blocked until a matching regenerated package is imported.

## Sequences and exact previews

Authored content must meet the current visual and editorial acceptance standard in EDITORIAL.md and PRODUCTION.md, including the per-poster production check. An import/hash check establishes integrity, not visual quality. The producer must rework list-dominated highlight/forecast/briefing posters and preserve necessary complete report tables. CM displays the supplied full-resolution assets and their direct/carousel treatment; it must not rebuild them as text lists, silently substitute simplified graphics or rewrite them. Preserve the canonical driver/checked tokens and everyone policy. Owner corrections are applied to the content in place, never narrated to the public as alias or correction explanations. Keep the existing owner controls and application architecture; this documentation update adds no new runtime gate or implemented UI claim.

Filter by round, phase, source status and delivery status. Each row shows championship, track, round, phase, sequence ID, revision, source commit, earliest release time with timezone, actual destination and blocker count.

Opening a sequence shows messages in manifest order. Each message displays:

- Category, order and stable post ID.
- Exact rendered English content, UTF-16 length and unresolved tokens/errors.
- Native mention targets and everyone notification policy.
- Direct poster thumbnails in attachment order, or a carousel with the exact screen labels and Previous/Next preview.
- Resolved destination and dependency status.
- For sent messages: Discord jump link, actual sent time and stored message ID.

Do not rewrite posts, summarize them, substitute invented pictures or change the order. Apply the canonical renderer and token bindings. Owner may request changes/hold from CM; content corrections normally return through a new producer commit. Avoid silent local edits that diverge from GitHub.

Owner controls: Approve now, Hold / request changes, Resume, Publish now, Retry failed delivery and Replay archived sequence. Only enable actions valid for the current state. Publish now changes timing only; it cannot bypass review, numeric verification, content freshness, dependency, permission or approval gates. Replay is explicit, shows a destination/notification preview and creates a deliberate new delivery identity. Ordinary retries keep the original identity.

Display the existing practice, forecast, full briefing, race-day announcement and post-race stages. Use Friday 19:30 CET as the review reminder/earliest pre-race release, race-day 09:00 CET for the approved short announcement, and owner CM round closure for final-results release. Sunday 23:00 CET is only the planning deadline. The full briefing follows completed same-round Practice Insights delivery immediately, with no independent clock time. Consume its actual requires_sequences prerequisite; scheduled_at remains only the earliest release timestamp. Use the manifest offset as authority; do not silently reinterpret CET as summer time. Discord copy uses Unix timestamps.

## Native CM sanction workflow

Every stewarding action must be usable in CM without clicking a Discord panel or sending a Discord command. The optional permanent Discord panel and CM forms are two front ends to the same backend transactions and history.

Stewarding opens on the selected championship/round with a decision table showing driver, incident, reason, every sanction component, actor, timestamp, numeric application state and cancellation state. Show owner-only Finalize review and explicit No penalties controls with current blockers. A steward's Apply accepts a decision bundle; it does not finalize the whole round.

**Apply a penalty** opens this wizard:

1. Select driver from current championship ENTRANTS. Display in-game name, team and linked Discord identity. Handle refreshed entrants and retain historical identities.
2. Select incident type from config/stewarding.json, in its exact current order: Unsafe race start leading to a crash; Squeezing a driver; Divebombing; Blueflag infraction; Weaving (multiple defense moves); Brake checking; Unsafe pit exit into drivers; Unsafe track re-entry into drivers; Any unnecessary reckless move leading to a crash; Flipping @Vern7 upside down against his consent. Preserve historical labels. The last label is intentionally humorous; menu text does not trigger a Discord mention or select a sanction automatically.
3. Select sanction: 5 seconds; 20 seconds; 10 points deduction; 1, 2 or 3 outstanding penalties; Round ban; League ban; Servers and Discord ban.
4. Require Reason for outstanding and all bans. Require affected-round/scope for bans. Native CM uses a labelled text field equivalent to the Discord modal.
5. Show bundle preview with driver, round, incident(s), reasons and projected effects. Add another penalty returns to incident/sanction selection for the same driver/case. Allow combined seconds, points and outstanding.
6. Warn about previously treated matching cases. Require acknowledgement to continue a deliberate additional decision. Apply commits once, rechecks the revision and applicable authorization for the calling interface, and displays verified or pending/error state.

**Cancel a penalty** is Super Admin-only:

1. Select driver, including retained historical identities.
2. Select exact active decision/component with round/date, value, reason, case ID and status.
3. Enter required Reason for cancellation.
4. Preview reversal, outstanding effects and affected unpublished/published results.
5. Apply appends the cancellation, reverses applied numeric effects exactly once and verifies ACSM read-back. Keep the original event and cancelled label.

Native forms call the same service as Discord handlers. They must not simulate Discord clicks, duplicate application logic or require a Discord summary message ID as the decision's primary key. Show success in CM immediately after durable acceptance, then update verified application status asynchronously.

Outstanding threshold/reset, surplus, completed maximum history and manual ban handling follow OWNER_DECISIONS.md. Show active counter X/3, Max outstanding reached X/2, relevant history and manual enforcement status. Execute authorized round and league bans via the existing Blocklist workflow on the schedule in [ACSM-Penalties-POST.md](ACSM-Penalties-POST.md). Practice is permitted before the round-ban window. Servers and Discord ban keeps its manual enforcement workflow.

## Histories

Penalty History filters by championship, round, player, incident, sanction, actor, date and active/cancelled state. Show reasons, original/cancellation links, exact before/after changes, verified ACSM receipts, outstanding cycles and manual enforcement notes. Never delete audit events. Super Admin cancellation is accessible from a selected history row through the same required wizard.

Publication History filters by championship, round, sequence, destination and state. Show each attempted/sent message, source revision/commit, approval method, owner/timer events, timestamp, retry state, failure detail and Discord link when known. Owner can reconcile ambiguous deliveries and apply tracked corrections. Editing an already delivered message does not send another everyone ping.

Do not mix public publication assets with private stewarding reasons/evidence. Native history uses the existing private CM persistence and access controls, not a public GitHub dump of private data.

## Local CM and Discord permissions

**Local CM desktop.** The owner operates CM on their own PC. Actions initiated from the local desktop application, including Post Update, Apply, Cancel and publication controls, must work without `!cm-auth`, Discord login, or Discord identity verification per action. Remove the `!cm-auth` command and all dependencies on it in CM. This rule applies only to actions initiated from the local desktop application. An incoming Discord interaction or a remote request must never be treated as local based on a caller-supplied flag or ID. Keep the existing workflow gates and record local actions as local CM actions in the audit history.

**Discord.** For each button or command interaction, including final Apply after a draft, use the actual Discord actor ID and bound guild role IDs to enforce the workflow permissions below. Never use the bot token or a caller-supplied ID as proof of the Discord actor's identity.

| Action | Owner | League Stewards | Super Admins |
| --- | --- | --- | --- |
| Apply penalty | Only when existing steward/admin authorization also applies | Yes | Yes |
| Cancel penalty | Only when Super Admin authorization also applies | No | Yes |
| Finalize review; publication approve/hold/resume/replay | Yes | No | No |
| Configure destinations | Yes, through existing CM settings access | No | No |
| Private history access | Existing CM authorization | Existing authorized steward scope | Existing authorized admin scope |

A shared Discord panel must keep drafts bound to their initiating actor. Bind native drafts to their local CM session and championship/round. In Discord, losing a role invalidates later mutations even if the form was already open. Viewing a button is never authorization. No voting or self-case restriction is added.

## Owner closure and final-results release

Implement the current SCHEDULE.md and OWNER_DECISIONS.md rule: owner-only **Close Stewarding Review** in CM for the selected championship, round and current review revision. Closure establishes final-results eligibility, including zero penalties; the separate owner Publish/Hold decision is still required. Reuse the same backend for a Discord equivalent if present. Applying a sanction or reaching Sunday evening does not close the round. Remove the older 3,600-second auto-validation path and any pending timer for this workflow.

After closure, verified numeric application, matching ChatGPT-authored content and the notification's owner Publish decision, start the ordered final sequences without another hour wait. If verification/content is missing, preserve the closure for that review revision and show its actual blocker. A changed review/result revision invalidates closure and content; require renewed explicit closure for that revision. Persist closure and publish state, avoid duplicates on restart, and enforce owner authorization server-side. Ready notifications require a separate owner Publish/Hold decision; they never start silent auto-publication.

## Delivery requirements

Reuse the consumer contract for ordered sending, pinned snapshots, stable delivery keys, nonce use, leases, rate limits, receipts and ambiguous-send reconciliation. Resume only from durable state after restart. Preserve the three-message results announcement and its real link to the first full-results message. Public poster carousels use persistent handlers and update the same message; protected individual/team and practice posters remain direct.

When CM is stopped, no delivery worker runs: display overdue work and resume safely on restart. This feed does not supply external unattended generation or an always-on CM host.

## Required acceptance evidence from VSC

Before reporting completion, provide the changed CM files, actual source-to-existing-app mappings, configuration instructions and the checks performed. Separate local preview checks from actual Discord and ACSM verification.

Verify at least:

1. Post Results sidebar item, live championship tabs and all six scoped sub-tabs.
2. Owner enters channel IDs, validates destinations and sees exact ordered text/poster previews.
3. First import lists historical archives without publishing them; malformed imports retain the prior valid snapshot.
4. Native Apply and Cancel work without Discord interaction, with shared history and no repeated numeric writes.
5. Post Update and other local CM actions work without `!cm-auth` or Discord login. Discord handlers reject unauthorized users, recheck role removal before final Apply, and keep drafts bound to their initiating actor. Repeated clicks and restart do not duplicate effects.
6. Combined sanctions, threshold resets, cancellation and ban states are correct, including scheduled Blocklist enforcement and expiry, restart recovery, overlapping bans and practice access before the round-ban window.
7. Owner can finalize zero penalties and hold/approve from CM; timer responds to CM and Discord decisions and survives restart.
8. Stale results or failed ACSM writes block release; updated verified content invalidates prior timer/approval.
9. Actual ordered test delivery, real announcement jump link, permitted mentions only and working persistent poster navigation.
10. Recovery from partial delivery, ambiguous send and post-publication corrections preserves message identities and audit history.

Use a controlled non-production destination and fixture data for initial tests. Numeric ACSM live writes must be based on actual authorized decisions; do not create fake penalties in production to test the adapter. Document unavailable live verification honestly and expose its blockers in CM.

## Temporary results integration

Implement the dedicated `temporary_results` phase/category from [TEMPORARY_RESULTS.md](TEMPORARY_RESULTS.md) using the existing ACSM fetch, import, bindings, worker and delivery ledger. Show its Saturday 19:30 CET time, source-session completion and temporary status separately from final-review readiness. It has one message and one direct PNG; everyone is authorized on that message. No points, final-review prerequisite or one-hour final-approval window applies to it. Preserve all final-stage gates. Compute the following Sunday 15:00 CET `<t:UNIX:R>` report deadline for each round, include the configured usual report-channel URL, and state that final results are posted Sunday evening without guessing an exact hour. Upgrade accepted schema categories and exercise the contract's real TEST delivery checks before claiming activation. Repository delivery alone is not a running CM worker.

## Required native-token rendering fix

Follow DISCORD_RENDERING.md for every CM create/edit path, including all result stages, briefings, announcements, manual export and carousels. Remove transforms that strip underscores or escape serialized native tokens; the observed `<:d:1421989163456004306>` must serialize as the bound `<:d_:1421989163456004306>`. Use `render_template`/`native_emoji` and the final content boundary with expectations retained from canonical rendering. Reject unknown IDs or damaged delimiters. Reuse TEST suppression and driver bindings. Repair known affected messages through the existing ledger without recreating posts or pinging users/everyone. Verify published create and edit results in the TEST destination; an editor preview is insufficient. Preserve existing architecture, permissions and delivery gates.


## Shared poster engine — mandatory

Read [POSTER_ENGINE.md](POSTER_ENGINE.md) to understand the producer’s supplied posters and acceptance requirements. ChatGPT uses `tools/posters.py` with `config/posters.json` in its production workflow. VSC/CM imports the resulting assets; it must not take over poster generation. Apply the approved Temporary Results design across stages: real skins, data-bearing graphical compositions, restrained exact tables and different original track views between sequences. Retain the round's view-usage state and source registry. Follow the role/data contracts and inspect every final PNG; a generated sidecar starts pending and is not an automatic visual approval. Preserve full-field reports, poster counts, post nomenclature and publication gates. The historical Portimao example is reproducible but is not an automatic delivery package. Actual CM worker integration remains in the CM application.


## Current integration completion checklist

Implement these changes in the actual CM application, reusing its existing architecture. First inspect what is already implemented and complete only missing or incorrect paths; feed documentation does not establish runtime completion.

1. Import the latest main snapshot at one resolved commit; read this handoff and its required source documents, including DISCORD_RENDERING.md, TEMPORARY_RESULTS.md, POSTER_ENGINE.md and PENALTY_SYSTEM.md.
2. Route the serialization of supplied text in create/edit, manual and TEST paths through the shared renderer/final boundary. This is Discord markup/binding handling, not editorial writing. Verify the native d_ marker, animated alert emoji where used, driver bindings and stage-specific everyone policy in an actual published TEST message, including after editing it. Repair known affected messages by ledger ID with mentions suppressed.
3. Import and display ChatGPT-produced PNGs without rebuilding them. Preserve their direct/carousel presentation, complete reports and required image counts. The producer owns role profiles, actual skins/track sources, view rotation, graphics and visual acceptance.
4. Implement the Saturday 19:30 fixed-CET temporary phase: collect completed qualifying/race results for the selected round; one post plus one direct temporary poster; complete driver/team finishes without points; next Sunday 15:00 CET Unix-relative report deadline, usual report link and Sunday-evening final notice. Preserve the separate final-review gates.
5. Reconcile the native and Discord stewarding interfaces, penalty application/cancellation, cumulative outstanding history and ACSM readback with the existing workflow. Use the approved public wording without inventing automatic judgments or enforcement receipts.
6. Run the reference checks and actual CM integration tests. Exercise scheduler/restart/delivery-ledger recovery without duplicate publication or penalty application. Use the configured TEST destination for authorized integration delivery, not production channels.
7. Report implemented files, tests, observed published create/edit evidence, deployment status and any concrete remaining blocker. Claim active automation only after its worker, schedule, bindings and delivery checks are verified. Follow the CM application's existing deployment authorization and owner publication gates.


## Confirmed full briefing dependency

Owner timing: “briefing est après sequence practice insights.” In this feed, use the same league/round's actual `pre_race` sequence as the prerequisite. ChatGPT records its real sequence ID in the briefing manifest's existing `requires_sequences`; do not fabricate an ID or cross a round/league. Keep the schema-required timezone-aware `scheduled_at` as an earliest release aligned to that prerequisite, with no added delay. CM releases the briefing only after all prerequisite messages/attachments are durably recorded complete. Partial, failed or missing delivery blocks it and must resume through the ledger. The separate race-day announcement remains 09:00 CET. Existing archived/draft fixtures are not rescheduled by this cadence clarification.


## Owner follow-up — 2026-11-29: grouped readiness and round review

This section records the owner's latest requested implementation checks. It is a work order, not evidence that the running CM implements them. First report the existing implementation, tests, installed binary and concrete gaps; reuse completed work rather than rebuilding it.

### Four owner-facing publication groups

Present four major groups, while retaining existing manifest IDs, phases, per-message ordering and dependency contracts:

| Group | Existing content covered | Timing authority |
| --- | --- | --- |
| Practice Highlights | Same-round pre_race Practice Insights/Highlights followed by Forecast | SCHEDULE.md: Friday 19:30 fixed CET earliest, explicit approved pre-race pack |
| Pre-race Briefing | Full briefing plus its separately scheduled short race-day announcement | Full briefing after completed same-round pre_race; short announcement on actual race day 09:00 fixed CET |
| Temporary Results | Temporary Results post and direct poster | Saturday 19:30 fixed CET; completed qualifying/race source verification; independent of final review |
| Final Results | Qualifying Report through the three-message Results Announcement | Explicit current-round review closure, verified penalties/results and matching authored assets |

Grouping must not cause the race-day announcement to send alongside the full briefing. Preserve all existing schedule offsets and dependencies.

For every group, import every authored sequence, post and asset at one pinned source commit. Show content readiness separately from timing eligibility, owner authorization, dependencies and delivery status. Explain missing/stale assets or incomplete source data explicitly.

When a newly authored group/revision is available and validated, send an owner-tagged Discord readiness notification in the configured alerts destination: group, championship, round/date, source revision, exact included sequences/posts, current blockers, earliest release and the actual CM preview link or stable ID. Never invent a preview URL. Include owner-only Publish/Approve and Hold controls (equivalent Yes/No). Holding must persist and must never publish through silence. Approval cannot bypass time, pre-race source approval, ACSM verification, closure or dependency gates.

Reuse source-side editorial approval of the same unchanged pre-race pack; do not impose another editorial validation cycle. Discord Publish/Hold is the distinct delivery authorization. For Final Results, Close Stewarding Review establishes eligibility only. After valid same-round closure and complete current content, send the owner-tagged Publish/Hold notification. Publish never bypasses remaining verification, timing or dependency gates; no timer substitutes for it.

Persist group/revision notification identity and message ID. Edit/reconcile the existing notification on amendments and retries; no repeated owner ping or duplicate alert for the same revision after restart. New content/review revisions invalidate affected approvals according to existing contracts.

### Producer-to-CM availability signal

After ChatGPT commits a complete validated authored package, the push workflow described in this document requests authenticated pinned import automatically. Configure and verify its HTTPS relay, secrets and installed CM receiver before calling it active. Retain bounded refresh as fallback. An Actions run is not a received delivery: record its ID, CM acknowledgment/import SHA and Discord receipt separately. A signal never authorizes publication or ACSM mutations.

ChatGPT remains the author. CM imports finished text/posters and does not generate substitutes. Scheduled authoring requires a separately verified execution arrangement; a feed reader alone does not make ChatGPT run at future times. Verify any existing reminder/production arrangement before claiming timely autonomous authoring.

### Permanent Stewarding panel and existing ENTRANTS source

Verify the actual configured permanent panel and durable guild/channel/message binding, persistent handlers after restart, and controlled missing-panel repair. It must expose Apply a penalty, Cancel a penalty, and owner-only Close Race Review (equivalent backend action: Close Stewarding Review).

Verify every current incident and sanction choice against PENALTY_SYSTEM.md, config/stewarding.json, OWNER_DECISIONS.md and STEWARDING_WORKFLOW.md. Check combined seconds/points/outstanding, threshold/reset and ban handling, required reasons, cancellation and verified ACSM read-back. Do not create real penalties to test.

Use the existing CM ENTRANTS database and refresh pipeline as the sole authoritative entrant registry. Document actual database/adapter mappings, stable driver keys, aliases, Discord bindings and championship/round membership. Check current freshness and selection/search/pagination. Do not clone entrants into a parallel registry; retain historical identities without duplicating a driver on rename.

Close Race Review must offer explicit championship/round selection and show the target round/date, all assigned sanctions, pending/failed/ambiguous numeric operations and content state before confirmation. Bind owner authorization and closure to that exact review revision under the existing round lock. Include a zero-penalty closure. Accepted closure may remain waiting for ACSM verification or matching content, but never release finals until every required numeric operation is reconciled and verified. Amendments invalidate affected closure/content. Concurrent clicks and restart must not duplicate effects or final release.

### Required proof before completion

Provide a matrix for each latest request: existing/completed, missing/incorrect, changed files, meaningful tests, installed build and observed runtime evidence. Verify schedule eligibility, all four readiness notifications/controls, actual source import acknowledgements, entrant updates, round selection/zero-penalty closure, failed ACSM operations, amendments, restart and duplicate prevention. Distinguish fixture tests, real read-only checks and actual TEST Discord delivery. Preserve the configured TEST isolation; do not publish production posts or apply fake production penalties for verification. Follow existing authorized build/install/restart instructions and verify local, web and executable versions agree. Investigate the previously reported approximately 153-second preview response rather than treating it as a passed usability check.
