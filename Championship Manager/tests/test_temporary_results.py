import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('temporary_feed', ROOT / 'tools/feed.py')
feed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(feed)


class TemporaryResultsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, manifests = feed.validate(ROOT)
        cls.manifest = next(m for m in manifests if m['phase'] == 'temporary_results')
        ids = feed.read_json(ROOT / 'config/identities.json')['drivers']
        cls.bindings = {'drivers': {key: str(123456789012345670 + i) for i, key in enumerate(ids)},
                        'emojis': {'checked': {'id': '234567890123456789', 'name': 'd_', 'animated': False}}}

    def test_exact_slot_and_next_sunday_countdown_in_winter_and_summer(self):
        for date, scheduled, deadline in (
            ('2026-11-28', '2026-11-28T19:30:00+01:00', '2026-11-29T15:00:00+01:00'),
            ('2026-07-04', '2026-07-04T19:30:00+01:00', '2026-07-05T15:00:00+01:00'),
        ):
            actual = feed.temporary_results_times(date)
            self.assertEqual([x.isoformat() for x in actual], [scheduled, deadline])
        self.assertEqual(int(feed.temporary_results_times('2026-11-28')[1].timestamp()), 1795960800)
        with self.assertRaises(feed.FeedError):
            feed.temporary_results_times('2026-11-29')

    def test_due_without_review_but_not_early_or_after_acknowledged_delivery(self):
        m = self.manifest
        self.assertFalse(m['race_review_complete'])
        self.assertEqual(feed.due_sequences([m], feed.timestamp('2026-11-28T19:29:59+01:00')), [])
        now = feed.timestamp('2026-11-28T19:30:00+01:00')
        self.assertEqual(feed.due_sequences([m], now), [m])
        self.assertEqual(feed.due_sequences([m], now, {m['sequence_id']}), [])
        # Final phases still require owner-approved review, even with identical result data.
        final = copy.deepcopy(m)
        final['phase'] = 'post_race'
        with self.assertRaises(feed.FeedError):
            feed.validate_stewarding_gate(ROOT, final)

    def test_native_render_has_report_link_countdown_notice_and_allowed_mentions(self):
        post = self.manifest['posts'][0]
        payload = feed.render(ROOT, post, self.bindings)
        self.assertTrue(payload['content'].startswith('@everyone\n# '))
        self.assertIn('<t:1795960800:R>', payload['content'])
        self.assertIn('https://discord.com/channels/1276983338774695987/1462477538378125558', payload['content'])
        self.assertIn('Final results will be posted Sunday evening.', payload['content'])
        self.assertIn('<:d_:234567890123456789>', payload['content'])
        self.assertIn('<@' + self.bindings['drivers']['azzie'] + '>', payload['content'])
        self.assertEqual(payload['allowed_mentions']['parse'], ['everyone'])
        self.assertEqual(len(payload['allowed_mentions']['users']), 16)
        self.assertLessEqual(feed.utf16_units(payload['content']), 2000)
        self.assertNotIn('{{', payload['content'])
        self.assertNotRegex(payload['content'], r'\b\d+\s*(?:pts?|points?)\b')
        missing = copy.deepcopy(self.bindings)
        del missing['drivers']['azzie']
        with self.assertRaises(feed.FeedError):
            feed.render(ROOT, post, missing)

    def assert_snapshot_rejected(self, mutate_snapshot=None, mutate_text=None):
        m = copy.deepcopy(self.manifest)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for reference in (m['temporary_snapshot'], m['posts'][0]['content']):
                target = root / reference['path']
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / reference['path']).read_bytes())
            if mutate_snapshot:
                ref = m['temporary_snapshot']
                snapshot = feed.read_json(root / ref['path'])
                mutate_snapshot(snapshot)
                (root / ref['path']).write_text(json.dumps(snapshot))
                ref['sha256'] = feed.digest((root / ref['path']).read_bytes())
            if mutate_text:
                ref = m['posts'][0]['content']
                (root / ref['path']).write_text(mutate_text((root / ref['path']).read_text()))
                ref['sha256'] = feed.digest((root / ref['path']).read_bytes())
            with self.assertRaises(feed.FeedError):
                feed.validate_temporary_results(root, m)

    def test_unfinished_or_wrong_event_sources_block_temporary_delivery(self):
        self.assert_snapshot_rejected(lambda s: s['race'].update(completed=False))
        self.assert_snapshot_rejected(lambda s: s['qualifying'].update(classification=[]))
        self.assert_snapshot_rejected(lambda s: s.update(round=4))
        self.assert_snapshot_rejected(lambda s: s['race'].update(date='2026-11-21T17:27:00+01:00'))

    def test_wrong_deadline_missing_notices_and_points_are_rejected(self):
        self.assert_snapshot_rejected(lambda s: s.update(report_deadline='2026-11-29T14:00:00+01:00'))
        self.assert_snapshot_rejected(mutate_text=lambda s: s.replace('1795960800:R', '1795989600:R'))
        self.assert_snapshot_rejected(mutate_text=lambda s: s.replace('Final results will be posted Sunday evening.', 'Final results soon.'))
        self.assert_snapshot_rejected(mutate_text=lambda s: s.replace('1462477538378125558', '1462477538378125559'))
        self.assert_snapshot_rejected(mutate_text=lambda s: s + '\nWinner: 25 points\n')

    def test_single_direct_poster_and_independent_review_state_are_required(self):
        for change in ('extra_message', 'extra_image', 'carousel', 'review', 'dependency', 'wrong_time'):
            m = copy.deepcopy(self.manifest)
            if change == 'extra_message': m['posts'].append(copy.deepcopy(m['posts'][0]))
            if change == 'extra_image': m['posts'][0]['attachments'] *= 2
            if change == 'carousel': m['posts'][0]['presentation']['mode'] = 'carousel'
            if change == 'review': m['race_review_complete'] = True
            if change == 'dependency': m['requires_sequences'] = ['final-results']
            if change == 'wrong_time': m['scheduled_at'] = '2026-11-28T20:00:00+01:00'
            with self.subTest(change=change), self.assertRaises(feed.FeedError):
                feed.validate_temporary_results(ROOT, m)


if __name__ == '__main__':
    unittest.main()
