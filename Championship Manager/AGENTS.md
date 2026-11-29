# Championship Manager feed

**Current scheduling and approval authority:** read [SCHEDULE.md](SCHEDULE.md). Its owner-confirmed timings and explicit validation/round-closure gates supersede older scheduling or timeout wording.
**Required for VSC/CM implementation:** read [VSC_INTEGRATION.md](VSC_INTEGRATION.md) first and follow its required reading order. Build native CM actions and Discord actions on the same backend. Preserve the producer/integrator boundary.

Read README.md, PRODUCTION.md CONSUMER.md and ANNOUNCEMENTS.md before preparing or updating a sequence.

- Author the actual English posts and PNG assets here. CM consumes them through catalog.json.
- Retain stable sequence/post IDs across revisions. Update SHA-256 values and revision together.
- Use driver and checked-emoji tokens. The stable identity registry is authoritative.
- Include team performance and team poster sections when pertinent, especially forecasts.
- Validate every imported snapshot with tools/feed.py and run the regression tests after code changes.
- Visually inspect posters and keep structured, short text. Never claim Discord rendering was tested without checking an actual destination preview.
- Existing archived sequences are historical. New ready sequences require a confirmed publication time, assets and completed post-race review where applicable.
- Keep changes scoped to this directory and the repository's navigation link. The CSP video and server settings have separate instructions.

Preserve editorial detail. The user identified indentation and dense paragraphs as the issue, not overall volume. Follow the audit status in AUDIT.md and never describe documented cadence as an active generation or delivery service.

Read EDITORIAL.md in full before every new production, including manual packages delivered directly in chat. Give stages distinct editorial purposes, maintain a fact-based round storyline, cover relevant teams and midfield progress, and use fresh caustic humour. Preserve information through structure rather than shortening the package by default.

See [CAROUSELS.md](CAROUSELS.md) for native embed poster viewers, persistent Previous/Next navigation and the categories whose posters remain directly visible.

## Stewarding Review

Apply [STEWARDING.md](STEWARDING.md): add a text-only review after Race Results, include its condensed decisions in the announcement, and gate all post-race release on organizer-supplied decisions plus verified ACSM numeric adjustments and refreshed publication data. Preserve the durable decision history.

## Automated steward workflow

[STEWARDING_WORKFLOW.md](STEWARDING_WORKFLOW.md) specifies Sunday 15:00 CET report cutoff, Sunday 23:00 CET finalization, the role-authorized permanent panel, ENTRANTS-backed sanction wizard, automatic verified ACSM application and organizer-tagged results-ready notification. This deadline replaces the prior Sunday 20:00 rule for future live results.

## Authoritative owner decisions

[OWNER_DECISIONS.md](OWNER_DECISIONS.md) supersedes earlier recommendations on review finalization, publication control, cancellation, MEE6 report scope, manual bans and explicit owner round closure. Apply those decisions before implementing this workflow.

## Mandatory editorial and visual acceptance

EDITORIAL.md is the canonical visual direction and release checklist; PRODUCTION.md makes it a production requirement. Read both before writing or rendering. Use dynamic, information-bearing compositions: car/driver confrontations, charts, podiums, track diagrams and timelines as appropriate. A photograph above stacked lists/paragraphs does not pass. Tables remain appropriate for necessary complete reports, classifications and standings. Keep the required poster counts and all relevant data.

Keep the private per-poster acceptance record required by EDITORIAL.md, including a justified table/list exception and full-size/mobile inspection. Failed visual or nomenclature checks require rework before reporting completion; automated integrity tests alone do not prove editorial quality.

Apply owner clarifications directly in place. Resolve driver aliases internally and use canonical mentions; never add public alias explanations or narrate the owner's correction. Preserve checked markers, bold section headings, verified driver tags and the applicable everyone policy. TEST restrictions apply only to explicit TEST production.

## Saturday temporary results

Read [TEMPORARY_RESULTS.md](TEMPORARY_RESULTS.md) before producing or integrating this phase. It is one message plus one direct PNG, Saturday 19:30 CET, with no points and clear temporary status. Include the usual report-channel link, a freshly calculated Sunday 15:00 CET relative countdown, and the Sunday-evening final-results notice. Keep the final-review gate on the separate final-results phases.

## Shared writing engine and native Discord markup

Read [DISCORD_RENDERING.md](DISCORD_RENDERING.md) before changing generation, exports or send/edit formatting. All phases, manual copy and TEST share `tools/feed.py` serialization. Preserve literal `d_` and native mentions; never strip/escape native-token underscores or emit literal emoji shortcodes as final output. Require the common final boundary on create and edit. Repair existing messages through their ledger IDs with mentions suppressed. Actual published-view evidence is required before claiming live resolution.


## Shared poster engine — mandatory

Read [POSTER_ENGINE.md](POSTER_ENGINE.md) before generating or changing posters. Use `tools/posters.py` with `config/posters.json` for every production mode. Apply the approved Temporary Results design across stages: real skins, data-bearing graphical compositions, restrained exact tables and different original track views between sequences. Retain the round's view-usage state and source registry. Follow the role/data contracts and inspect every final PNG; a generated sidecar starts pending and is not an automatic visual approval. Preserve full-field reports, poster counts, post nomenclature and publication gates. The historical Portimao example is reproducible but is not an automatic delivery package. Actual CM worker integration remains in the CM application.


## Owner clarification: production versus delivery

ChatGPT/Codex writes the posts and produces the posters. VSC implements CM’s import, preview, scheduling, Discord delivery and stewarding; it does not author, rewrite or regenerate the publication content. `tools/posters.py` is a tool for ChatGPT’s production workflow. CM’s shared text renderer only binds identities/emojis and serializes the supplied copy. Missing/stale content returns to the producer; missing publication times must be requested from the owner. This clarification overrides any earlier wording implying VSC/CM should become a content generator.


Before making full briefing or race-day announcement content ready, follow OWNER_DECISIONS.md’s explicit owner-approval gate. Present text and posters here, apply additions in place and obtain confirmation of the exact version. No silence/timeout approval; source-side schema/reference validation now checks the version-bound owner_approval receipt.
