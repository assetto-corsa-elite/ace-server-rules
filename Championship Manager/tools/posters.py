#!/usr/bin/env python3
"""Deterministic ACE infographic generator. No invented imagery, facts, publishing or AI calls."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import urllib.request
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]


class PosterError(ValueError):
    pass


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def number(value, name='value', minimum=0):
    if type(value) not in (int, float) or not math.isfinite(value) or value < minimum:
        raise PosterError(f'{name} must be a finite number >= {minimum}')
    return value


def lap(ms):
    number(ms, 'lap time', 1)
    if ms >= 999999999:
        raise PosterError('No-time sentinel cannot be plotted as a lap')
    return f'{int(ms)//60000}:{(int(ms)%60000)/1000:06.3f}'


class AssetBank:
    def __init__(self, entries, root):
        self.root = Path(root).resolve()
        self.entries = {x['id']: x for x in entries}
        if len(self.entries) != len(entries):
            raise PosterError('Duplicate asset ID')
        for item in entries:
            if item.get('origin') != 'real' or not item.get('source_url', '').startswith('https://') or not item.get('credit'):
                raise PosterError('Every asset needs real-source provenance and a credit')
            if item.get('kind') in {'track_photo', 'track_map'} and not all(item.get(k) for k in ('track_id', 'view_id', 'source_image_id')):
                raise PosterError('Track imagery needs a verified track, view and original-image identity')
            if item.get('kind') == 'car_skin' and not all(item.get(k) for k in ('car_model', 'skin_id')):
                raise PosterError('Car imagery needs its actual model and skin identity')

    def path(self, item):
        p = (self.root / item['path']).resolve()
        if not p.is_relative_to(self.root):
            raise PosterError('Asset path escapes asset root')
        return p

    def fetch(self):
        for item in self.entries.values():
            p = self.path(item)
            if not p.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
                request=urllib.request.Request(item.get('download_url', item['source_url']), headers={'User-Agent':'ACE-Poster-Producer/1.0 (https://github.com/assetto-corsa-elite/ace-server-rules)'})
                with urllib.request.urlopen(request, timeout=30) as response:
                    content = response.read(30 * 1024 * 1024 + 1)
                if len(content) > 30 * 1024 * 1024:
                    raise PosterError('Asset exceeds 30 MiB')
                if hashlib.sha256(content).hexdigest() != item['sha256']:
                    raise PosterError('Downloaded asset differs from its pinned source')
                p.write_bytes(content)
            self.open(item['id'])

    def open(self, asset_id, kind=None, track_id=None, car_model=None, skin_id=None):
        if asset_id not in self.entries:
            raise PosterError('Missing real asset: ' + asset_id)
        item = self.entries[asset_id]
        if kind and item['kind'] not in kind:
            raise PosterError('Asset has the wrong purpose')
        for key, expected in [('track_id', track_id), ('car_model', car_model), ('skin_id', skin_id)]:
            if expected is not None and item.get(key) != expected:
                raise PosterError('Asset identity mismatch: ' + key)
        p = self.path(item)
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != item['sha256']:
            raise PosterError('Missing or changed source image: ' + asset_id)
        with Image.open(p) as src:
            image = src.convert('RGBA')
        if item.get('crop'):
            if item['kind'] != 'logo':
                raise PosterError('Registered source crops are restricted to logo extraction')
            image = image.crop(tuple(item['crop']))
        return image


class ViewPlan:
    """One original track view per sequence; different sequences cannot recycle it."""
    def __init__(self, existing=None):
        self.used = dict(existing or {})

    def choose(self, bank, sequence_id, track_id, candidates):
        if not candidates:
            raise PosterError('Supply a real track-view pool for this sequence')
        eligible = [x for x in candidates if x in bank.entries and bank.entries[x].get('track_id') == track_id
                    and bank.entries[x].get('kind') in {'track_photo', 'track_map'}]
        if sequence_id in self.used:
            chosen = self.used[sequence_id]
            if chosen not in eligible:
                raise PosterError('Existing sequence view no longer belongs to this track/pool')
            return chosen
        if any(x not in bank.entries for x in self.used.values()):
            raise PosterError('Retain earlier track-view registry entries when continuing a view plan')
        reserved = [bank.entries[x] for x in self.used.values()]
        for asset_id in eligible:
            item = bank.entries[asset_id]
            if not any(item['source_image_id'] == old.get('source_image_id') or item['sha256'] == old['sha256']
                       or (item['track_id'], item['view_id']) == (old.get('track_id'), old.get('view_id')) for old in reserved):
                self.used[sequence_id] = asset_id
                return asset_id
        raise PosterError('Track views exhausted: add another real view; do not rename or recrop the same photo')


class Generator:
    def __init__(self, config, bank, plan=None, font_regular=None, font_bold=None):
        self.config, self.bank, self.plan = config, bank, plan or ViewPlan()
        if config.get('canvas') != [2200,3300]:raise PosterError('These layouts require a 2200 by 3300 canvas')
        self.regular = self.find_font(font_regular, False)
        self.bold = self.find_font(font_bold, True)
        self.glyph_cache = {}

    @staticmethod
    def find_font(explicit, bold):
        if explicit:
            if not Path(explicit).is_file(): raise PosterError('Font does not exist')
            return explicit
        names = ['/usr/share/fonts/truetype/open-sans/OpenSans-' + ('Bold' if bold else 'Regular') + '.ttf',
                 '/usr/share/fonts/truetype/dejavu/DejaVuSans' + ('-Bold' if bold else '') + '.ttf',
                 'C:/Windows/Fonts/' + ('arialbd.ttf' if bold else 'arial.ttf')]
        for name in names:
            if Path(name).is_file(): return name
        raise PosterError('Supply --font-regular and --font-bold; no usable font was found')

    def font(self, size, bold=False):
        return ImageFont.truetype(self.bold if bold else self.regular, size)

    def text(self, x, y, value, size=34, color=None, bold=False, width=None):
        value = str(value)
        if '\n' in value:
            raise PosterError('Use explicit chart labels, not multiline prose blocks')
        for char in set(value):
            if char.isspace():continue
            key=(char,bold)
            if key not in self.glyph_cache:
                font=self.font(32,bold)
                self.glyph_cache[key]=bytes(font.getmask(char))!=bytes(font.getmask(chr(0x10ffff)))
            if not self.glyph_cache[key]:raise PosterError('Unsupported name/label glyph; supply a verified display label or appropriate font')
        minimum = self.config['minimum_font_size']
        if width:
            while self.draw.textlength(value, font=self.font(size, bold)) > width and size > minimum:
                size -= 1
            if self.draw.textlength(value, font=self.font(size, bold)) > width:
                raise PosterError('Label overflows; change layout instead of dropping data or shrinking below minimum')
        self.draw.text((int(x), int(y)), value, fill=color or self.c['text'], font=self.font(size, bold))

    def image(self, asset_id, box, **identity):
        src = self.bank.open(asset_id, **identity)
        w, h = int(box[2]-box[0]), int(box[3]-box[1])
        src = ImageOps.contain(src, (w,h)) if identity.get('kind') == {'track_map'} else ImageOps.fit(src, (w,h))
        self.canvas.paste(src, (int(box[0]+(w-src.width)/2), int(box[1]+(h-src.height)/2)), src)
        self.asset_ids.add(asset_id)

    def hero(self, view, y=230, height=330):
        item = self.bank.entries[view]
        kind = {item['kind']}
        self.image(view, (60,y,2140,y+height), kind=kind, track_id=self.spec['track_id'])
        if item['kind'] == 'track_photo':
            shade=Image.new('RGBA',(2080,height),(0,0,0,45));self.canvas.paste(shade,(60,y),shade)
        self.draw.line((60,y+height+4,2140,y+height+4),fill=self.c['accent'],width=5)

    def cars(self, drivers, y=610, height=330):
        if len(drivers) < 1 or len(drivers) > 4:
            raise PosterError('Car focal group needs one to four supplied drivers')
        w = (2080-(len(drivers)-1)*35)/len(drivers)
        for i, row in enumerate(drivers):
            x=60+i*(w+35)
            if not row.get('car_asset'):
                raise PosterError('Supply the actual skin for each car focal point')
            self.image(row['car_asset'], (x,y,x+w,y+height),kind={'car_skin'},car_model=row['car_model'],skin_id=row['skin_id'])
            self.draw.line((x,y+height+2,x+w,y+height+2),fill=self.palette[i%len(self.palette)],width=6)
            self.text(x+10,y+height+22,row['name'],36,bold=True,width=w-20)
            if 'best_lap_ms' in row:label=lap(row['best_lap_ms'])
            elif 'finish' in row:label='P'+str(row['finish'])+' / '+str(row['race_gap'])
            else:label=str(row.get('value_label',''))
            if label:self.text(x+10,y+height+72,label,33,color=self.palette[i%len(self.palette)],bold=True,width=w-20)

    def bars(self, rows, title, x,y,w,h, value='value', unit='', label='name', lower_better=False):
        if not rows or len(rows)>self.config['max_comparison_rows']:
            raise PosterError('Comparison needs an explicit non-empty sample; paginate excessive rows')
        self.text(x,y,title,38,bold=True,width=w)
        vals=[number(row[value],value) for row in rows];maximum=max(vals) or 1
        rowh=(h-90)/len(rows)
        if rowh<48:raise PosterError('Comparison too dense; enlarge or split it')
        labelw=min(w*.42,600);barw=w-labelw-220
        for i,(row,v) in enumerate(zip(rows,vals)):
            yy=y+85+i*rowh;color=self.color_map.setdefault(row[label],self.palette[len(self.color_map)%len(self.palette)])
            self.text(x,yy,row[label],30,bold=True,width=labelw-25)
            x0=x+labelw;xx=x0+barw*v/maximum
            self.draw.line((x0,yy+22,x0+barw,yy+22),fill=self.c['grid'],width=4)
            if v:self.draw.line((x0,yy+22,xx,yy+22),fill=color,width=14)
            self.draw.ellipse((xx-9,yy+13,xx+9,yy+31),fill=color)
            self.text(x+w-190,yy,str(row.get('value_label',f'{v:g}{unit}')),29,color=color,bold=True,width=185)
        self.metrics.append({'type':'scaled_comparison','rows':len(rows),'unit':unit,'zero_origin':True,'lower_better':lower_better})

    def pace(self,data,view):
        self.hero(view)
        rows=data['drivers'];valid=[r for r in rows if r.get('best_lap_ms') is not None]
        if not valid:raise PosterError('No classified best lap available')
        valid=sorted(valid,key=lambda r:number(r['best_lap_ms'],'best lap',1))
        self.color_map.update({r['name']:self.palette[i%len(self.palette)] for i,r in enumerate(valid)})
        self.cars(valid[:3],610,300)
        fastest=valid[0]['best_lap_ms']
        compare=[dict(r,value=(r['best_lap_ms']-fastest)/1000,value_label=('FASTEST' if r['best_lap_ms']==fastest else f"+{(r['best_lap_ms']-fastest)/1000:.3f}s")) for r in valid]
        self.bars(compare,'BEST LAP / GAP TO FASTEST (SECONDS)',60,1110,2080,960,lower_better=True)
        workload=sorted([dict(r,value=number(r['laps'],'laps'),value_label=str(r['laps'])) for r in rows],key=lambda r:-r['value'])
        self.bars(workload,'RECORDED LAPS / SELECTED DRIVERS',60,2190,2080,780,unit=' laps')

    def field(self,data,view):
        self.hero(view,230,300)
        rows=data['drivers']
        if not rows or len(rows)>32:raise PosterError('Full field report needs 1-32 rows; split larger fields')
        cols=[(65,'DRIVER'),(800,'BEST LAP'),(1230,'LAPS'),(1510,'CAR / BOP')]
        for x,s in cols:self.text(x,615,s,30,color=self.c['accent'],bold=True)
        rh=min(110,(2320)/len(rows))
        for i,r in enumerate(rows):
            y=705+i*rh
            if i%2==0:self.draw.rectangle((55,y-8,2145,y+rh-15),fill=self.c['panel'])
            self.text(70,y,r['name'],34,bold=True,width=690)
            self.text(800,y,lap(r['best_lap_ms']) if r.get('best_lap_ms') else 'NO TIME',34,color=self.palette[i%6],bold=True)
            self.text(1230,y,number(r['laps'],'laps'),34)
            self.text(1510,y,r.get('car_label','—'),32,width=610)
        self.metrics.append({'type':'necessary_full_field_table','rows':len(rows),'exception':'exact lap times and lap counts'})

    def forecast(self,data,view):
        self.hero(view,230,480)
        self.cars(data['drivers'][:3],760,340)
        self.bars(data['drivers'],data.get('driver_title','DRIVER TITLE BATTLE'),60,1340,2080,750,unit=data.get('driver_unit',' pts'))
        self.bars(data['teams'],data.get('team_title','TEAM TITLE BATTLE'),60,2250,2080,750,unit=data.get('team_unit',' pts'))

    def briefing(self,data,view):
        self.hero(view,230,510)
        self.text(60,825,'SESSION PLAN / CET',42,bold=True)
        sessions=data['sessions'];x0,x1=210,1750;yy=1035
        if len(sessions)!=3:raise PosterError('Briefing needs Practice, Qualifying and Race data')
        self.draw.line((x0,yy,x1,yy),fill=self.c['grid'],width=7)
        clocks=[]
        for session in sessions:
            try:
                hh,mm=map(int,session['time_cet'].split(':'))
                if not (0<=hh<24 and 0<=mm<60):raise ValueError()
            except (ValueError,AttributeError):raise PosterError('Session times must be HH:MM CET')
            clocks.append(hh*60+mm)
        if not clocks[0]<clocks[1]<clocks[2]:raise PosterError('Session clock order must be explicit within one CET day')
        for i,s in enumerate(sessions):
            x=x0+(clocks[i]-clocks[0])/(clocks[-1]-clocks[0])*(x1-x0);col=self.palette[i];self.draw.ellipse((x-16,yy-16,x+16,yy+16),fill=col)
            self.text(x-90,yy-140,s['time_cet'],53,color=col,bold=True)
            self.text(max(65,x-90),yy+60,s['label'],34,bold=True,width=500)
            duration=f"{number(s['minutes'],'duration',1):g} MIN"+(' + 1 LAP' if s.get('extra_lap') else '')
            self.text(max(65,x-90),yy+115,duration,30,color=col,bold=True,width=400)
        start,end=data['pit_window_minutes'];duration=number(data['race_minutes'],'race duration',1)
        if not 0<=start<end<=duration:raise PosterError('Invalid pit window')
        self.text(60,1350,'MANDATORY PIT WINDOW / ELAPSED RACE MINUTES',39,bold=True)
        bx0,bx1=130,2070;by=1520
        self.draw.rounded_rectangle((bx0,by,bx1,by+85),radius=25,fill=self.c['grid'])
        a=bx0+(bx1-bx0)*start/duration;b=bx0+(bx1-bx0)*end/duration
        self.draw.rounded_rectangle((a,by,b,by+85),radius=20,fill=self.c['accent'])
        for t in [0,start,end,duration]:self.text(bx0+(bx1-bx0)*t/duration-15,by+115,str(t),32,bold=True)
        self.text(60,1840,'TRACK LIMITS / WATCH THE CHAT',42,bold=True)
        facts=[(str(data['cut_warnings']),'WARNINGS'),(str(data['restrictor_laps'])+' LAP','RESTRICTOR'),(str(data['wheels_out']),'WHEELS ALLOWED OUT')]
        for i,(v,label) in enumerate(facts):
            x=130+i*720;self.draw.ellipse((x,1950,x+310,2260),outline=self.palette[i],width=11)
            self.text(x+50,2035,v,65,color=self.palette[i],bold=True,width=220);self.text(x-20,2310,label,25,bold=True,width=500)
            if i==0:
                ax=x+390;self.draw.line((ax,2105,ax+190,2105),fill=self.c['grid'],width=8)
                self.draw.polygon([(ax+190,2105),(ax+155,2080),(ax+155,2130)],fill=self.c['grid'])
        self.text(1570,1900,'TRACK TOLERANCE',26,color=self.palette[2],bold=True)
        self.text(60,2500,'RACE GAS PENALTY OFF / CHAT WARNINGS ACTIVE',35,color=self.c['warning'],bold=True)
        if len(data['settings'])>6:raise PosterError('Briefing settings need another panel above six items')
        for i,(name,value) in enumerate(data['settings'].items()):
            x=80+(i%3)*710;y=2660+(i//3)*155
            self.text(x,y,str(value),53,color=self.palette[i%6],bold=True,width=650);self.text(x,y+72,name.upper(),25,width=650)
        self.metrics.extend([{'type':'session_timeline','clock_minutes':clocks,'proportional':True},{'type':'pit_window_scaled','start':start,'end':end,'duration':duration},{'type':'warning_flow'}])

    def rankings(self,data,view):
        # Full tables remain complete, but lengths encode points instead of repeating prose.
        self.hero(view,230,280)
        self.bars(data['drivers'],'COMPLETE DRIVER STANDINGS',60,620,1010,2340,unit=' pts')
        self.bars(data['teams'],'COMPLETE TEAM STANDINGS',1170,620,970,2340,unit=' pts')

    def rank_flow(self,qualifying,race,y=1300,height=1050):
        if not qualifying or not race:raise PosterError('Rank flow needs actual qualifying and race results')
        if {r['id'] for r in qualifying}!={r['id'] for r in race}:raise PosterError('Explicitly reconcile missing qualifying/race identities before drawing a rank flow')
        if len(race)>32:raise PosterError('Rank flow too dense; split the complete report')
        qrank={r['id']:i for i,r in enumerate(qualifying)};rcolor={r['id']:self.palette[i%6] for i,r in enumerate(race)};rh=(height-100)/len(race)
        if rh<43:raise PosterError('Rank-flow labels need more room')
        self.text(60,y,'QUALIFYING TO RACE / COMPLETE ORDER',39,bold=True)
        xq,xr=820,1300;y0=y+100
        for i,r in enumerate(race):
            a=y0+qrank[r['id']]*rh;b=y0+i*rh;c=self.palette[i%6]
            self.draw.line([(xq,a+18),(xq+110,a+18),(xr-110,b+18),(xr,b+18)],fill=c,width=5)
        for column,rows,x in [('qualifying',qualifying,xq),('race',race,xr)]:
            for i,r in enumerate(rows):
                yy=y0+i*rh;c=rcolor[r['id']]
                self.draw.ellipse((x-20,yy-2,x+20,yy+38),fill=c);self.text(x-11,yy,i+1,24,bold=True)
                if column=='qualifying':
                    self.text(65,yy,r['name'],30,bold=True,width=500);self.text(595,yy,lap(r['best_lap_ms']),26,width=200)
                else:
                    self.text(x+42,yy,r['name'],30,bold=True,width=490);self.text(1870,yy,r['race_gap'],25,width=265)
        self.metrics.append({'type':'rank_flow','qualifying_rows':len(qualifying),'race_rows':len(race)})

    def podium_group(self, race, y=480):
        if len(race)<3:raise PosterError('Podium requires three actual classified drivers')
        for col,index in enumerate((1,0,2)):
            row=race[index];x=60+col*710;yy=y+(0 if index==0 else 65);height=390 if index==0 else 325
            self.image(row['car_asset'],(x,yy,x+660,yy+height),kind={'car_skin'},car_model=row['car_model'],skin_id=row['skin_id'])
            color=self.palette[index];self.draw.line((x,yy+height+4,x+660,yy+height+4),fill=color,width=7)
            self.text(x+5,yy+height+20,'P'+str(index+1),65,color=color,bold=True)
            self.text(x+115,yy+height+30,row['name'],34,bold=True,width=535)
            self.text(x+115,yy+height+80,row['race_gap'],32,color=color,bold=True,width=535)
        self.metrics.append({'type':'podium','order_left_to_right':[2,1,3]})

    def podium(self,data,view):
        self.hero(view,230,350)
        self.podium_group(data['race'],720)
        gaps=[dict(r,value=r['gap_seconds'],value_label=r['race_gap']) for r in data['race'][:3]]
        self.bars(gaps,'PODIUM / GAP TO THE WINNER',60,1400,2080,760,unit='s',lower_better=True)
        self.text(60,2320,'GRID TO FINISH / PODIUM DRIVERS',40,bold=True)
        qrank={r['id']:i+1 for i,r in enumerate(data['qualifying'])}
        for i,row in enumerate(data['race'][:3]):
            y=2430+i*150;self.text(60,y,row['name'],38,bold=True,width=800)
            self.text(1000,y,'Q'+str(qrank[row['id']]),45,color=self.palette[i],bold=True)
            self.draw.line((1190,y+35,1710,y+35),fill=self.palette[i],width=9)
            self.draw.polygon([(1710,y+35),(1675,y+10),(1675,y+60)],fill=self.palette[i])
            self.text(1800,y,'P'+str(i+1),50,color=self.palette[i],bold=True)
        self.metrics.append({'type':'grid_finish_pairs','drivers':3})

    def classification(self,data,view):
        self.hero(view,230,350)
        self.rank_flow(data['qualifying'],data['race'],720,2230)

    def standings(self,data,view):
        self.hero(view,230,350)
        self.bars(data['rows'],data['chart_title'],60,720,2080,2230,unit=data['unit'])

    def teams(self,data,view):
        self.hero(view,230,350)
        self.text(60,680,'TEAM QUALIFYING / GAPS TO POLE',42,bold=True)
        teams=data['teams']
        if not teams or len(teams)>12:raise PosterError('Team comparisons need pagination above 12 teams')
        members=[m for t in teams for m in t['members']];fastest=min(number(m['best_lap_ms'],'best lap',1) for m in members)
        maximum=max((m['best_lap_ms']-fastest)/1000 for m in members) or 1
        for i,t in enumerate(teams):
            y=800+i*min(210,2200/len(teams));self.text(60,y,t['name'],32,bold=True,width=2050)
            if len(t['members'])>2:raise PosterError('Team layout supports at most two actual members per panel')
            for j,m in enumerate(t['members']):
                yy=y+60+j*62;gap=(m['best_lap_ms']-fastest)/1000;xx=680+1180*gap/maximum;c=self.palette[j]
                self.text(65,yy,m['name'],28,width=580);self.draw.line((680,yy+18,xx,yy+18),fill=c,width=12)
                self.draw.ellipse((xx-9,yy+9,xx+9,yy+27),fill=c);self.text(1900,yy,lap(m['best_lap_ms']),28,color=c,width=230)
        self.metrics.append({'type':'paired_team_gaps','teams':len(teams),'members':len(members)})

    def consistency(self,data,view):
        self.hero(view,230,350)
        rows=data['drivers']
        for r in rows:
            number(r['consistency_percent'],'consistency');number(r['variation_seconds'],'variation')
            if r['consistency_percent']>100:raise PosterError('Consistency percentage exceeds 100')
        self.bars([dict(r,value=r['consistency_percent'],value_label=f"{r['consistency_percent']:.2f}%") for r in rows],
                  'CONSISTENCY / PERCENT',60,720,2080,900,unit='%')
        self.bars([dict(r,value=r['variation_seconds']) for r in rows],
                  'SELECTED-LAP VARIATION / SECONDS',60,1870,2080,1050,unit='s',lower_better=True)
        if not data.get('method'):raise PosterError('Consistency requires its source method and sample definition')
        self.metrics.append({'type':'consistency_and_variation','method':data['method']})

    def results(self,data,view):
        race=data['race'];top=[]
        for i,row in enumerate(race[:3]):top.append(dict(row,finish=i+1))
        self.podium_group(top,450)
        gaps=[dict(r,value=number(r['gap_seconds'],'gap'),value_label=('WIN' if i==0 else '+'+str(r['gap_seconds'])+'s')) for i,r in enumerate(race[:3])]
        self.bars(gaps,'PODIUM / FINISHING GAPS IN SECONDS',60,1010,2080,380,lower_better=True)
        self.rank_flow(data['qualifying'],race,1460,1030)
        teams=data['teams'];self.text(60,2590,'TEAM FINISHES',38,bold=True)
        if len(teams)>12:raise PosterError('Team panel needs pagination')
        for i,team in enumerate(teams):
            x=60+(i%2)*1060;y=2670+(i//2)*66
            self.text(x,y,team['name'],27,bold=True,width=680)
            for j,pos in enumerate(team['finishes']):
                if j>1:raise PosterError('Supply a larger layout for teams with more than two finishes')
                xx=x+755+j*112;self.draw.rounded_rectangle((xx,y-2,xx+94,y+44),radius=8,fill=self.c['accent'] if pos<=3 else self.c['panel']);self.text(xx+10,y,'P'+str(pos),26,bold=True)
        self.metrics.append({'type':'team_finish_pairs','teams':len(teams)})

    def series(self,data,view):
        self.hero(view,230,350)
        self.text(60,660,data['chart_title'],43,bold=True,width=2060)
        series=data['series']
        if not series or len(series)>len(self.palette):raise PosterError('Paginate series beyond the distinct color palette; preserve the full field across panels')
        points=[p for s in series for p in s['values'] if p[1] is not None]
        if not points:raise PosterError('No recorded chart samples')
        for p in points:
            number(p[0],'x');number(p[1],'y',-1e9)
        xmin,xmax=min(p[0] for p in points),max(p[0] for p in points);ymin,ymax=min(p[1] for p in points),max(p[1] for p in points)
        if xmin==xmax:raise PosterError('Time series needs at least two x observations')
        if ymin==ymax:ymax=ymin+1
        x0,x1,y0,y1=200,2080,840,2460
        def xy(p):
            frac=(p[1]-ymin)/(ymax-ymin)
            return (x0+(p[0]-xmin)/(xmax-xmin)*(x1-x0),y0+frac*(y1-y0) if data.get('lower_is_top') else y1-frac*(y1-y0))
        for i in range(6):
            yy=y0+i*(y1-y0)/5;self.draw.line((x0,yy,x1,yy),fill=self.c['grid'],width=2)
            v=ymin+i*(ymax-ymin)/5 if data.get('lower_is_top') else ymax-i*(ymax-ymin)/5
            self.text(60,yy-18,f'{v:.1f}',26,width=130)
        for i in range(7):
            v=xmin+i*(xmax-xmin)/6;x=x0+i*(x1-x0)/6
            self.text(x-15,y1+35,f'{v:g}',25)
        for i,s in enumerate(series):
            color=self.palette[i%6];segment=[]
            for p in s['values']:
                if p[1] is None:
                    if len(segment)>1:self.draw.line(segment,fill=color,width=5)
                    segment=[]
                else:segment.append(xy(p))
            if len(segment)>1:self.draw.line(segment,fill=color,width=5)
            xx=60+(i%3)*710;yy=2650+(i//3)*59;self.draw.line((xx,yy+18,xx+60,yy+18),fill=color,width=7);self.text(xx+78,yy,s['name'],26,width=605)
        self.text(200,2525,data['x_label'],30);self.text(60,760,data['y_label'],29,color=self.c['muted'])
        self.metrics.append({'type':'recorded_series','series':len(series),'samples':len(points),'method':data['method']})

    def render(self,spec,destination):
        role=spec['role']
        if role not in self.config['roles']:raise PosterError('Unknown poster role')
        profile=self.config['roles'][role]
        if role=='temporary_results' and spec.get('status')!='temporary':raise PosterError('Temporary results require explicit temporary status')
        if any(k in spec for k in ('body','paragraphs','bullets')):raise PosterError('Poster input is data, not a copy of the post')
        self.spec=spec;self.c=self.config['colors'];self.palette=self.config['palette'];self.asset_ids=set();self.metrics=[];self.color_map={}
        self.canvas=Image.new('RGB',(2200,3300),self.c['background']);self.draw=ImageDraw.Draw(self.canvas)
        view=self.plan.choose(self.bank,spec['sequence_id'],spec['track_id'],spec['track_views'])
        # Verify the chosen view even for a composition that does not display photography.
        self.bank.open(view,kind={'track_photo','track_map'},track_id=spec['track_id'])
        self.image(spec['logo_asset'],(60,45,225,180),kind={'logo'})
        self.text(270,45,spec['title'].upper(),67,bold=True,width=1860)
        self.text(275,145,spec['track_label']+' / '+spec['round_label'],29,color=self.c['accent'],bold=True,width=1850)
        self.draw.rectangle((0,0,2200,14),fill=self.c['accent'])
        if spec.get('status')=='temporary':
            if profile['layout']!='results':raise PosterError('Temporary status needs the complete result composition')
            def has_points(v):
                if isinstance(v,dict):return any('point' in k.lower() or has_points(x) for k,x in v.items())
                if isinstance(v,list):return any(has_points(x) for x in v)
                return False
            if has_points(spec['data']):raise PosterError('Temporary visuals cannot contain points')
            self.draw.rounded_rectangle((60,240,2140,355),radius=15,fill=self.c['warning'])
            self.text(95,255,'TEMPORARY RESULTS',64,color=self.c['background'],bold=True)
            self.text(1100,282,'PENDING RACE REVIEW',34,color=self.c['background'],bold=True)
        elif profile['layout']=='results':
            self.text(60,270,spec.get('status_label','RESULTS'),48,color=self.c['accent'],bold=True)
        getattr(self,profile['layout'])(spec['data'],view)
        self.draw.line((60,3120,2140,3120),fill=self.c['accent'],width=3)
        note=spec.get('method_note','')
        if note:self.text(60,3142,note,23,color=self.c['muted'],width=2080)
        credits=' / '.join(dict.fromkeys(self.bank.entries[x]['credit'] for x in sorted(self.asset_ids)))
        # Full provenance remains in the sidecar; short credits stay legible on the poster.
        self.text(60,3200,credits,21,color=self.c['muted'],width=2080)
        if spec.get('status')=='temporary':self.text(60,3240,'TEMPORARY — SUBJECT TO RACE REVIEW',25,color=self.c['warning'],bold=True)
        destination=Path(destination);destination.parent.mkdir(parents=True,exist_ok=True);self.canvas.save(destination,optimize=True)
        record={'poster_id':spec['id'],'role':role,'layout':profile['layout'],'sequence_id':spec['sequence_id'],
                'track_view':view,'assets':[self.bank.entries[x] for x in sorted(self.asset_ids)],'visual_encodings':self.metrics,'method_note':spec.get('method_note',''),
                'table_exception':profile.get('table_exception'),'sha256':hashlib.sha256(destination.read_bytes()).hexdigest(),
                'requires_visual_review':True,'review_status':'pending'}
        destination.with_suffix('.design.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
        return record


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--bundle',type=Path,required=True);p.add_argument('--asset-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--download-assets',action='store_true');p.add_argument('--font-regular');p.add_argument('--font-bold');args=p.parse_args()
    bundle=read(args.bundle);bank=AssetBank(bundle['assets'],args.asset_root)
    if args.download_assets:bank.fetch()
    args.output.mkdir(parents=True,exist_ok=True);state=args.output/'track-view-usage.json';plan=ViewPlan(read(state) if state.exists() else {})
    gen=Generator(read(ROOT/'config/posters.json'),bank,plan,args.font_regular,args.font_bold);results=[]
    for spec in bundle['posters']:results.append(gen.render(spec,args.output/(spec['id']+'.png')))
    state.write_text(json.dumps(plan.used,indent=2)+'\n');print(json.dumps({'generated':len(results),'visual_review':'required','view_plan':plan.used},indent=2))


if __name__=='__main__':
    main()
