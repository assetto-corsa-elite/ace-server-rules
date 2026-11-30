# Championship Manager

**Current scheduling and approval authority:** read [SCHEDULE.md](SCHEDULE.md). Its owner-confirmed timings and explicit validation/round-closure gates supersede older scheduling or timeout wording.
ACE publication feed for Championship Manager. ChatGPT/Codex authors the posts and posters here. CM reads the feed, shows the available sequences in its UI and delivers their messages to Discord in order.

## Required VSC implementation handoff

Start with [VSC_INTEGRATION.md](VSC_INTEGRATION.md). It assigns responsibilities and specifies the native **Post Results** section: existing championship tabs, sequences, stewarding, penalty/publication histories and owner configuration. Both native CM and Discord actions use the same persistent backend. Read this guide before implementation.
Its [GitHub publication to owner notification](VSC_INTEGRATION.md#github-publication-to-owner-notification--current-process) section is the single setup and diagnostic entry point for push/webhook import, TEST destinations, retries, round closure and Publish/Hold. A committed workflow is not proof of an active relay or received Discord tag.

## Entry point

| Item | Repository path |
| --- | --- |
| Machine catalog | `Championship Manager/catalog.json` |
| Publication cadence | `Championship Manager/config/publication.json` |
| Stable driver identities | `Championship Manager/config/identities.json` |
| Checked custom emoji | `Championship Manager/config/emojis.json` |
| Sequence contract | `Championship Manager/schemas/sequence.schema.json` |
| Consumer integration contract | [CONSUMER.md](CONSUMER.md) |
| Editorial and visual requirements | [PRODUCTION.md](PRODUCTION.md) |
| Reference validator and renderer | [tools/feed.py](tools/feed.py) |
| Shared poster engine and design contract | [POSTER_ENGINE.md](POSTER_ENGINE.md) |
| Poster role profiles | `Championship Manager/config/posters.json` |

Repository: `assetto-corsa-elite/ace-server-rules`, branch `main`.
Read `catalog.json` at a resolved commit SHA. Fetch every manifest, text and attachment from that same SHA. Paths inside manifests are relative to this directory.

## Publication sequence

1. Friday 19:30 CET: ChatGPT presents the complete pre-race pack here. After explicit owner approval, publish Practice Highlights then Forecast, with 19:30 as earliest release.
2. Pre-Race Briefing, immediately after the same-round Practice Insights sequence has finished delivery.
3. Temporary Results, Saturday at 19:30 CET: one post and one direct PNG, no points, pending review, with Sunday 15:00 CET report countdown and Sunday-evening final notice. See [TEMPORARY_RESULTS.md](TEMPORARY_RESULTS.md).
4. Qualifying Report, Race Results, Stewarding Review, Race Insights, Driver/Team Standings and Next-Round Forecast, available after verified final stewarding by Sunday 23:00 CET; publication starts only after explicit owner closure of the current round review in CM and verified final-content readiness.

Each sequence carries an explicit timezone-aware `scheduled_at`. The Friday/Sunday settings guide production; they do not create missing content. The full briefing has no independent clock time: it follows completed Practice Insights delivery through requires_sequences. Its scheduled_at is an earliest release timestamp, not a substitute for that dependency.

## Available content

Four historical Nordschleife Round 4 sequences are included: the pre-race briefing, the post-race package and the two announcement examples. They contain nine structured text templates and fourteen unique PNG posters, including the corrected Portimao forecast with its team section.

Their status is `archived` because they were already delivered for manual publication in this conversation. CM lists them in its archive view and excludes them from automatic delivery. Historical rendering now uses stable mention tokens and structured sections. Race figures, supplied review decision and posters remain grounded in the delivered source packages.

The Portimao Round 5 temporary package is source `ready` and listed in the catalog. CM must implement the new phase and satisfy runtime bindings/delivery checks before actual automation is active. Historical archives and TEST drafts retain their statuses.

## Local verification

Requires Python 3.10 or later. Run from the repository root.

```bash
python "Championship Manager/tools/feed.py" validate
python "Championship Manager/tools/feed.py" list
python "Championship Manager/tools/feed.py" plan --now 2026-11-29T20:00:00+01:00
python -m unittest discover -s "Championship Manager/tests" -v
```

The reference program validates hashes, UTF-8, templates, schedule metadata and order. `render` resolves tokens from a CM-produced binding file and prints a Discord content payload. It has no Discord sending code. CM integration, its UI, driver mapping and delivery worker are the next implementation step.

## Update protocol

ChatGPT/Codex adds source-grounded text and PNG assets, updates file SHA-256/byte sizes, then updates the manifest and catalog. The entire update lands in one commit. Stable sequence and post IDs survive revisions. CM keeps its delivery ledger in its own persistent database.

Code and configuration changes to CM itself belong in the later integration work. Discord tokens, credentials, guild/channel IDs and private driver database exports belong in CM's local configuration.

## Announcement routing

See [ANNOUNCEMENTS.md](ANNOUNCEMENTS.md) for race-day announcements at 09:00 CET, the three-message post-results announcement, channel ID configuration and the exact everyone policy. All other sequences use Results.

## Audit and implementation status

[AUDIT.md](AUDIT.md) distinguishes repository checks from pending producer scheduling, CM integration and real Discord acceptance tests. Text can be detailed; short sentences, line breaks and readable list structure are required.

## Editorial direction

[EDITORIAL.md](EDITORIAL.md) defines distinct roles for each post, a round-specific storyline, whole-field and team coverage, contextualized statistics and sharper, varied humour. Detailed content is retained through readable structure and successive messages.

See [CAROUSELS.md](CAROUSELS.md) for native embed poster viewers, persistent Previous/Next navigation and the categories whose posters remain directly visible.

## Stewarding Review

Apply [STEWARDING.md](STEWARDING.md): add a text-only review after Race Results, include its condensed decisions in the announcement, and gate all post-race release on organizer-supplied decisions plus verified ACSM numeric adjustments and refreshed publication data. Preserve the durable decision history.

## Automated steward workflow

[STEWARDING_WORKFLOW.md](STEWARDING_WORKFLOW.md) specifies Sunday 15:00 CET report cutoff, Sunday 23:00 CET finalization, the role-authorized permanent panel, ENTRANTS-backed sanction wizard, automatic verified ACSM application and organizer-tagged results-ready notification. This deadline replaces the prior Sunday 20:00 rule for future live results.

## Authoritative owner decisions

[OWNER_DECISIONS.md](OWNER_DECISIONS.md) supersedes earlier recommendations on review finalization, publication control, cancellation, MEE6 report scope, manual bans and explicit owner round closure. Apply those decisions before implementing this workflow.

## Complete manual TEST package

[TEST/README.md](TEST/README.md) documents the complete Nordschleife test: 5 draft sequences, 13 messages and 17 unique PNG posters, including the authorized event Practice snapshot. Open [all texts and posters](TEST/PREVIEW.md). Use the dedicated TEST renderer and CM's configured TEST destination; automatic delivery remains disabled.


## Poster production

Use [POSTER_ENGINE.md](POSTER_ENGINE.md) and `tools/posters.py` for the shared Temporary Results visual system. It provides 18 stage profiles, verified source assets, real-track view rotation, proportional charts and private visual-review sidecars. Pillow is required only for this producer and its tests. A reproducible historical five-poster Portimao bundle is in `examples/portimao-poster-design/bundle.json`; it is not in the publication catalog.


## Owner clarification: production versus delivery

ChatGPT/Codex writes the posts and produces the posters. VSC implements CM’s import, preview, scheduling, Discord delivery and stewarding; it does not author, rewrite or regenerate the publication content. `tools/posters.py` is a tool for ChatGPT’s production workflow. CM’s shared text renderer only binds identities/emojis and serializes the supplied copy. Missing/stale content returns to the producer; missing publication times must be requested from the owner. This clarification overrides any earlier wording implying VSC/CM should become a content generator.
