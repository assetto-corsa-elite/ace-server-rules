"""Explicit owner approval is required for live briefing packages."""
import copy
import importlib.util
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('approval_feed',ROOT/'tools/feed.py')
feed=importlib.util.module_from_spec(spec);spec.loader.exec_module(feed)

class OwnerApprovalTests(unittest.TestCase):
    def package(self, phase='pre_race_briefing'):
        return dict(sequence_id='round-briefing',revision=1,status='ready',phase=phase,scheduled_at='2026-12-04T19:00:00+01:00',posts=[dict(text={'sha256':'a'*64},attachments=[{'sha256':'b'*64}])])
    def approve(self,m):
        m['owner_approval']=dict(mode='explicit_owner_confirmation',revision=m['revision'],approved_at='2026-12-04T18:30:00+01:00',content_sha256=feed.owner_approval_fingerprint(m));return m
    def test_both_phases_require_explicit_approval(self):
        for phase in feed.OWNER_APPROVAL_PHASES:
            with self.subTest(phase=phase),self.assertRaises(feed.FeedError):feed.validate_owner_approval(self.package(phase))
    def test_timeout_does_not_approve(self):
        m=self.approve(self.package());m['owner_approval']['mode']='automatic_after_one_hour'
        with self.assertRaises(feed.FeedError):feed.validate_owner_approval(m)
    def test_valid_approval_allows_due_package(self):
        m=self.approve(self.package());self.assertEqual(feed.due_sequences([m],feed.timestamp('2026-12-04T19:00:00+01:00')),[m])
    def test_modified_package_needs_reapproval(self):
        for change in ['text','poster','revision','schedule']:
            m=self.approve(self.package())
            if change=='text':m['posts'][0]['text']['sha256']='c'*64
            if change=='poster':m['posts'][0]['attachments'][0]['sha256']='d'*64
            if change=='revision':m['revision']=2
            if change=='schedule':m['scheduled_at']='2026-12-04T20:00:00+01:00'
            with self.subTest(change=change),self.assertRaises(feed.FeedError):feed.validate_owner_approval(m)
    def test_draft_to_ready_preserves_actual_approval(self):
        m=self.package();m['status']='draft';self.approve(m);m['status']='ready';feed.validate_owner_approval(m)
    def test_approval_of_one_sequence_does_not_cover_another(self):
        m=self.approve(self.package());m['sequence_id']='another-round'
        with self.assertRaises(feed.FeedError):feed.validate_owner_approval(m)
    def test_approval_does_not_bypass_practice_dependency(self):
        m=self.package();m['requires_sequences']=['same-round-practice'];self.approve(m);now=feed.timestamp('2026-12-04T20:00:00+01:00')
        self.assertEqual(feed.due_sequences([m],now),[])
        self.assertEqual(feed.due_sequences([m],now,{'same-round-practice'}),[m])
    def test_future_confirmation_does_not_release(self):
        m=self.approve(self.package());m['owner_approval']['approved_at']='2026-12-05T18:30:00+01:00'
        with self.assertRaises(feed.FeedError):feed.due_sequences([m],feed.timestamp('2026-12-04T20:00:00+01:00'))
    def test_archives_and_drafts_remain_unpublished(self):
        for status in ['draft','archived','cancelled']:
            m=self.package();m['status']=status;feed.validate_owner_approval(m)
            self.assertEqual(feed.due_sequences([m],feed.timestamp('2026-12-04T20:00:00+01:00')),[])
    def test_pre_race_batch_also_requires_approval(self):
        with self.assertRaises(feed.FeedError):feed.validate_owner_approval(self.package('pre_race'))
    def test_other_stages_unchanged(self):
        feed.validate_owner_approval(self.package('temporary_results'))

if __name__=='__main__':unittest.main()
