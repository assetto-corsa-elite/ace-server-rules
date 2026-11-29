import copy
import html
import importlib.util
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('discord_text_feed', ROOT / 'tools/feed.py')
feed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(feed)
EMOJI_ID = '1421989163456004306'
CHECKED = '<:d_:' + EMOJI_ID + '>'


class DiscordTextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.manifests = feed.validate(ROOT)
        cls.ids = feed.read_json(ROOT / 'config/identities.json')['drivers']
        cls.bindings = {
            'drivers': {key: str(123456789012345670 + i) for i, key in enumerate(cls.ids)},
            'emojis': {'checked': {'id': EMOJI_ID, 'name': 'd_', 'animated': False}},
            'links': {'results_start': 'https://discord.com/channels/123456789012345678/234567890123456789/345678901234567890'},
        }

    def test_screenshot_name_damage_is_repaired_by_bound_id_for_create_and_edit(self):
        suffix = ' 📊 **COMPLETE CLASSIFICATION**\nBurnout\\_Baddies — P5 / P16'
        for damaged in ('<:d:' + EMOJI_ID + '>', '<:d\\_:' + EMOJI_ID + '>', '<:renamed:' + EMOJI_ID + '>'):
            with self.subTest(damaged=damaged):
                fixed = feed.finalize_discord_content(damaged + suffix, emoji_tokens=[CHECKED], mention_ids=[])
                self.assertEqual(fixed, CHECKED + suffix)
                self.assertEqual(feed.finalize_discord_content(fixed, emoji_tokens=[CHECKED], mention_ids=[]), fixed)

    def test_html_and_delimiter_escaping_cannot_leave_the_writing_engine(self):
        body = CHECKED + ' 📊 **HEADING**\n<@123456789012345678>'
        damaged = [html.escape(body), body.replace('<', '\\<'), body.replace('>', '\\>'),
                   body.replace('<:', '<\\:'), body.replace('<@', '<@!'), body.replace('<', ''),
                   body.replace(EMOJI_ID, '1421989163456004307'), body.replace(CHECKED, ':d_:'),
                   body + ' ' + CHECKED]
        for text in damaged:
            with self.subTest(text=text), self.assertRaises(feed.FeedError):
                feed.finalize_discord_content(text, emoji_tokens=[CHECKED], mention_ids=['123456789012345678'])

    def test_emoji_binding_is_exact_and_animation_is_not_a_truthy_string(self):
        b = self.bindings['emojis']['checked']
        self.assertEqual(feed.native_emoji(b, 'd_'), CHECKED)
        self.assertEqual(feed.native_emoji(dict(b, animated=True), 'd_'), '<a:d_:' + EMOJI_ID + '>')
        for changed in ({'name': 'd'}, {'name': 'd\\_'}, {'animated': 'false'}, {'id': int(EMOJI_ID)}):
            with self.subTest(changed=changed), self.assertRaises(feed.FeedError):
                feed.native_emoji(dict(b, **changed), 'd_')

    def test_every_live_post_and_manual_copy_use_the_same_native_emoji_serializer(self):
        phases = set()
        for manifest in self.manifests:
            if manifest['sequence_id'].startswith('test-'):
                continue
            phases.add(manifest['phase'])
            for post in manifest['posts']:
                native = feed.render(ROOT, post, self.bindings)
                manual = feed.render_manual(ROOT, post, self.bindings)
                original = feed.checked_bytes(ROOT, post['content']).decode() if post['content'] else ''
                count = original.count('{{emoji:checked}}')
                self.assertEqual(native['content'].count(CHECKED), count)
                self.assertEqual(manual['message']['content'].count(CHECKED), count)
                self.assertNotIn(':d:', native['content'])
                self.assertNotIn('<@', manual['message']['content'])
                self.assertEqual(native['content'].startswith('@everyone\n'), post['mention_everyone'])
                self.assertLessEqual(feed.utf16_units(manual['message']['content']), 2000)
                if original:
                    expected = original.replace('{{link:results_start}}', self.bindings['links']['results_start'])
                    self.assertEqual(re.findall(r'\*\*[^*]+\*\*', native['content']), re.findall(r'\*\*[^*]+\*\*', expected))
        self.assertIn('temporary_results', phases)
        self.assertIn('results_announcement', phases)
        self.assertIn('post_race', phases)

    def test_manual_copy_reports_missing_driver_handles_outside_public_text(self):
        m = next(m for m in self.manifests if m['phase'] == 'temporary_results')
        result = feed.render_manual(ROOT, m['posts'][0], self.bindings)
        self.assertIn('azzie', result['unresolved_driver_keys'])
        self.assertIn('@eugene8735', result['message']['content'])
        self.assertNotIn('unresolved', result['message']['content'])
        self.assertIn('<t:1795960800:R>', result['message']['content'])
        self.assertEqual(result['message']['allowed_mentions']['users'], [])

    def test_missing_emoji_binding_never_falls_back_to_literal_shortcode(self):
        m = next(m for m in self.manifests if m['phase'] == 'temporary_results')
        bindings = copy.deepcopy(self.bindings)
        bindings['emojis'] = {}
        with self.assertRaises(feed.FeedError):
            feed.render_manual(ROOT, m['posts'][0], bindings)


if __name__ == '__main__':
    unittest.main()
