"""Producer-side infographic contract. Synthetic assets are isolated test fixtures."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('posters',ROOT/'tools/posters.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class PosterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.config=m.read(ROOT/'config/posters.json');self.entries=[]
        for id,kind,color in [('logo','logo','white'),('view','track_photo','navy'),('other','track_map','green'),('skin','car_skin','blue')]:
            p=self.root/(id+'.png');Image.new('RGB',(120,80),color).save(p)
            entry=dict(id=id,kind=kind,path=p.name,origin='real',source_url='https://fixture.invalid/'+p.name,credit='TEST FIXTURE ONLY',sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            if kind.startswith('track'):entry.update(track_id='track',view_id=id,source_image_id=id)
            if kind=='car_skin':entry.update(car_model='car',skin_id='skin')
            self.entries.append(entry)
        self.bank=m.AssetBank(self.entries,self.root)
        self.drivers=[dict(id=str(i),name='Driver '+str(i),best_lap_ms=100000+i*100,laps=20-i,car_asset='skin',car_model='car',skin_id='skin',race_gap='WIN' if i==0 else '+'+str(i)+'s',gap_seconds=i,value=100-i*10) for i in range(3)]
        self.teams=[dict(name='Team '+str(i),value=50-i*10,finishes=[i+1],members=[self.drivers[i]]) for i in range(3)]
    def poster(self,role,data):
        return dict(id='test',role=role,title='Test',sequence_id='sequence',track_id='track',track_label='Track',round_label='Round',logo_asset='logo',track_views=['view'],data=data,method_note='Fixture method / sample 3')
    def gen(self):return m.Generator(self.config,self.bank)
    def test_provenance_required(self):
        for key in ['origin','source_url','credit']:
            entries=copy.deepcopy(self.entries);entries[0].pop(key)
            with self.subTest(key=key),self.assertRaises(m.PosterError):m.AssetBank(entries,self.root)
    def test_track_and_skin_identity(self):
        with self.assertRaises(m.PosterError):self.bank.open('view',track_id='wrong')
        with self.assertRaises(m.PosterError):self.bank.open('skin',skin_id='wrong')
        with self.assertRaises(m.PosterError):self.bank.open('skin',kind={'track_photo'})
    def test_hash_and_safe_paths(self):
        (self.root/'view.png').write_bytes(b'changed')
        with self.assertRaises(m.PosterError):self.bank.open('view')
        with self.assertRaises(m.PosterError):self.bank.path(dict(path='../escape.png'))
    def test_download_verifies_before_writing(self):
        p=self.root/'skin.png';good=p.read_bytes();p.unlink()
        response=MagicMock();response.__enter__.return_value=response
        response.read.return_value=b'changed remote image'
        with patch.object(m.urllib.request,'urlopen',return_value=response):
            with self.assertRaises(m.PosterError):self.bank.fetch()
        self.assertFalse(p.exists())
        response.read.return_value=good
        with patch.object(m.urllib.request,'urlopen',return_value=response):self.bank.fetch()
        self.assertEqual(p.read_bytes(),good)
    def test_view_rotation_and_same_sequence(self):
        plan=m.ViewPlan();self.assertEqual(plan.choose(self.bank,'s1','track',['view','other']),'view')
        self.assertEqual(plan.choose(self.bank,'s1','track',['view','other']),'view')
        self.assertEqual(plan.choose(self.bank,'s2','track',['view','other']),'other')
        with self.assertRaises(m.PosterError):plan.choose(self.bank,'s3','track',['view','other'])
    def test_renamed_original_not_new_view(self):
        for key in ['sha256','source_image_id','view_id']:
            entries=copy.deepcopy(self.entries);entries[2][key]=entries[1][key]
            bank=m.AssetBank(entries,self.root);plan=m.ViewPlan();plan.choose(bank,'s1','track',['view'])
            with self.subTest(key=key),self.assertRaises(m.PosterError):plan.choose(bank,'s2','track',['other'])
    def test_persisted_plan_requires_registry(self):
        with self.assertRaises(m.PosterError):m.ViewPlan({'old':'missing'}).choose(self.bank,'new','track',['view'])
    def test_numeric_validation(self):
        for value in [-1,float('nan'),float('inf'),True,'100']:
            with self.subTest(value=value),self.assertRaises(m.PosterError):m.number(value)
        with self.assertRaises(m.PosterError):m.lap(999999999)
        self.assertEqual(m.lap(100563),'1:40.563')
    def test_no_post_body_as_poster(self):
        p=self.poster('practice_field',{'drivers':self.drivers});p['body']='copied prose'
        with self.assertRaises(m.PosterError):self.gen().render(p,self.root/'out.png')
    def test_unsupported_glyph_is_not_silently_drawn(self):
        p=self.poster('practice_field',{'drivers':[dict(self.drivers[0],name=chr(0x10ffff))]})
        with self.assertRaises(m.PosterError):self.gen().render(p,self.root/'out.png')
    def test_full_field_and_deterministic_output(self):
        p=self.poster('practice_field',{'drivers':self.drivers})
        a=self.gen().render(p,self.root/'a.png');b=self.gen().render(p,self.root/'b.png')
        self.assertEqual(a['sha256'],b['sha256']);self.assertEqual(a['visual_encodings'][0]['rows'],3)
        self.assertTrue(a['requires_visual_review']);self.assertEqual(a['review_status'],'pending')
    def test_temporary_points_rejected_recursively(self):
        p=self.poster('temporary_results',{'nested':[{'points':1}]});p['status']='temporary'
        with self.assertRaises(m.PosterError):self.gen().render(p,self.root/'out.png')
    def test_temporary_status_required(self):
        with self.assertRaises(m.PosterError):self.gen().render(self.poster('temporary_results',{}),self.root/'out.png')
    def test_all_role_profiles_render(self):
        data={
            'pace':dict(drivers=self.drivers),'field':dict(drivers=self.drivers),
            'forecast':dict(drivers=self.drivers,teams=self.teams),'rankings':dict(drivers=self.drivers,teams=self.teams),
            'standings':dict(rows=self.drivers,chart_title='Points',unit=' pts'),
            'briefing':dict(sessions=[dict(time_cet='14:30',label='Practice',minutes=60),dict(time_cet='15:30',label='Qualifying',minutes=30),dict(time_cet='16:00',label='Race',minutes=60,extra_lap=True)],pit_window_minutes=[10,50],race_minutes=60,cut_warnings=12,restrictor_laps=1,wheels_out=3,settings={'tyres':'230%'}),
            'podium':dict(qualifying=self.drivers,race=self.drivers),
            'classification':dict(qualifying=self.drivers,race=list(reversed(self.drivers))),
            'teams':dict(teams=self.teams),'results':dict(qualifying=self.drivers,race=self.drivers,teams=self.teams),
            'consistency':dict(drivers=[dict(r,consistency_percent=99,variation_seconds=.5) for r in self.drivers],method='Fixture method'),
            'series':dict(series=[dict(name='A',values=[[1,3],[2,None],[3,1]])],chart_title='Positions',x_label='Lap',y_label='Position',lower_is_top=True,method='Recorded samples')}
        for role,profile in self.config['roles'].items():
            with self.subTest(role=role):
                p=self.poster(role,data[profile['layout']])
                if role=='temporary_results':p['status']='temporary'
                record=self.gen().render(p,self.root/(role+'.png'))
                self.assertTrue(record['visual_encodings']);self.assertEqual(record['role'],role)
    def test_pit_window_bounds(self):
        p=self.poster('pre_race_essentials',dict(sessions=[dict(time_cet=t,label='X',minutes=1) for t in ['14:00','15:00','16:00']],pit_window_minutes=[50,10],race_minutes=60))
        with self.assertRaises(m.PosterError):self.gen().render(p,self.root/'out.png')
    def test_unreconciled_rank_flow_fails(self):
        p=self.poster('race_classification',dict(qualifying=self.drivers,race=self.drivers[:2]))
        with self.assertRaises(m.PosterError):self.gen().render(p,self.root/'out.png')

if __name__=='__main__':unittest.main()
