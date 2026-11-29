#!/usr/bin/env python3
"""Read-only manual TEST payload renderer. Never sends, schedules or writes sanctions."""
from pathlib import Path
import argparse
import importlib.util
import json

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('cm_feed_test_reference', ROOT / 'tools/feed.py')
feed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(feed)
MARKER = 'TEST AUTOMATIC POST RESULTS'
NO_MENTIONS = {'parse': [], 'users': [], 'roles': [], 'replied_user': False}


def render_test(root, manifest, post, bindings, page=0):
    """Call only after validating the pinned catalog; this never authorizes a send."""
    if not manifest['sequence_id'].startswith('test-') or not post['post_id'].startswith('test-'):
        raise feed.FeedError('Manual TEST renderer requires TEST sequence and post IDs')
    if post not in manifest['posts']:
        raise feed.FeedError('Post is outside selected TEST sequence')
    if manifest['status'] != 'draft':
        raise feed.FeedError('This manual-only fixture must remain draft')
    feed.validate_post_policy(post)
    text = feed.checked_bytes(root, post['content']).decode('utf-8') if post['kind'] == 'text' else ''
    payload = feed.render_template(
        text,
        feed.read_json(root / 'config/identities.json')['drivers'],
        feed.read_json(root / 'config/emojis.json')['emojis'],
        bindings, driver_mode='names', prefix=MARKER,
        link_context='TEST delivery receipts',
    )
    if any(token in payload['content'] for token in ['@everyone', '@here', '<@']):
        raise feed.FeedError('TEST output must not contain a player, role or mass mention')
    if feed.utf16_units(payload['content']) > 2000:
        raise feed.FeedError('TEST header makes message exceed Discord content limit')
    uploads = post['attachments']
    if post['presentation']['mode'] == 'carousel':
        fragment = feed.render_carousel(post, page, 'manual-test-preview')
        payload.update(fragment['message'])
        uploads = [fragment['upload']]
        # The source's prefix remains in normal message content on every page.
    return {'message': payload, 'uploads': uploads}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--sequence-id', required=True)
    parser.add_argument('--post-id', required=True)
    parser.add_argument('--bindings', type=Path, required=True)
    parser.add_argument('--page', type=int, default=0)
    args = parser.parse_args()
    _, sequences = feed.validate(args.root)
    seq = next(s for s in sequences if s['sequence_id'] == args.sequence_id)
    post = next(p for p in seq['posts'] if p['post_id'] == args.post_id)
    print(json.dumps(render_test(args.root, seq, post, feed.read_json(args.bindings), args.page), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
