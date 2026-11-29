# Shared Discord writing engine — native tokens stay intact

All post categories use the functions in `tools/feed.py`. CM delivery, manual copy and TEST must not maintain separate emoji/string serializers. This applies to first creation, later edits, announcements, temporary/final results, briefing/practice posts and carousel messages.

## Observed failure and exact correction

The owner's published screenshot shows `<:d:1421989163456004306>` as text; the checked emoji's canonical name is `d_`. The expected native token for that observed ID is `<:d_:1421989163456004306>`. The editing UI showing a green glyph is not evidence that the published message renders correctly.

The evidence identifies the damaged outgoing representation. It does not establish which unobserved CM/editor transform removed the underscore. The reference renderer already constructed the correct name before this fix; the new shared boundary also catches damage introduced by a later path. Do not claim that a live CM sender was patched or a Discord post repaired without observing that action.

## Required code path

- `native_emoji(binding, expected_name)` checks the actual guild name/ID and boolean animation flag and emits the native token with literal underscores.
- `render_template(...)` is the common engine. It substitutes canonical tokens after source validation and keeps bold headings, escaped display text, timestamps and URLs intact.
- `render(...)` builds the native CM payload and explicit mention allowlist.
- `render_manual(...)` uses the same engine with verified handles, actual native emoji and an owner-only list of unresolved driver handles. It never emits a `:d_:`/`:d:` fallback as purported finished output.
- `TEST/tools/render_test.py` calls that same engine in plain-name mode. TEST prefix and no-mention checks remain mandatory.
- `finalize_discord_content(...)` is the final boundary before both create and edit. Its expected emoji tokens and mention IDs come from the canonical rendering, not from parsing a damaged candidate. For an already-bound emoji ID it restores the exact canonical name/animation syntax, including a dropped or backslash-escaped underscore. It rejects unexpected IDs, changed/missing/duplicated mentions or emoji, HTML-escaped/escaped angle delimiters, unresolved tokens and literal checked shortcodes. It verifies the final UTF-16 limit.

Use the destination guild's verified bindings. The screenshot ID is regression evidence, not a default binding for every guild. A missing or invalid binding blocks that rendering; do not guess an ID or silently substitute a Unicode check.

Do not run global underscore removal, Markdown escaping, HTML encoding, shortcode conversion, smart typography or another parser over the final content. Preserve native `<:name:ID>`, `<a:name:ID>` and `<@ID>` spans byte-for-byte. Escape ordinary display names before native-token substitution; do not escape inside native spans. Never use `.replace('_', '')` to make a mention look cleaner.

If an existing CM path transforms a candidate after initial rendering, remove that transform. If a legacy boundary still needs normalization, run `finalize_discord_content` against the original canonical emoji/mention expectations as the very last step. A failure is an actionable formatting error and must not fall through to send/edit. The helper does not authorize sending or change source/approval gates.

## Integration and repair in CM

VSC must route every send/edit path through the common renderer or an exact implementation of its contract. Inspect SDK wrappers, copy/export previews, Markdown/HTML conversion and sanitization for underscore deletion or token mutation. A correct preview alone does not close the issue: compare the serialized request and the actual published message.

For already affected messages, use the existing publication ledger's stored message IDs and the corresponding pinned content/bindings. Regenerate and edit those messages in place through the same boundary. Preserve attachments, viewers, source identity and delivery receipts. Repairs suppress all mentions and do not replay everyone, create replacement posts or apply race/points changes. An unavailable message ID is a repair blocker, not permission to guess one.

For carousel navigation, preserve the canonical message content and suppress mentions on edits. Do not rebuild the heading/body with an independent formatter or replay notifications.

## Acceptance evidence

Run the full reference tests. The screenshot regression uses the exact observed ID and damaged `d` spelling. Tests cover native/static/animated serialization, dropped/escaped underscores, HTML/delimiter corruption, unknown IDs, all existing live/manual post categories, TEST suppression, bold sections, timestamps, missing bindings and unresolved manual driver handles.

Before claiming live resolution, use the existing configured TEST channel and verify both a new published message and an edit. Check the published view for a real checked emoji, native driver mentions, bold headings, underscore-bearing names and a Unix countdown; verify zero pings during repair/edit. Record actual message/receipt evidence privately. Offline serialization tests and editing-mode screenshots do not establish live Discord rendering.

## Manual export

From the repository root, with a binding file containing the destination guild's actual emoji object:

```bash
python "Championship Manager/tools/feed.py" render-manual --sequence-id league04-r05-temporary-results --post-id league04-r05-temporary-results --bindings /absolute/path/to/private-bindings.json
```

Deliver `message.content` in a literal code block or UTF-8 text file without retyping/reformatting it. Keep `unresolved_driver_keys` outside public copy. The owner must resolve handle-only references in Discord; manual export does not claim those are native user IDs. Automated CM delivery uses `render`, with real CM user-ID bindings.
