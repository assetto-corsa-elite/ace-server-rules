# Saturday temporary results — producer and CM contract

**Current scheduling and approval authority:** read [SCHEDULE.md](SCHEDULE.md). Its owner-confirmed timings and explicit validation/round-closure gates supersede older scheduling or timeout wording.
This stage is authorized by the owner. It adds a single **TEMPORARY RESULTS** post with one direct PNG every **Saturday at 19:30 CET (UTC+01:00)**, before race review and final results. This repository provides the source package, cadence and reference validation. The actual collection/delivery worker must be implemented in CM; committing this contract does not activate that worker.

## Content and presentation

| Item | Requirement |
| --- | --- |
| Phase and category | `temporary_results`; separate from `post_race` and `results_announcement` |
| Destination | Existing Results channel; normal owner-configured override may apply |
| Composition | Exactly one text message plus one directly visible PNG; no carousel or follow-up message |
| Qualifying | Qualifying result summary in the text, complete qualifying order/times on the poster |
| Race | Complete temporary driver classification, official time/gaps or lap deficits |
| Teams | Driver finishing places grouped by the team recorded for this event; no invented aggregate team ranking |
| Scoring | No driver/team points, points predictions or updated championship standings in text or image |
| Status | Prominent `TEMPORARY RESULTS`, `pending race review`, and warning that classification may change, in text and poster |
| Reports | Link the usual report channel and use the correct following Sunday's 15:00 CET deadline in a Discord relative timestamp |
| Final notice | `Final results will be posted Sunday evening.` Do not invent a precise evening hour or countdown to an unspecified hour |
| Nomenclature | Canonical driver tokens, actual guild `d_` emoji, thematic emoji/bold section headings; everyone on this one temporary post |

Reports channel: https://discord.com/channels/1276983338774695987/1462477538378125558

For the Portimao race on Saturday 28 November 2026, reports close at **2026-11-29T15:00:00+01:00**, Unix **1795960800**, rendered as `<t:1795960800:R>`. Generate a fresh deadline from each event's race date; never reuse this example's timestamp in later rounds. Fixed CET is the authority, consistent with the owner's wording; do not silently switch this cadence/cutoff to CEST.

The approved visual direction is the Portimao poster: actual podium car imagery, a proportionate top-three gap comparison, full qualifying-to-race rank flow, and paired team finishing-place marks. Keep temporary status prominent. Follow EDITORIAL.md; complete classifications are necessary exact data, not permission to replace the graphic with stacked lists.

## Source collection and validation

At the due time CM checks the selected championship/round/event through its existing ACSM connection. Fetch both **completed** qualifying and race exports and the event's driver/team identities. Match championship, event, circuit/layout, race day and session types. Do not use the server's new live track as the round identifier after the event has ended. No session deletion or server restart is required.

The producer pins the source URLs, SHA-256 values, timestamps, completed-session flags and sanitized public classifications in a `temporary_snapshot`. Its reference is hashed in the manifest. Do not publish raw GUIDs, credentials or private moderation data in this feed. CM must establish completion from the real event/Results state; a producer-written boolean does not establish an unobserved remote state.

If either export is absent, incomplete or belongs to another event, keep this stage waiting with a named blocker and retry with bounded backoff using the existing worker. Never substitute a previous round or fabricate a partial classification. If new completed source data arrives after the earliest release, prepare/import the matching checked package before sending.

Use the actual event's team membership. Preserve official result ordering across different lap counts; do not sort the race only by total time. Do not infer retirement causes, fault or sanctions from lap counts/contact records. Resolve aliases internally and tag the canonical identities without narrating corrections.

## Separate temporary delivery from final review

`race_review_complete=false` is required on this phase. It has no final-review reference and no dependency on a final-results sequence. The normal automatic-publishing setting, actual channel/identity/emoji bindings, permissions, verified source availability and integrity checks still apply. The owner's authorization covers this recurring temporary stage; do not impose the final-review closure gate on it.

The existing final-results gate remains fully applicable to `post_race` and `results_announcement`: owner-finalized review, verified numeric application, refreshed source/content and the existing publication approval mechanism. Temporary publication applies no sanctions and changes no championship points. Sunday evening is the public final-results window, not permission to release an unfinished review; surface a blocker to the owner if that window cannot be met.

Reuse the existing persistent delivery ledger, destination lease, stable key and nonce. One championship/round has one temporary message identity. Normal refresh/retry must not resend it or repeat everyone. Acknowledged sends persist the actual message ID. Ambiguous sends require reconciliation before retry.

After restart, catch up an eligible unsent package only while it is still relevant. If that round's final-results sequence has already been delivered, mark the temporary job superseded in CM and do not send it afterwards. Keep its source and any original receipt as history. Final publication has its own identity and must not be blocked by a temporary delivery failure.

## Portimao package and VSC acceptance

Canonical package: `sequences/league-04/round-05/temporary-results/sequence.json`, source ID `league04-r05-temporary-results`. It uses the fifth competitive round in the existing season order after Nordschleife R4. The source snapshot records the differing ACSM event label privately as source context; public copy simply says Portimao.

Upgrade CM's accepted phase/category definitions and reference validation before importing this catalog revision. Unsupported versions must retain the last valid snapshot rather than dropping the new stage or guessing its meaning. Source `ready` is not proof of running CM automation or a sent Discord message.

Before claiming live activation, VSC must verify: Saturday 19:30 CET eligibility; both sessions completed and tied to the same event; correct following-Sunday countdown; exact channel link; one message/one direct PNG; complete driver/team results without points; native tags/emoji/everyone; final-review independence; missing sources/bindings; restart, duplicate clicks and ambiguous sends; and suppression after final delivery. Use the configured TEST destination for send verification, following TEST mention suppression there. Report live worker/delivery evidence separately from offline feed checks.
