# Automatic Result Post production requirements

**Current scheduling and approval authority:** read [SCHEDULE.md](SCHEDULE.md). Its owner-confirmed timings and explicit validation/round-closure gates supersede older scheduling or timeout wording.
Apply the narrative, whole-field coverage, team storytelling and caustic humour requirements in [EDITORIAL.md](EDITORIAL.md) to every new package.

## Sequence and composition

| Stage | Text content | Posters |
| --- | --- | --- |
| Practice Highlights | Whole-week practice snapshot, top drivers, fastest models, most laps, notable comparisons and team form | Highlights plus a readable field report when needed |
| Forecast | Historical form, drivers to watch, team battle, points scenarios, known unknowns | Driver and team sections, points/gaps, actual current-track imagery |
| Pre-Race Briefing | Important race settings and a compact forecast | Exactly two: Race Essentials; driver and team standings |
| Temporary Results, Saturday 19:30 CET | Completed qualifying/race summary, full temporary driver classification and team finishing places; report-channel link and Sunday 15:00 CET countdown; final results Sunday evening; no points | Exactly one direct, clearly temporary PNG: podium, gaps, qualifying-to-race flow and team finishes |
| Qualifying Report | Classified order, gaps, close fights, team performance and relevant preparation | Driver Report; Qualifying Highlights; Team Report |
| Race Results | Podium, classification, individual and team stories, points impact, supplied review decisions | Podium; complete Classification, with review decision when appropriate |
| Race Insights | SimResults top-five consistency, position progression, full-field and focused gaps | Consistency; Positions; Gaps; Top-Five Gaps |
| Championship Standings | Complete driver/team points, changes and meaningful gaps | Complete Driver Standings; complete Team Standings |
| Next-Round Forecast | Carry the story forward using prior rounds and the new standings | Driver and team sections with the actual next track |

The producer maintains the league's results history, team membership, aliases and verified driver identities. Weekly practice comes from Live Timing when available; an event's short practice session is a different snapshot. State the cutoff used. Reconcile each round to its actual session labels, circuit configuration and official result JSONs.

## Text

Write in English. Keep the established titles, section categories and thematic emojis. Every section begins with `{{emoji:checked}}` followed by its thematic Unicode emoji and bold heading. CM renders checked to the actual `d_` custom emoji.

Preserve the required level of detail. Total editorial volume is not capped. Keep sentences short, with one idea per line. Use blank lines between sections and bullet lists for individual results and team point summaries. Avoid dense paragraphs, tabs and four-space indentation that Discord renders as a code block. Use shallow indentation only when it clarifies a list. Split a detailed section across successive messages at the Discord limit; never remove pertinent content merely to shorten a package. Preserve a factual, lightly humorous racing tone. Connect stories to past practice and race results. Each rendered Discord message stays within 2,000 UTF-16 units. Split long posts at section boundaries and give each part a stable post ID/order when necessary.

Use stable driver tokens throughout all messages. Never invent or vary a Discord handle. Escape underscores in ordinary display text, such as `Burnout\_Baddies`. Native mention tokens remain outside bold formatting. The renderer inserts Discord mentions and custom emoji after all escaping.

Use Discord Unix timestamps. `t` renders an hour only, `F` renders date and time. Confirm the source timezone before calculating the Unix value. Duration and elapsed-race-minute values remain durations.

Only include race-review decisions supplied by the organizer or established official review. Telemetry contact records do not establish fault. Outstanding penalties do not imply an invented time or points adjustment.

## Posters

**Mandatory acceptance standard:** follow the complete [Poster composition](EDITORIAL.md#poster-composition--mandatory-visual-direction), in-place correction and nomenclature requirements in EDITORIAL.md. New editorial posters must explain their story visually. Copying the Discord post into a photo banner plus stacked lists/paragraphs fails production acceptance. Full field reports, classifications and complete standings remain table exceptions; keep all required data.

Choose the layout before rendering: driver/car confrontation, podium, scaled gap or points chart, position progression, track diagram, session timeline or pit-window band according to the stage. Practice and forecast require actual visual comparisons; Race Essentials requires a visual schedule and pit window. Preserve the exact poster counts and direct/carousel categories already specified.

Use the official ACE logo and the established white/blue/black palette with restrained red accents. Keep a clear title, circuit and round. Use an editorial hierarchy, readable margins and enough visual space for circuit photography and car liveries. Tables should serve exact comparisons; photos and focal points should carry the visual identity.

Retrieve actual liveries from server skin previews when possible. Use real imagery of the correct circuit/layout. Preserve source credits. Keep the same factual detail as the established reports, including team performances when relevant. Forecast posters must contain a visible team section alongside driver content.

Render exact figures and charts with deterministic layout/plotting tools. Do not invent cars, liveries, circuit scenery, points or race events. Charts need clear driver identification, units, legends and a documented method. Distinguish reconstructed lap-time gaps from official finish gaps. Make all full-field charts readable at the delivered resolution.

## Checks before commit

- Check the source results, classification, points, gaps, aliases and team membership.
- Open and visually inspect every final poster at full resolution and mobile reading size for clipping, unreadable labels, missing team sections and the actual visual composition required by EDITORIAL.md.
- Keep the private per-poster acceptance record specified in EDITORIAL.md. Rework list-dominated editorial posters; do not report the package complete because files exist or integrity checks pass.
- Apply owner corrections in place across text and visuals. Resolve aliases internally; do not narrate a correction or name mapping in public copy.
- Verify live driver mentions, the actual checked emoji, section/title formatting and everyone placement. TEST suppression must not leak into live publication.
- Check UTF-8, mojibake, HTML entities, broken Markdown, underscores, section markers and all identity tokens.
- Render using CM bindings when available; verify final lengths and native Discord syntax.
- Validate asset hashes, byte sizes, PNG signatures, sequence order and explicit schedule.
- Commit assets, texts, manifest and catalog atomically after all checks pass.

Keep screenshots, admin credentials, private chat logs and raw driver database exports outside this public feed. Public posts and publication assets are sufficient for CM delivery.

## Announcement deliverables

Add the race-day 09:00 CET briefing announcement and the three-message results announcement described in [ANNOUNCEMENTS.md](ANNOUNCEMENTS.md). Every Results package must link its announcement posters explicitly. The full Results sequence remains the source of truth, and the announcement links back to its first delivered message.

See [CAROUSELS.md](CAROUSELS.md) for native embed poster viewers, persistent Previous/Next navigation and the categories whose posters remain directly visible.

## Stewarding Review

Apply [STEWARDING.md](STEWARDING.md): add a text-only review after Race Results, include its condensed decisions in the announcement, and gate all post-race release on organizer-supplied decisions plus verified ACSM numeric adjustments and refreshed publication data. Preserve the durable decision history.

## Automated steward workflow

[STEWARDING_WORKFLOW.md](STEWARDING_WORKFLOW.md) specifies Sunday 15:00 CET report cutoff, Sunday 23:00 CET finalization, the role-authorized permanent panel, ENTRANTS-backed sanction wizard, automatic verified ACSM application and organizer-tagged results-ready notification. This deadline replaces the prior Sunday 20:00 rule for future live results.

## Saturday temporary publication

Follow [TEMPORARY_RESULTS.md](TEMPORARY_RESULTS.md). This dedicated temporary package is eligible before race review. Its existence never changes the approval requirements for final Results. Preserve the approved Portimao visual direction, use the canonical nomenclature and calculate the report countdown from each race's date.

## One writing engine for every delivery mode

Use the common renderer in tools/feed.py and follow [DISCORD_RENDERING.md](DISCORD_RENDERING.md). Manual publication must use `render-manual` with the actual emoji binding; deliver its literal UTF-8 content rather than retyping it or replacing the checked token with a shortcode. Native CM and TEST use the same serializer with their own mention policies. Preserve native underscores and bold headings. A valid editor preview is insufficient: live rendering claims require actual published-view evidence.


## Shared poster engine — mandatory

Read [POSTER_ENGINE.md](POSTER_ENGINE.md) before generating or changing posters. Use `tools/posters.py` with `config/posters.json` for every production mode. Apply the approved Temporary Results design across stages: real skins, data-bearing graphical compositions, restrained exact tables and different original track views between sequences. Retain the round's view-usage state and source registry. Follow the role/data contracts and inspect every final PNG; a generated sidecar starts pending and is not an automatic visual approval. Preserve full-field reports, poster counts, post nomenclature and publication gates. The historical Portimao example is reproducible but is not an automatic delivery package. Actual CM worker integration remains in the CM application.


## Owner clarification: production versus delivery

ChatGPT/Codex writes the posts and produces the posters. VSC implements CM’s import, preview, scheduling, Discord delivery and stewarding; it does not author, rewrite or regenerate the publication content. `tools/posters.py` is a tool for ChatGPT’s production workflow. CM’s shared text renderer only binds identities/emojis and serializes the supplied copy. Missing/stale content returns to the producer; missing publication times must be requested from the owner. This clarification overrides any earlier wording implying VSC/CM should become a content generator.
