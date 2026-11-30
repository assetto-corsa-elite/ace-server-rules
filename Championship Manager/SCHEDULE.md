# Confirmed sequence schedule and owner gates

This is the current owner-confirmed schedule. It supersedes earlier clock times, the separate Saturday briefing reminder and the old one-hour final-publication timeout. All named hours use fixed **CET (UTC+01:00)**, including summer; encode each concrete manifest timestamp with its explicit offset.

| Stage | Timing and release condition |
| --- | --- |
| ChatGPT reminder / full briefing presentation | Friday 19:30 CET, here in ChatGPT. Present the full briefing and all pre-race copy/posters before any of them is published; accept owner additions and obtain explicit approval. |
| Practice Insights / Highlights | Friday 19:30 CET at the earliest, only after that explicit approval. Later approval means later availability; never assume approval at the clock time. |
| Forecast | Immediately after Practice Insights in the pre_race sequence. |
| Full Briefing | Immediately after completed same-round pre_race delivery, using requires_sequences. It shares the approval above; no separate briefing publication hour. |
| Race-day briefing announcement | Actual race day, 09:00 CET. A shorter version of the important approved briefing elements, with its two related posters. Approval of the presented pre-race pack covers this prepared short announcement; no separate Saturday reminder/second approval cycle. Missing approval blocks publication. |
| Temporary Results | Saturday 19:30 CET: one post, one direct PNG, complete provisional driver/team finishes, no points, pending review. Independent of final review closure. |
| Qualifying Report | Sunday evening workflow, triggered only by the owner explicitly closing the current round review in CM Stewarding and verified final-content readiness. No fixed publication hour. |
| Race Results | After Qualifying Report. |
| Stewarding Review | After Race Results. |
| Race Insights | After Stewarding Review. |
| Driver & Team Standings | After Race Insights. |
| Next-Round Forecast | After Standings. |
| Results Announcement | Three messages, after complete final-results delivery. |

The normal reports cutoff remains Sunday 15:00 CET. Sunday 23:00 CET remains a planning/finalization deadline only. Neither deadline closes the review or publishes content. Do not move final results to Saturday; the Saturday 19:30 slot belongs to Temporary Results.

## Pre-race safety gate

ChatGPT authors all copy/posters and presents the complete pack here, including the shortened announcement derived from the full briefing, before publication. The owner may add or correct information. Apply additions in place, show the corrected version and obtain explicit confirmation. Keep the affected phases `pre_race`, `pre_race_briefing` and `race_day_announcement` in draft until this happens. One actual confirmation of the presented pack can approve each of its manifests; no duplicate validation question is required.

A ready protected manifest requires owner_approval with mode=explicit_owner_confirmation, revision, approved_at and content_sha256 from tools/feed.py:owner_approval_fingerprint. This covers the full manifest excluding only owner_approval and status, including text/asset hashes, IDs, scheduling and prerequisites. Record the receipt only after real owner confirmation; computing a fingerprint is not approval. Any content/revision change requires review and a matching new receipt. Archived/draft fixtures remain historical and do not become live automatically.

CM verifies the gate on import and before delivery, preserves its private approval audit and uses actual completion records for dependencies. A future timestamp, a ready flag alone, silence or a timer cannot substitute for approval. Code validates the source receipt and its version binding; it cannot independently authenticate a conversation decision. The producer records the real confirmation, and VSC must implement the CM runtime checks in the existing app.

## Final-results safety gate

Only the owner's explicit **Close Stewarding Review** action, for the current league/round/review revision, makes final results eligible for readiness. An individual penalty application is not round closure. Include zero-penalty reviews. Once complete current content and verification are available, CM tags the owner with **Publish / Hold**; only Publish authorizes delivery. No timeout, clock time or silence authorizes publication. See the [single webhook/process entry point](VSC_INTEGRATION.md#github-publication-to-owner-notification--current-process).

Keep verified ACSM adjustments, refreshed official snapshots and matching ChatGPT-produced final assets as prerequisites. If they are missing/stale, retain the closure for its exact review revision and show the real blocker; do not fabricate content or release early. Changes to the review/results invalidate its old closure and dependent content. Resume idempotently after readiness/restart and announce only after complete delivery. The existing source review checks do not prove that CM has actually recorded an owner closure: VSC must enforce and audit this runtime gate.

## Reminder state

The recurring ChatGPT reminder is Friday 19:30 CET. The former separate Saturday reminder is disabled because the short 09:00 announcement uses the already-approved briefing pack. Reminders themselves do not post to Discord, approve content or close reviews.
