import urllib.error
import time, re,unicodedata,csv,io,json,math,datetime as dt,hashlib,urllib.request,os,statistics
from pathlib import Path
ROOT=Path(__file__).parent
BASE='https://raw.githubusercontent.com/oladeeayo/open-matchday/master/data/'
LEAGUES=[('ENG_1_premier-league','Premier League','Anglia'),('ESP_1_la-liga','La Liga','Hiszpania'),('GER_1_bundesliga','Bundesliga','Niemcy'),('ITA_1_serie-a','Serie A','Włochy'),('FRA_1_ligue-1','Ligue 1','Francja'),('POR_1_primeira-liga','Primeira Liga','Portugalia'),('NED_1_eredivisie','Eredivisie','Holandia'),('POL_1_ekstraklasa','Ekstraklasa','Polska'),('BEL_1_pro-league','Pro League','Belgia'),('TUR_1_super-lig','Süper Lig','Turcja'),('UEFA_1_champions-league','Liga Mistrzów','Europa'),('UEFA_1_europa-league','Liga Europy','Europa'),('UEFA_1_conference-league','Liga Konferencji','Europa')]
CACHE={}
def cached(key,ttl,fn):
 entry=CACHE.get(key,{})
 if time.time()-entry.get("at",0)<ttl:return entry["value"]
 try:
  value=fn();CACHE[key]={"at":time.time(),"value":value};return value
 except Exception:
  if "value" in entry:return entry["value"]
  raise
def fetch(folder,kind,season):
 return cached("csv:"+folder+kind+season,21600 if kind=="fixtures" else 3600,lambda:fetch_raw(folder,kind,season))
def fetch_raw(folder,kind,season):
 with urllib.request.urlopen(BASE+folder+'/'+kind+'_'+season+'.csv',timeout=20) as r:return list(csv.DictReader(io.StringIO(r.read().decode('utf-8-sig'))))
def num(r,k):
 try:
  n=int(r[k]);return n if n>=0 else None
 except (ValueError,TypeError,KeyError):return None
def pair(r,k):
 if k.startswith('goals'):
  a,b=num(r,'ft_home'),num(r,'ft_away');h,j=num(r,'ht_home'),num(r,'ht_away')
  if k.endswith('1h'):return h,j
  if k.endswith('2h'):return (a-h,b-j) if None not in (a,b,h,j) and a>=h and b>=j else (None,None)
  return a,b
 suffix='_1h' if k.endswith('1h') else '_2h' if k.endswith('2h') else ''
 return num(r,'home_corners'+suffix),num(r,'away_corners'+suffix)
def distribution(mean,var):
 if mean<=0:return [1.0]+[0.0]*80
 if var>mean+0.01:
  r=mean*mean/(var-mean);p=r/(r+mean);out=[p**r]
  for k in range(1,81):out.append(out[-1]*(k-1+r)/k*(1-p))
 else:
  out=[math.exp(-mean)]
  for k in range(1,81):out.append(out[-1]*mean/k)
 return out
def predict(rows,m,n,k):
 h,a=m['home'],m['away'];hist=[]
 for team in (h,a):
  vals=[]
  for r in rows:
   if r['date']>=m['date'] or team not in (r['home'],r['away']):continue
   x,y=pair(r,k)
   if None in (x,y):continue
   vals.append(((x,y) if r['home']==team else (y,x),r['home']==team))
  hist.append(vals[-n:])
 if min(map(len,hist))<5:return None
 def avg(v,i,home):
  weights=[(j+1)*(1.5 if x[1]==home else 1) for j,x in enumerate(v)]
  return sum(w*x[0][i] for w,x in zip(weights,v))/sum(weights)
 hm=(avg(hist[0],0,True)+avg(hist[1],1,False))/2;am=(avg(hist[1],0,False)+avg(hist[0],1,True))/2
 direct=[pair(r,k) if r['home']==h else pair(r,k)[::-1] for r in rows if r['date']<m['date'] and {r['home'],r['away']}=={h,a}]
 direct=[x for x in direct if None not in x][-5:]
 if len(direct)>=3:
  hm=.93*hm+.07*statistics.mean(x[0] for x in direct);am=.93*am+.07*statistics.mean(x[1] for x in direct)
 mean=hm if k.endswith('_home') else am if k.endswith('_away') else hm+am
 vals=[sum(x[0]) for v in hist for x in v] if not k.endswith(('_home','_away')) else [x[0][0] for x in hist[0 if k.endswith('_home') else 1]]
 dist=distribution(mean,statistics.variance(vals));lines=[]
 for i in range(0,20 if k.startswith('corners') else 8):
  p=round(100*min(1,sum(dist[:i+1])));lines.extend([dict(side='Under',line=i+.5,p=p),dict(side='Over',line=i+.5,p=100-p)])
 return dict(mean=round(mean,1),reliability='wysoka' if min(map(len,hist))>=10 and min(map(len,hist))==n else 'średnia' if min(map(len,hist))>=8 else 'niska',lines=lines)
def history(rows,m,team=None):
 out=[]
 for r in rows:
  if r['date']>=m['date']:continue
  if team and team not in (r['home'],r['away']):continue
  if not team and {r['home'],r['away']}!={m['home'],m['away']}:continue
  a,b=pair(r,'goals');c,d=pair(r,'corners')
  out.append(dict(date=r['date'],home=r['home'],away=r['away'],goals=f'{a}:{b}' if None not in (a,b) else 'brak',corners=f'{c}:{d}' if None not in (c,d) else 'brak',**{k:':'.join(map(str,pair(r,k))) for k in ('corners_1h','corners_2h','goals_1h','goals_2h') if None not in pair(r,k)}))
 return out[-20:][::-1]
ESPN={'Premier League':'eng.1','La Liga':'esp.1','Bundesliga':'ger.1','Serie A':'ita.1','Ligue 1':'fra.1','Primeira Liga':'por.1','Eredivisie':'ned.1','Ekstraklasa':'pol.1','Pro League':'bel.1','Süper Lig':'tur.1','Liga Mistrzów':'uefa.champions','Liga Europy':'uefa.europa','Liga Konferencji':'uefa.europa.conf'}
INTERNATIONAL={'Mistrzostwa Świata':'fifa.world','Klubowe Mistrzostwa Świata':'fifa.cwc','Eliminacje MŚ UEFA':'fifa.worldq.uefa','Eliminacje MŚ CONMEBOL':'fifa.worldq.conmebol','Eliminacje MŚ AFC':'fifa.worldq.afc','Eliminacje MŚ CAF':'fifa.worldq.caf','Eliminacje MŚ CONCACAF':'fifa.worldq.concacaf','Eliminacje MŚ OFC':'fifa.worldq.ofc','Mistrzostwa Europy':'uefa.euro','Eliminacje ME':'uefa.euroq','Liga Narodów':'uefa.nations','Mecze towarzyskie':'fifa.friendly'}
ESPN.update(INTERNATIONAL)
def intl_row(ev):
 c=ev['competitions'][0];status=c.get('status',ev.get('status',{})).get('type',{})
 if status.get('name') not in ('STATUS_FULL_TIME','STATUS_FINAL'):return None
 teams={x['homeAway']:x for x in c['competitors']};r={'date':ev['date'][:10]}
 for k in ('home','away'):
  t=teams[k];r[k]=t['team'].get('displayName') or t['team']['name'];r['ft_'+k]=int(t['score'])
  periods=t.get('linescores',[])
  if periods:
   try:r['ht_'+k]=int(periods[0]['value'])
   except (KeyError,ValueError,TypeError):pass
 return r

def intl_corners(league,event,teams):
 if str(event).startswith('ss-'):return sofa_corners(event)
 if str(event).startswith('fm-'):return {}
 d=espn_json(league,'summary?event='+str(event));out={}
 for t in d.get('boxscore',{}).get('teams',[]):
  side=next((k for k in ('home','away') if str(teams[k]['team']['id'])==str(t.get('team',{}).get('id'))),None)
  if side:
   for st in t.get('statistics',[]):
    if st.get('name') in ('wonCorners','cornerKicks','corners'):
     try:out[side]=int(st['displayValue'])
     except (KeyError,ValueError,TypeError):pass
 return out if len(out)==2 and min(out.values())>=0 else {}

def international_matches(today,old):
 from zoneinfo import ZoneInfo
 zone=ZoneInfo('Europe/Warsaw');out=[];hist={};cache=old.get('intl_history',{});budget=60
 for league,code in INTERNATIONAL.items():
  try:
   dates=(today-dt.timedelta(days=1)).strftime('%Y%m%d')+'-'+(today+dt.timedelta(days=14)).strftime('%Y%m%d')
   events=scoreboard_events(league,today)
   if events:
    # Cache historical scoreboards for seven days; only fetch corner summaries for relevant teams.
    entry=cache.get(league,{})
    if entry.get('date','')<str(today-dt.timedelta(days=7)):
     try:
      past=espn_json(league,'scoreboard?limit=1000&dates='+(today-dt.timedelta(days=730)).strftime('%Y%m%d')+'-'+(today-dt.timedelta(days=1)).strftime('%Y%m%d')).get('events',[])
      rr=[];previous={x.get('event'):x for x in entry.get('rows',[])}
      for e in past:
       try:
        r=intl_row(e)
        if r:
         r['event']=str(e['id']);r['team_ids']={x['homeAway']:str(x['team']['id']) for x in e['competitions'][0]['competitors']}
         for k in ('home_corners','away_corners'):
          if k in previous.get(r['event'],{}):r[k]=previous[r['event']][k]
         rr.append(r)
       except (KeyError,ValueError,TypeError,IndexError):pass
      entry={'date':str(today),'rows':rr};cache[league]=entry
     except Exception as e:print('International history',league,e)
    hist[league]=entry.get('rows',[])
   for ev in events:
    try:
     c=ev['competitions'][0];teams={x['homeAway']:x for x in c['competitors']};kick=dt.datetime.fromisoformat(ev['date'].replace('Z','+00:00'));local=kick.astimezone(zone);status=c.get('status',ev.get('status',{})).get('type',{});state=status.get('state');finished=status.get('completed') and status.get('name') in ('STATUS_FULL_TIME','STATUS_FINAL','STATUS_FINAL_AET','STATUS_FINAL_PEN')
     m={'id':'intl-'+code+'-'+str(ev['id']),'league':league,'country':'Europa' if code.startswith('uefa.') else 'Świat','date':local.date().isoformat(),'local_date':local.date().isoformat(),'time':local.strftime('%H:%M'),'kickoff':kick.isoformat(),'status':'finished' if finished else 'scheduled','live_state':state,'status_detail':status.get('name',''),'predictions':{},'form':{},'h2h':[],'extra_source':'ESPN','score':None}
     for k in ('home','away'):
      t=teams[k]['team'];m[k]=t.get('displayName') or t['name'];m[k+'_crest']=t.get('logo') or next((x.get('href') for x in t.get('logos',[]) if x.get('href')),None)
     if finished or state=='in':
      try:m['score']=[int(teams[k]['score']) for k in ('home','away')]
      except (KeyError,ValueError,TypeError):pass
     if finished and status.get('name') in ('STATUS_FULL_TIME','STATUS_FINAL'):
      try:
       rr=intl_row(ev);cc=intl_corners(league,ev['id'],teams)
       if cc:m['actual_corners']=[cc['home'],cc['away']]
       if rr and None not in pair(rr,'goals_1h'):m['actual_periods']={k:list(pair(rr,k)) for k in ('goals_1h','goals_2h') if None not in pair(rr,k)}
      except Exception as e:print('International result',league,e)
     out.append(m)
    except (KeyError,ValueError,TypeError,IndexError) as e:print('International event',league,e)
  except Exception as e:
   print('International scoreboard',league,e)
   out.extend(dict(m,live_state=None) for m in old.get('matches',[]) if m.get('league')==league and str(today-dt.timedelta(days=1))<=m.get('date','')<=str(today+dt.timedelta(days=14)))
 for m in out:
  league=m['league'];club=league=='Klubowe Mistrzostwa Świata';rows={}
  for lg,rr in cache.items():
   if (lg=='Klubowe Mistrzostwa Świata')!=club:continue
   for r in rr.get('rows',[]):rows[(r['date'],r['home'],r['away'])]=(lg,r)
  relevant=sorted(rows.values(),key=lambda x:x[1]['date'])
  for team in (m['home'],m['away']):
   for lg,r in reversed([x for x in relevant if team in (x[1]['home'],x[1]['away']) and x[1]['date']<m['date']][-20:]):
    if budget<=0:break
    if 'home_corners' in r:continue
    budget-=1
    try:
     cc=intl_corners(lg,r['event'],{k:{'team':{'id':v}} for k,v in r['team_ids'].items()})
     if cc:r.update(home_corners=cc['home'],away_corners=cc['away'])
    except Exception as e:print('International corners',lg,e)
  rr=[r for lg,r in relevant];m['predictions']={str(n):{k:predict(rr,m,n,k) for k in (*MARKETS,'corners_home','corners_away','goals_home','goals_away')} for n in (5,10,15,20)};m['form']={t:history(rr,m,t) for t in (m['home'],m['away'])};m['h2h']=history(rr,m)
 old['intl_history']=cache
 return out
def norm(v):
 return re.sub(r'[^a-z0-9]','',unicodedata.normalize('NFKD',v.lower().replace('ı','i').replace('ł','l')).encode('ascii','ignore').decode())
ALIASES={'manutd':'manchesterunited','mancity':'manchestercity','spurs':'tottenhamhotspur','nottmforest':'nottinghamforest','newcastle':'newcastleunited','brighton':'brightonhovealbion','bayernmunich':'bayernmunich','psg':'parissaintgermain','inter':'intermilan','eyupspor':'eyupspor','konyaspor':'konyaspor','athleticbilbao':'athleticclub','atleticomadrid':'atleticomadrid','bayern':'bayernmunich','dortmund':'borussiadortmund','sporting':'sportingcp','wolves':'wolverhamptonwanderers'}
ALIASES.update({'hull':'hullcity','leeds':'leedsunited','ipswich':'ipswichtown','coventry':'coventrycity','westham':'westhamunited','racingclub':'racingsantander','rracingclub':'racingsantander','realracingclub':'racingsantander','racingdesantander':'racingsantander','sevillafc':'sevilla','tottenham':'tottenhamhotspur','manunited':'manchesterunited','nottingham':'nottinghamforest','brightonandhovealbion':'brightonhovealbion'})
def crests(league):
 return cached("crests:"+league,604800,lambda:crests_raw(league))
def crests_raw(league):
 try:
  url='https://site.api.espn.com/apis/site/v2/sports/soccer/'+ESPN[league]+'/teams?limit=100'
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'}),timeout=15) as r:d=json.load(r)
  out={}
  for sport in d.get('sports',[]):
   for lg in sport.get('leagues',[]):
    for item in lg.get('teams',[]):
     t=item['team'];logos=t.get('logos',[])
     if not logos:continue
     u=logos[0].get('href','')
     if not u.startswith('https://'):continue
     for k in ('displayName','shortDisplayName','name','location','abbreviation'):
      if t.get(k):out[t[k]]=u
  return out
 except Exception as e:
  print('ESPN logos',league,str(e));return {}
def logo_for(logos,name):
 keys=namekeys(name)
 hits={v for k,v in logos.items() if keys & namekeys(k)}
 return next(iter(hits)) if len(hits)==1 else None
def espn_json(league,path):
 codes=[ESPN[league]]+{'Puchar Polski':['pol.puchar_polski'],'Taça de Portugal':['por.taca_de_portugal'],'Taça da Liga':['por.league_cup'],'Türkiye Kupası':['tur.turkish_cup']}.get(league,[])
 for code in codes:
  if path.startswith('scoreboard?dates=') and code in FAILED_CODES:continue
  url='https://site.api.espn.com/apis/site/v2/sports/soccer/'+code+'/'+path
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'}),timeout=10) as r:return json.load(r)
  except Exception as e:
   last=e
   if path.startswith('scoreboard?dates=') and isinstance(e,urllib.error.HTTPError) and e.code==400:FAILED_CODES.add(code)
 raise locals().get('last',RuntimeError('ESPN identifier rejected'))
def teamkeys(t):
 return set().union(*(namekeys(t[k]) for k in ('displayName','shortDisplayName','name','location','abbreviation') if t.get(k)))
# Explicit club aliases; never use fuzzy substring matching.
ALIASES.update({
 'rcdespanyoldebarcelona':'espanyol','rcdespanyol':'espanyol','espanyolbarcelona':'espanyol',
 'atleticodemadrid':'atleticomadrid','atletico':'atleticomadrid',
 'celta':'celtavigo','rcceltadevigo':'celtavigo','celtadevigo':'celtavigo','rccelta':'celtavigo',
 'deportivoalaves':'alaves','rcdeportivo':'deportivolacoruna','deportivo':'deportivolacoruna','rcdeportivodelacoruna':'deportivolacoruna',
 'realracingclubdesantander':'racingsantander','racingdesantander':'racingsantander',
 'istanbulbasaksehir':'basaksehir','istanbulbasaksehirfk':'basaksehir','erzurumspor':'erzurumspor','bb erzurumspor'.replace(' ',''):'erzurumspor','buyuksehirbelediyeerzurumspor':'erzurumspor',
 'internazionale':'intermilan','parissg':'parissaintgermain','olympiquemarseille':'marseille','olympiquelyonnais':'lyon',
 'bayer04leverkusen':'bayerleverkusen','borussiamgladbach':'borussiamonchengladbach','gladbach':'borussiamonchengladbach',
 'sportinglisbon':'sportingcp','sportingclubedeportugal':'sportingcp','psveindhoven':'psv',
 'clubbruggekv':'clubbrugge','unionstgilloise':'unionsaintgilloise'})
# Exact aliases observed in the 0.10 diagnostic logs.
ALIASES.update({
 '1fsvmainz05':'mainz','fsvmainz05':'mainz','mainz05':'mainz',
 '1fckoln':'cologne','fckoln':'cologne','koln':'cologne','fccologne':'cologne',
 'sv07elversberg':'elversberg','07elversberg':'elversberg','svelversberg':'elversberg',
 'hamburgersv':'hamburg','hamburgsv':'hamburg','hamburger':'hamburg',
 'fcbayernmunchen':'bayernmunich','bayernmunchen':'bayernmunich',
 'stadebrestois29':'brest','stadebrestois':'brest','olympiquedemarseille':'marseille',
 'ogcnice':'nice','estactroyes':'troyes','staderennaisfc':'rennes','staderennais':'rennes',
 'angerssco':'angers','estrelaamadora':'estrela',
 'maritimom':'maritimo','slbenfica':'benfica','estorilpraia':'estoril',
 'excelsiorrotterdam':'excelsior','azalkmaar':'az','erzurumbb':'erzurumspor',
 'amedsfk':'amedspor','amed':'amedspor','losclille':'lille','losc':'lille','rcstrasbourgal sace'.replace(' ',''):'strasbourg','strasbourgal sace'.replace(' ',''):'strasbourg','havreathleticclub':'lehavre','lehavreac':'lehavre'})
def namekeys(v):
 words=re.findall(r'[a-z0-9]+',unicodedata.normalize('NFKD',v.lower().replace('ı','i').replace('ł','l')).encode('ascii','ignore').decode())
 raw=norm(v);variants={raw}
 affixes={'fc','cf','sc','sk','fk','ca','rc','rcd','ud','cd','ac','as','ssc','sv','vfb','vfl','kv','krc','ks','mks'}
 while len(words)>1 and words[0] in affixes:words.pop(0)
 while len(words)>1 and words[-1] in affixes:words.pop()
 variants.add(''.join(words))
 return {ALIASES.get(k,k) for k in variants if k}
# Exact country and competition aliases for the reserve daily scoreboard.
RESERVE={
 'Ekstraklasa':('POL',('ekstraklasa',)), 'Puchar Polski':('POL',('fa cup','polish cup','puchar polski')),
 'Türkiye Kupası':('TUR',('cup','turkish cup','turkiye kupasi','ziraat turkiye kupasi')),
 'KNVB Beker':('NED',('knvb cup','knvb beker','cup')),
 'Croky Cup':('BEL',('cup','belgian cup','croky cup')),
 'Taça da Liga':('POR',('league cup','taca da liga','allianz cup')),
 'Premier League':('ENG',('premier league',)), 'La Liga':('ESP',('laliga','la liga')),
 'Bundesliga':('GER',('bundesliga',)), 'Serie A':('ITA',('serie a',)), 'Ligue 1':('FRA',('ligue 1',)),
 'Primeira Liga':('POR',('liga portugal','primeira liga')), 'Eredivisie':('NED',('eredivisie',)),
 'Pro League':('BEL',('first division a','pro league','belgian pro league','jupiler pro league')),
 'Süper Lig':('TUR',('super lig',)), 'FA Cup':('ENG',('fa cup',)), 'EFL Cup':('ENG',('efl cup','league cup','carabao cup')),
 'Copa del Rey':('ESP',('copa del rey',)), 'DFB Pokal':('GER',('dfb pokal','dfb cup')),
 'Coppa Italia':('ITA',('coppa italia',)), 'Coupe de France':('FRA',('coupe de france',)),
 'Taça de Portugal':('POR',('taca de portugal','fa cup')), 'Liga Mistrzów':('',('champions league','uefa champions league')),
 'Liga Europy':('',('europa league','uefa europa league')), 'Liga Konferencji':('',('conference league','uefa conference league')),
 'Mistrzostwa Świata':('',('world cup','fifa world cup')), 'Klubowe Mistrzostwa Świata':('',('club world cup','fifa club world cup')),
 'Mistrzostwa Europy':('',('euro','european championship')), 'Eliminacje ME':('',('euro qualification','euro qualifiers')),
 'Liga Narodów':('',('uefa nations league','nations league')), 'Mecze towarzyskie':('',('friendlies','international friendlies')),
 **{'Eliminacje MŚ '+k:('',('world cup qualification '+v,'world cup qualifiers '+v)) for k,v in [('UEFA','uefa'),('CONMEBOL','conmebol'),('AFC','afc'),('CAF','caf'),('CONCACAF','concacaf'),('OFC','ofc')]}}
FAILED_CODES=set(); SOURCE_REPORT={}; RESERVE_ERRORS={}

def reserve_day(day):
 if day in RESERVE_ERRORS:raise RuntimeError(RESERVE_ERRORS[day])
 def get():
  url='https://www.fotmob.com/api/data/matches?date='+day+'&timezone=UTC'
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'}),timeout=10) as r:d=json.load(r)
  if not isinstance(d.get('leagues'),list):raise ValueError('missing leagues')
  return d
 try:return cached('reserve:'+day,240 if day<=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d') else 21600,get)
 except Exception as e:
  RESERVE_ERRORS[day]=str(e);print("FotMob failure",day,repr(e));raise

def reserve_events(league,day):
 country,aliases=RESERVE[league];out=[]
 for lg in reserve_day(day)['leagues']:
  if country and lg.get('ccode','').upper()!=country:continue
  if norm(lg.get('name','')) not in {norm(x) for x in aliases}:continue
  for m in lg.get('matches',[]):
   try:
    st=m['status'];reason=st.get('reason') or {};short=reason.get('short','');finished=bool(st.get('finished'));cancel=bool(st.get('cancelled') or short in ('PP','Postp','Canc','Abd'));started=bool(st.get('started'))
    if cancel:state='pre';name='STATUS_POSTPONED'
    elif finished:state='post';name='STATUS_FULL_TIME' if short=='FT' else 'STATUS_FINAL_AET' if short in ('AET','ET') else 'STATUS_FINAL_PEN' if short in ('Pen','PEN') else 'STATUS_UNKNOWN'
    else:state='in' if started else 'pre';name='STATUS_IN_PROGRESS' if started else 'STATUS_SCHEDULED'
    kick=st.get('utcTime') or dt.datetime.fromtimestamp(float(m['timeTS'])/1000,dt.timezone.utc).isoformat();teams=[]
    for side in ('home','away'):
     t=m[side];team={'id':str(t['id']),'displayName':t.get('longName') or t['name'],'name':t['name']};c={'homeAway':side,'team':team}
     if t.get('score') is not None:c['score']=t['score']
     teams.append(c)
    out.append({'id':'fm-'+str(m['id']),'date':kick,'source':'FotMob','competitions':[{'competitors':teams,'status':{'type':{'name':name,'state':state,'completed':finished and not cancel}}}]})
   except (KeyError,ValueError,TypeError) as e:print('Reserve event',league,e)
 return out

SOFA_ERRORS={}
SOFA_COUNTRIES={'POL':'Poland','TUR':'Turkey','NED':'Netherlands','BEL':'Belgium','POR':'Portugal','ENG':'England','ESP':'Spain','GER':'Germany','ITA':'Italy','FRA':'France'}
SOFA_ALIASES={'Türkiye Kupası':('Turkiye Kupasi','Turkish Cup','Turkiye Cup','Ziraat Turkiye Kupasi','Turkish FA Cup'),'Puchar Polski':('Puchar Polski','Polish Cup','FA Cup'),'KNVB Beker':('KNVB Beker','KNVB Cup'),'Croky Cup':('Belgian Cup','Croky Cup','Beker van Belgie'),'Taça da Liga':('Taca da Liga','League Cup'),'Taça de Portugal':('Taca de Portugal',),'Pro League':('Pro League','First Division A','Jupiler Pro League')}
def sofa_json(path):
 url='https://www.sofascore.com/api/v1/'+path
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'MatchLab/0.37','Accept':'application/json'}),timeout=10) as r:return json.load(r)
def sofa_day(day):
 if day in SOFA_ERRORS:raise RuntimeError(SOFA_ERRORS[day])
 def get():
  d=sofa_json('sport/football/scheduled-events/'+dt.datetime.strptime(day,'%Y%m%d').date().isoformat())
  if not isinstance(d.get('events'),list):raise ValueError('missing events array')
  return d
 try:return cached('sofa:'+day,240 if day<=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d') else 21600,get)
 except Exception as e:
  SOFA_ERRORS[day]=str(e);print('SofaScore failure',day,repr(e));raise
def sofa_events(league,day):
 country,aliases=RESERVE[league];aliases={norm(x) for x in (*aliases,*SOFA_ALIASES.get(league,()))};out=[]
 for m in sofa_day(day)['events']:
  try:
   t=m['tournament'];u=t.get('uniqueTournament') or {};cat=t.get('category') or u.get('category') or {};cn=norm(cat.get('name',''))
   if country and cn not in {norm(SOFA_COUNTRIES[country]),'turkiye' if country=='TUR' else norm(SOFA_COUNTRIES[country])}:continue
   if not country and cn not in {'world','europe','international','southamerica','asia','africa','northcentralamerica','oceania'}:continue
   if not aliases.intersection({norm(t.get('name','')),norm(u.get('name',''))}):continue
   st=m['status'];typ=st.get('type');code=st.get('code');state='in' if typ=='inprogress' else 'post' if typ=='finished' else 'pre'
   name='STATUS_FULL_TIME' if typ=='finished' and code==100 else 'STATUS_FINAL_AET' if typ=='finished' and code==110 else 'STATUS_FINAL_PEN' if typ=='finished' and code==120 else 'STATUS_IN_PROGRESS' if state=='in' else 'STATUS_SCHEDULED' if typ=='notstarted' else 'STATUS_UNKNOWN'
   teams=[]
   for side in ('home','away'):
    x=m[side+'Team'];sc=m.get(side+'Score',{});c={'homeAway':side,'team':{'id':str(x['id']),'name':x['name'],'displayName':x['name']}}
    if sc.get('current') is not None:c['score']=sc['current']
    if isinstance(sc.get('period1'),int):c['linescores']=[{'value':sc['period1']}]
    teams.append(c)
   out.append({'id':'ss-'+str(m['id']),'date':dt.datetime.fromtimestamp(m['startTimestamp'],dt.timezone.utc).isoformat(),'source':'SofaScore','competitions':[{'competitors':teams,'status':{'type':{'name':name,'state':state,'completed':typ=='finished'}}}]})
  except (KeyError,ValueError,TypeError) as e:print('SofaScore event',league,e)
 return out
def sofa_corners(event):
 d=sofa_json('event/'+str(event).removeprefix('ss-')+'/statistics')
 for period in d.get('statistics',[]):
  if period.get('period')!='ALL':continue
  for group in period.get('groups',[]):
   for item in group.get('statisticsItems',[]):
    if item.get('key')=='cornerKicks' or item.get('name')=='Corner kicks':
     try:
      a,b=int(item.get('homeValue',item.get('home'))),int(item.get('awayValue',item.get('away')))
      if min(a,b)>=0:return {'home':a,'away':b}
     except (ValueError,TypeError):pass
 return {}

def scoreboard_events(league,today):
 events={};ok=0;fallback=0;missing=[]
 for offset in range(-2,16):
  day=(today+dt.timedelta(days=offset)).strftime('%Y%m%d');data=None
  try:
   data=cached('score:'+league+day,240 if offset in (-1,0) else 21600,lambda:espn_json(league,'scoreboard?dates='+day))
   if not isinstance(data.get('events'),list):raise ValueError('missing events array')
   ok+=1
   for ev in data['events']:
    if ev.get('id'):events[str(ev['id'])]=ev
  except Exception as e:
   print('ESPN daily',league,day,str(e));data=None
  if data is None or not data['events']:
   try:
    rr=[];available=False
    for provider in (reserve_events,sofa_events):
     try:
      rr=provider(league,day);available=True
      if rr:break
     except Exception as e:print(provider.__name__,league,day,str(e))
    if not available:raise RuntimeError("Both reserve sources unavailable")
    fallback+=1
    for ev in rr:events[str(ev['id'])]=ev
   except Exception as e:
    if data is None:missing.append(day)
    print('Reserve daily',league,day,e)
 SOURCE_REPORT[league]={'espn_days':ok,'reserve_days':fallback,'missing_days':missing,'events':len(events)}
 print('Scoreboard',league,'ESPN',ok,'reserve',fallback,'missing',len(missing),'events',len(events))
 if missing and not ok and not fallback:raise RuntimeError('No scoreboard available: '+league)
 return list(events.values())

def retain_verified(matches,old):
 previous={m['id']:m for m in old.get('matches',[])}
 for m in matches:
  o=previous.get(m['id'],{})
  for key in ('home_crest','away_crest','lineups','officials','actual_corners','actual_periods'):
   if not m.get(key) and o.get(key):m[key]=o[key]
  # Never reuse a live status or an unverified scheduled kickoff.
  if o.get('status')=='finished' and o.get('score') is not None and m.get('status')!='finished':
   m['status']='finished';m['score']=o['score']
   for key in ('kickoff','time','local_date','extra_source','status_detail'):
    if o.get(key):m[key]=o[key]
   m['live_state']='post'

def enrich(matches,league,today,archive,rows=(),folder=None,country=None):
 from zoneinfo import ZoneInfo
 zone=ZoneInfo('Europe/Warsaw')
 events=scoreboard_events(league,today)
 print('ESPN scoreboard',league,'events:',len(events))
 if folder:
  names={r[k] for r in rows for k in ('home','away')}
  for ev in events:
   try:
    c=ev['competitions'][0];teams={x['homeAway']:x['team'] for x in c['competitors']};local=dt.datetime.fromisoformat(ev['date'].replace('Z','+00:00')).astimezone(zone);day=str(local.date())
    if not str(today-dt.timedelta(days=1))<=day<=str(today+dt.timedelta(days=14)):continue
    if any(m['league']==league and abs((local.date()-dt.date.fromisoformat(m['date'])).days)<=1 and namekeys(m['home'])&teamkeys(teams['home']) and namekeys(m['away'])&teamkeys(teams['away']) for m in matches):continue
    m=dict(league=league,country=country,date=day,time=local.strftime('%H:%M'),status='scheduled',score=None)
    for k,t in teams.items():
     found=[n for n in names if namekeys(n)&teamkeys(t)];m[k]=found[0] if len(found)==1 else t.get('displayName') or t['name']
    m['id']=hashlib.sha256((folder+day+m['home']+m['away']).encode()).hexdigest()[:20]
    m['predictions']={str(n):{k:predict(rows,m,n,k) for k in (*MARKETS,'corners_home','corners_away','goals_home','goals_away')} for n in (5,10,15,20)}
    m['form']={t:history(rows,m,t) for t in (m['home'],m['away'])};m['h2h']=history(rows,m);matches.append(m)
   except Exception as e:print('ESPN fixture',league,e)
 matched=0;unmatched=0
 for m in matches:
  if m['league']!=league:continue
  h=namekeys(m['home']);a=namekeys(m['away'])
  candidates=[]
  for ev in events:
   try:
    c=ev['competitions'][0];teams={x['homeAway']:x for x in c['competitors']};kick=dt.datetime.fromisoformat(ev['date'].replace('Z','+00:00'))
    if h & teamkeys(teams['home']['team']) and a & teamkeys(teams['away']['team']) and abs((kick.astimezone(zone).date()-dt.date.fromisoformat(m['date'])).days)<=1:candidates.append((ev,c,teams,kick))
   except (KeyError,ValueError,IndexError,TypeError):continue
  if len(candidates)!=1:
   unmatched+=1;print('ESPN match unresolved',league,m['date'],m['home'],m['away'],len(candidates))
   nearby=[]
   for ev in events:
    try:
     day=dt.datetime.fromisoformat(ev['date'].replace('Z','+00:00')).astimezone(zone).date()
     if day==dt.date.fromisoformat(m['date']):nearby.append(ev.get('name') or ev.get('shortName') or str(ev.get('id')))
    except (KeyError,ValueError,TypeError):continue
   print('ESPN same-day candidates',league,m['date'],nearby);continue
  matched+=1
  ev,c,teams,kick=candidates[0]
  for side in ('home','away'):
   t=teams[side]['team'];logo=t.get('logo') or next((x.get('href') for x in t.get('logos',[]) if x.get('href')),None)
   if isinstance(logo,str) and logo.startswith('https://'):m[side+'_crest']=logo
  m['kickoff']=kick.isoformat();m['time']=kick.astimezone(zone).strftime('%H:%M');m['local_date']=kick.astimezone(zone).date().isoformat();m['extra_source']=ev.get('source','ESPN');status=c.get('status',ev.get('status',{})).get('type',{});state=status.get('state');m['live_state']=state;m['status_detail']=status.get('name','')
  if status.get('completed') and status.get('name') in ('STATUS_FULL_TIME','STATUS_FINAL','STATUS_FINAL_AET','STATUS_FINAL_PEN'):
   try:
    score=[int(teams[k]['score']) for k in ('home','away')];m['status']='finished';m['score']=score
    if m['id'] in archive and status.get('name') in ('STATUS_FULL_TIME','STATUS_FINAL'):archive[m['id']]['actual']['goals']=sum(score)
   except (KeyError,ValueError,TypeError):pass
  if ev.get('source')=='SofaScore':
   if m['status']=='finished' and status.get('name')=='STATUS_FULL_TIME':
    try:
     cc=cached('sofacorners:'+str(ev['id']),86400,lambda:sofa_corners(ev['id']))
     if cc:
      m['actual_corners']=[cc['home'],cc['away']]
      if m['id'] in archive:archive[m['id']]['actual']['corners']=sum(cc.values())
    except Exception as e:print('SofaScore corners',league,e)
   continue
  if ev.get('source')=='FotMob' or abs((kick-dt.datetime.now(dt.timezone.utc)).total_seconds())>172800:continue
  try:
   d=cached('summary:'+league+str(ev['id']), 86400 if m['status']=='finished' and m.get('actual_corners') else 900,lambda:espn_json(league,'summary?event='+str(int(ev['id']))))
   officials=d.get('gameInfo',{}).get('officials') or c.get('officials') or [];m['officials']=[str(o.get('displayName') or o.get('fullName') or '') for o in officials if isinstance(o,dict) and (o.get('displayName') or o.get('fullName'))]
   lineups=[]
   for roster in d.get('rosters',[]):
    starters=[str(x.get('athlete',{}).get('displayName')) for x in roster.get('roster',[]) if (x.get('starter') is True or x.get('isStarter') is True) and x.get('athlete',{}).get('displayName')]
    if len(starters)==11:lineups.append({'team':roster.get('team',{}).get('displayName',''), 'players':starters,'formation':roster.get('formation','')})
   m['lineups']=lineups
   if m['status']=='finished' and status.get('name') in ('STATUS_FULL_TIME','STATUS_FINAL') :
    totals={}
    for team in d.get('boxscore',{}).get('teams',[]):
     for stat in team.get('statistics',[]):
      if stat.get('name') in ('wonCorners','cornerKicks','corners'):
       try:
        tid=str(team.get('team',{}).get('id'));side=next(k for k in ('home','away') if str(teams[k]['team']['id'])==tid);value=int(stat.get('displayValue'));
        if value>=0:totals[side]=value
       except (ValueError,TypeError,KeyError,StopIteration):pass
       break
    if len(totals)==2:
     m['actual_corners']=[totals['home'],totals['away']]
     if m['id'] in archive:archive[m['id']]['actual']['corners']=sum(totals.values())
  except Exception as e:print('ESPN summary',league,e)
 print('ESPN matched',league,matched,'unmatched',unmatched)
MARKETS=('corners','goals','corners_1h','corners_2h','goals_1h','goals_2h')
def proposal_lines(q,k):
 if not q:return []
 d=(1.5 if k.endswith('h') else 2.5) if k.startswith('corners') else 1
 lo=math.floor(q['mean']-d-.5+1e-8)+.5
 hi=math.ceil(q['mean']+d-.5-1e-8)+.5
 return ([dict(side='Over',line=lo)] if lo>=.5 else [])+[dict(side='Under',line=hi)]

CUPS={'FA Cup':('eng.fa','Anglia'),'EFL Cup':('eng.league_cup','Anglia'),'Copa del Rey':('esp.copa_del_rey','Hiszpania'),'DFB Pokal':('ger.dfb_pokal','Niemcy'),'Coppa Italia':('ita.coppa_italia','Włochy'),'Coupe de France':('fra.coupe_de_france','Francja'),'Puchar Polski':('pol.cup','Polska'),'Türkiye Kupası':('tur.cup','Turcja'),'KNVB Beker':('ned.cup','Holandia'),'Croky Cup':('bel.cup','Belgia'),'Taça de Portugal':('por.taca.portugal','Portugalia'),'Taça da Liga':('por.taca.liga','Portugalia')}
ESPN.update({k:v[0] for k,v in CUPS.items()})
def cup_matches(today,old,domestic):
 from zoneinfo import ZoneInfo
 out=[];zone=ZoneInfo('Europe/Warsaw')
 for league,(code,country) in CUPS.items():
  try:
   events=scoreboard_events(league,today)
   for ev in events:
    try:
     c=ev['competitions'][0];teams={x['homeAway']:x for x in c['competitors']};kick=dt.datetime.fromisoformat(ev['date'].replace('Z','+00:00'));local=kick.astimezone(zone);st=c.get('status',{}).get('type',{});state=st.get('state');finished=st.get('completed') and st.get('name') in ('STATUS_FULL_TIME','STATUS_FINAL','STATUS_FINAL_AET','STATUS_FINAL_PEN')
     m=dict(id='intl-'+code+'-'+str(ev['id']),league=league,country=country,date=str(local.date()),local_date=str(local.date()),time=local.strftime('%H:%M'),kickoff=kick.isoformat(),status='finished' if finished else 'scheduled',live_state=state,status_detail=st.get('name',''),score=None,predictions={},form={},h2h=[])
     rows=domestic.get(country,[]);names={r[k] for r in rows for k in ('home','away')}
     for k in ('home','away'):
      t=teams[k]['team'];matches=[n for n in names if namekeys(n)&teamkeys(t)];m[k]=matches[0] if len(matches)==1 else t.get('displayName') or t['name'];m[k+'_crest']=t.get('logo')
     m['predictions']={str(n):{k:predict(rows,m,n,k) for k in (*MARKETS,'corners_home','corners_away','goals_home','goals_away')} for n in (5,10,15,20)}
     m['form']={t:history(rows,m,t) for t in (m['home'],m['away'])};m['h2h']=history(rows,m)
     if finished or state=='in':
      try:m['score']=[int(teams[k]['score']) for k in ('home','away')]
      except (ValueError,KeyError,TypeError):pass
     if finished and st.get('name') in ('STATUS_FULL_TIME','STATUS_FINAL'):
      try:
       cc=cached('cupcorners:'+m['id'],900,lambda:intl_corners(league,ev['id'],teams))
       if cc:m['actual_corners']=[cc['home'],cc['away']]
       rr=intl_row(ev)
       if rr:m['actual_periods']={k:list(pair(rr,k)) for k in ('goals_1h','goals_2h') if None not in pair(rr,k)}
      except Exception as e:print('Cup result',league,e)
     out.append(m)
    except Exception as e:print("Cup event",league,e)
  except Exception as e:
   print('Cup',league,e);out.extend(m for m in old.get('matches',[]) if m.get('league')==league)
 return out

def main():
 from zoneinfo import ZoneInfo
 today=dt.datetime.now(ZoneInfo('Europe/Warsaw')).date();y=today.year if today.month>=7 else today.year-1;season=f'{y%100:02}{(y+1)%100:02}';old=json.loads((ROOT/'data.json').read_text());CACHE.update(old.get("request_cache",{}));matches=[];domestic={};league_rows={};errors=[];success=0;archive=old.get("archive",{});now=dt.datetime.now(dt.timezone.utc)
 for folder,league,country in LEAGUES:
  try:
   rows=fetch(folder,'results',season);league_rows[league]=rows;fixtures=fetch(folder,'fixtures',season);success+=1;logos=crests(league)
   rows=sorted({(r['date'],r['home'],r['away']):r for r in rows if r.get('date') and r.get('home') and r.get('away')}.values(),key=lambda r:r['date'])
   league_rows[league]=rows
   domestic[country]=rows if country!="Europa" else domestic.get(country,[]);
   for r in rows:
    mid=hashlib.sha256((folder+r['date']+r['home']+r['away']).encode()).hexdigest()[:20]
    if mid in archive and None not in pair(r,'goals'):
     for market in MARKETS:
      x=pair(r,market)
      if None not in x:archive[mid]['actual'][market]=sum(x)
   for r in fixtures + [dict(r,finished=True) for r in rows if str(today-dt.timedelta(days=1))<=r['date']<=str(today) and None not in pair(r,'goals')]:
    if not r.get('date') or not r.get('home') or not r.get('away'):continue
    if not str(today-dt.timedelta(days=1))<=r['date']<=str(today+dt.timedelta(days=14)):continue
    m={k:r.get(k,'') for k in ('date','time','home','away')};m.update(league=league,country=country,id=hashlib.sha256((folder+r['date']+r['home']+r['away']).encode()).hexdigest()[:20]);m['status']='finished' if r.get('finished') else 'scheduled';m['score']=list(pair(r,'goals')) if r.get('finished') else None;m['predictions']={str(n):{k:predict(rows,m,n,k) for k in ('corners','goals','corners_home','corners_away','corners_1h','corners_2h','goals_home','goals_away','goals_1h','goals_2h')} for n in (5,10,15,20)};m.update({k+'_crest':logo_for(logos,m[k]) or next((o.get(k+'_crest') for o in old.get('matches',[]) if o.get(k)==m[k] and o.get(k+'_crest')),None) for k in ('home','away')});m['actual_corners']=list(pair(r,'corners')) if r.get('finished') and None not in pair(r,'corners') else None;m['actual_periods']={k:list(pair(r,k)) for k in MARKETS if k.endswith('h') and r.get('finished') and None not in pair(r,k)};m['form']={m['home']:history(rows,m,m['home']),m['away']:history(rows,m,m['away'])};m['h2h']=history(rows,m);matches.append(m)
    # Conservative cutoff: only archive future calendar dates, avoiding unknown source timezone.
    if m['status']=='scheduled' and m['date']>str(today) and m['id'] not in archive:
     selected={}
     for market,lo,hi in [('corners',5.5,13.5),('goals',.5,4.5)]:
      q=m['predictions']['10'].get(market)
      if q:selected[market]=[x for side in ('Under','Over') for x in sorted((x for x in q['lines'] if x['side']==side and lo<=x['line']<=hi),key=lambda x:-x['p'])[:2]]
     if selected:archive[m['id']]={'date':m['date'],'league':league,'at':now.isoformat(),'picks':selected,'actual':{}}
  except Exception as e:
   errors.append(folder+': '+str(e));matches.extend(m for m in old.get('matches',[]) if m['league']==league)
 for folder,league,country in LEAGUES:
  try:enrich(matches,league,today,archive,league_rows.get(league,[]),folder,country)
  except Exception as e:print('ESPN enrichment',league,e)
 retain_verified(matches,old)
 matches.extend(international_matches(today,old))
 matches.extend(cup_matches(today,old,domestic))
 # Keep previous fixtures for dates whose providers failed, and preserve IDs across providers.
 for o in old.get('matches',[]):
  report=SOURCE_REPORT.get(o.get('league'),{});day=o.get('date','').replace('-','')
  if day in report.get('missing_days',[]) and not any(m['id']==o['id'] for m in matches):matches.append(dict(o,live_state=None))
 for m in matches:
  if not m['id'].startswith('intl-'):continue
  candidates=[o for o in old.get('matches',[]) if o.get('league')==m['league'] and o.get('date')==m['date'] and namekeys(o['home'])&namekeys(m['home']) and namekeys(o['away'])&namekeys(m['away'])]
  if len(candidates)==1:m['id']=candidates[0]['id']
 retain_verified(matches,old)
 for m in matches:
  if m['id'].startswith('intl-') and m['id'] in archive and m['status']=='finished' and m.get('status_detail') in ('STATUS_FULL_TIME','STATUS_FINAL'):
   for k,v in {'goals':m.get('score'),'corners':m.get('actual_corners'),**m.get('actual_periods',{})}.items():
    if isinstance(v,list) and len(v)==2 and all(isinstance(x,int) for x in v):archive[m['id']]['actual'][k]=sum(v)
  if m.get('status_detail') in ('STATUS_FINAL_AET','STATUS_FINAL_PEN') and m['id'] in archive:
   archive[m['id']]['actual']={}
  if m['status']=='finished' and m.get('actual_corners') is not None and m['id'] in archive and m.get('status_detail') not in ('STATUS_FINAL_AET','STATUS_FINAL_PEN'):
   archive[m['id']]['actual']['corners']=sum(m['actual_corners'])
  if m.get('predictions') and m['status']=='scheduled' and m.get('live_state')=='pre' and m.get('kickoff') and m['id'] not in archive and dt.datetime.fromisoformat(m['kickoff'])>now:
   selected={}
   for market,lo,hi in [('corners',5.5,13.5),('goals',.5,4.5)]:
    q=m['predictions']['10'].get(market)
    if q:selected[market]=[x for side in ('Under','Over') for x in sorted((x for x in q['lines'] if x['side']==side and lo<=x['line']<=hi),key=lambda x:-x['p'])[:2]]
   if selected:archive[m['id']]={'date':m['date'],'league':m['league'],'at':now.isoformat(),'picks':selected,'actual':{}}
  if m.get('predictions') and m['status']=='scheduled' and not any(o['id']==m['id'] and o['status']=='finished' for o in matches) and ((m.get('kickoff') and m.get('live_state')=='pre' and dt.datetime.fromisoformat(m['kickoff'])>dt.datetime.now(dt.timezone.utc)) or (not m.get('kickoff') and m['date']>str(today))):
   entry=archive.setdefault(m['id'],{'date':m['date'],'league':m['league'],'at':now.isoformat(),'picks':{},'actual':{}})
   if not entry.get('proposals'):
    pp={k:proposal_lines(m['predictions']['10'].get(k),k) for k in MARKETS}
    entry['proposals']={k:[dict(p,p=next((l['p'] for l in m['predictions']['10'][k]['lines'] if l['side']==p['side'] and l['line']==p['line']),None)) for p in v] for k,v in pp.items() if v}
    entry['proposal_at']=dt.datetime.now(dt.timezone.utc).isoformat()
    entry['proposal_means']={k:m['predictions']['10'][k]['mean'] for k in entry['proposals']}
 if not success and not matches:raise RuntimeError('No source available; previous data retained')
 print('Herby:',sum(bool(m.get(k+'_crest')) for m in matches for k in ('home','away')),'/',2*len(matches))
 result={'request_cache':{k:v for k,v in CACHE.items() if time.time()-v['at']<604800},'intl_history':old.get('intl_history',{}),'updated':dt.datetime.now(dt.timezone.utc).isoformat(),'matches':list({m['id']:m for m in sorted(matches,key=lambda m:m['status']=='finished')}.values()),'errors':errors,'source_report':SOURCE_REPORT,'archive':{k:v for k,v in archive.items() if v['date']>=str(today-dt.timedelta(days=100))},'performance':{'message':'Model 0.4, prognozy niekalibrowane.'}};tmp=ROOT/'data.tmp';tmp.write_text(json.dumps(result,ensure_ascii=False));os.replace(tmp,ROOT/'data.json')
if __name__=='__main__':main()
