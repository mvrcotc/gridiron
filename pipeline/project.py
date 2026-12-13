"""Player projections in one pass: history -> base model inputs -> weather -> injury redistribution -> simulate.
History is this season's games before the week plus last season's at the learned weight (champion_players.json), so
current-season games feed every projection and rookies are projected once they have played. Adjustments change the
model's INPUTS and every distribution is simulated afterwards, so count stats stay whole numbers, and before/after
comparisons share a per-player seed so noise cancels."""
import os, sys, json, hashlib
from collections import Counter
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
import gamemodel as gm, playermodel as pm, qmodel as qm
DATA=pm.DATA
E2N={'LAR':'LA','WSH':'WAS'}; nf=lambda t:E2N.get(t,t)
CP=pm.load_champion(); PV=gm.current(CP); P=PV['params']; BOOK=gm.Book()
CAL=json.load(open(os.path.join(HERE,'fit_cal.json')))
WXF=json.load(open(os.path.join(HERE,'wxfit.json'))); CEN=json.load(open(os.path.join(HERE,'wxcentre.json')))
D=json.load(open(os.path.join(DATA,'gi2.json'))); PL=D['players']; IJ=D.get('injd',{})
LGW=(D.get('wxfit') or {}).get('lg') or dict(att=33.73,ypa=7.19,car=26.81,ypc=4.36)
OUT={'O','IR','D','PUP','NFI','SUSP'}; QS=[2,5,10,20,25,30,40,50,60,70,75,80,85,90,95,98]; N=20000

hits=[(int(BOOK.rows[BOOK.by_espn[g['id']]]['season']),int(BOOK.rows[BOOK.by_espn[g['id']]]['week'])) for g in D['games'] if g['id'] in BOOK.by_espn]
if not hits: sys.exit('slate games not found in the nflverse schedule')
SEASON,WEEK=Counter(hits).most_common(1)[0][0]
PANEL=pm.Panel.from_csv([SEASON-1,SEASON])
TBL=pm.TB.for_season(SEASON)      # player-model tables fitted on last season

def wxmult(g):
    dome=1.0 if (g.get('indoor') or str(g.get('roof') or '').lower() in ('dome','closed')) else 0.0
    if dome: wind,temp=0.0,70.0
    else:
        wind=g.get('wsus') if g.get('wsus') is not None else g.get('rwind'); wind=float(wind or 0)
        temp=g.get('temp') if g.get('temp') not in (None,'') else g.get('rtemp'); temp=60.0 if temp in (None,'') else float(temp)
    w=max(0.0,wind-8.0); c=max(0.0,45.0-temp)/10.0
    d={k:WXF[k]['w']*(w-CEN['w'])+WXF[k]['c']*(c-CEN['c'])+WXF[k]['dome']*(dome-CEN['dome']) for k in ('att','ypa','car','ypc')}
    old={'at':g['wxat']} if not dome and g.get('state')!='post' and g.get('wsus') is not None and g.get('wxat') and g['wxat']!=D.get('wxrun') else {}   # forecast kept from an earlier fetch: the page shows when (a finished game's reading is the recorded one)
    return {k:1+d[k]/LGW[k] for k in d}, dict(wind=round(wind,1),temp=round(temp),dome=bool(dome),**old,**{'d_'+k:round(v,2) for k,v in d.items()})

GCTX={}; D['wx']={}
for g in D['games']:
    m,info=wxmult(g); D['wx'][g['id']]=dict(m={k:round(v,4) for k,v in m.items()},**info)
    sp=float(g['spread']) if g.get('spread') is not None else 0.0
    GCTX[g['h']]=dict(opp=g['a'],spread=sp,state=g.get('state'),m=m); GCTX[g['a']]=dict(opp=g['h'],spread=-sp,state=g.get('state'),m=m)
want=sorted({(e['g'],t) for t,v in D['depth'].items() if t in GCTX for s in ('o','d') for lst in v[s].values() for e in lst})

base={}; skipped=0; rookies=0; moved={}
for pid,team in want:
    ctx=GCTX[team]; pos=PANEL.POS.get(pid)
    if ctx['state']=='post' or pid in base: continue
    if pos not in pm.BASE: skipped+=1; continue
    # The newest depth chart can be days ahead of nflverse's weekly roster, which gives each player his team on the page.
    # A player who has just changed teams waits until the two agree, rather than being projected against one team's
    # opponent while the page lists him on another.
    if nf((PL.get(pid) or {}).get('t'))!=nf(team): moved[pid]='%s (%s, chart %s)'%((PL.get(pid) or {}).get('n',pid),(PL.get(pid) or {}).get('t'),team); continue
    pj=pm.project_one(PANEL,pid,SEASON,WEEK,ctx['spread'],nf(ctx['opp']),pos,P)      # nflverse code: opponent adjustments are keyed LA / WAS
    if not pj or pj['tgt']+pj['car']+pj['pa']<1.5: skipped+=1; continue
    rookies+=int(not any(g['s']==SEASON-1 for g in PANEL.BY.get(pid,[])))
    base[pid]=dict(team=team,pos=pos,pj=pj)

def weathered(pj,m):
    q=dict(pj); q['tgt']*=m['att']; q['ypt']*=m['ypa']; q['car']*=m['car']; q['ypc']*=m['ypc']
    q['pa']*=m['att']; q['py']*=m['att']*m['ypa']; q['ptd']*=m['att']; q['pint']*=m['att']; return q
for pid,b in base.items(): b['wx']=weathered(b['pj'],GCTX[b['team']]['m']); b['fin']=dict(b['wx']); b['dt']=b['dc']=0.0; b['who']=[]

REDIST={}
for team in sorted({b['team'] for b in base.values()}):
    ids=[p for p,b in base.items() if b['team']==team]
    outs=[p for p in ids if (IJ.get(p) or {}).get('s') in OUT]; live=[p for p in ids if p not in outs]
    if not outs or not live: continue
    ft=sum(base[p]['wx']['tgt'] for p in outs)*P['absorb_tgt']; fc=sum(base[p]['wx']['car'] for p in outs)*P['absorb_car']
    opos={base[p]['pos'] for p in outs}; wt={p:(1.0 if base[p]['pos'] in opos else 0.30) for p in live}; tw=sum(wt.values())
    # carries concentrate on the next back: the top four by projected volume share them, any deeper back gets none.
    # The weight list is padded to the squad, because a team can dress a fifth back (GB did in 2026 week 7).
    backs=sorted([p for p in live if base[p]['pos']=='RB'],key=lambda p:-base[p]['wx']['car'])
    rw=([0.5,0.3,0.15,0.05]+[0.0]*len(backs))[:len(backs)]; rws=sum(rw)
    for p in live:
        dt=ft*wt[p]/tw if tw else 0.0; dc=(fc*rw[backs.index(p)]/rws) if p in backs and rws else 0.0
        base[p]['fin']['tgt']+=dt; base[p]['fin']['car']+=dc; base[p]['dt']=dt; base[p]['dc']=dc
        base[p]['who']=[PL[o]['n'] for o in outs]
    got=sum(base[p]['dc'] for p in live)
    if backs and abs(got-fc)>1e-6: sys.exit('%s: %.2f of %.2f lost carries were redistributed -- the weights do not cover every back'%(team,got,fc))
    REDIST[team]={'outs':outs,'live':live}

# questionable players: the measured chance he plays and how much less he plays when he does (qmodel.py, qfit.json)
QF=qm.load_fit(); QP={}
if QF:
    XW=qm.crosswalk(os.path.join(DATA,'players_all.csv')); SNAP={}
    for y in (SEASON-1,SEASON):
        if os.path.exists(os.path.join(DATA,'snaps%02d.csv'%(y%100))): qm.read_snaps(os.path.join(DATA,'snaps%02d.csv'%(y%100)),XW,y,SNAP)
    PRAC=qm.practice(os.path.join(DATA,'injuries%02d.csv'%(SEASON%100)),WEEK)
    for pid in base:
        if (IJ.get(pid) or {}).get('s')!='Q': continue
        pr=PRAC.get(pid,'none'); sh=qm.recent_share(SNAP,SEASON,WEEK,pid); reg=qm.regular(sh)
        QP[pid]=dict(p=round(qm.play_prob(QF,pr,reg),3),u=round(qm.usage(QF,pr,reg),3),pr=pr,reg=reg,share=None if sh is None else round(sh,3))

def sim(pid,pj): return pm.simulate(pj,N,P,np.random.default_rng(int(hashlib.md5(pid.encode()).hexdigest()[:8],16)))
q=lambda a,dec=1:[round(float(x),dec) for x in np.percentile(a,QS)]
PROJ={}
for pid,b in sorted(base.items()):
    s0=sim(pid,b['pj']); s1=sim(pid,b['wx']); fin=b['fin']; x=fin
    med0,med1=round(float(np.median(s0['pts'])),1),round(float(np.median(s1['pts'])),1)
    xrec={'tgt':round(x['tgt'],2),'cr':round(x['cr'],3),'ypt':round(x['ypt'],2),'tdpt':round(x['tdpt'],4),'car':round(x['car'],2),
          'ypc':round(x['ypc'],2),'adj':round(P['opp_scale']*TBL['DEF'].get(nf(GCTX[b['team']]['opp']),0.0),2),'n':round(x['n'],0)}
    if (IJ.get(pid) or {}).get('s') in OUT:
        PROJ[pid]={'med':0.0,'flr':0.0,'ceil':0.0,'mean':0.0,'q':[0.0]*16,'x':xrec,'out':IJ[pid]['s'],'med_if':med1}; continue
    s2=sim(pid,fin); sd=s2; qp=QP.get(pid)
    if qp:     # lighter use if he plays, then the measured chance he does not play at all; counts stay whole numbers
        fq=dict(fin)
        for k in ('tgt','car','pa','py','ptd','pint'): fq[k]*=qp['u']
        sq=sim(pid,fq); plays=np.random.default_rng(int(hashlib.md5((pid+':plays').encode()).hexdigest()[:8],16)).random(N)<qp['p']
        sd={k:v*plays for k,v in sq.items()}
        qp.update(a=round(float(sq['pts'].mean()),1),amed=round(float(np.median(sq['pts'])),1),z=round(float(np.mean(sd['pts']==0)),3))
    r={'med':round(float(np.median(sd['pts'])),1),'flr':round(float(np.percentile(sd['pts'],25)),1),
        'ceil':round(float(np.percentile(sd['pts'],85)),1),'mean':round(float(sd['pts'].mean()),1),'q':q(sd['pts']),'x':xrec}
    if qp: r['qp']=qp
    if fin['tgt']>=1.5: r.update(qry=q(sd['ry'],0),qrec=q(sd['rec'],0),xry=round(fin['tgt']*fin['ypt'],1),xrec=round(fin['tgt']*fin['cr'],1))
    if fin['car']>=2: r.update(qru=q(sd['ru'],0),xru=round(fin['car']*fin['ypc'],1))
    if fin['pa']>=10: r.update(qpy=q(sd['py'],0),xpy=round(fin['py'],1))
    m0,m1,m2=float(s0['pts'].mean()),float(s1['pts'].mean()),float(s2['pts'].mean())
    if m0>0 and abs(m1/m0-1)>=0.004: r['wx']={'m':round(m1/m0,3),'b':med0,'a':med1}
    if b['dt']>0.02 or b['dc']>0.02: r['inj']={'m':round(m2/m1,3) if m1>0 else 1.0,'b':med1,'a':round(float(np.median(s2['pts'])),1),'t':round(b['dt'],2),'c':round(b['dc'],2),'who':b['who']}
    PROJ[pid]=r
OUTREC={}
for team,v in REDIST.items():
    OUTREC[team]={'out':sorted([{'n':PL[p]['n'],'p':PL[p]['p'],'s':IJ[p]['s'],'med':PROJ[p]['med_if'],'tgt':round(base[p]['wx']['tgt'],1),
                                 'car':round(base[p]['wx']['car'],1)} for p in v['outs']],key=lambda o:-o['med']),
                  'to':sorted([{'n':PL[p]['n'],'p':PL[p]['p'],'b':PROJ[p]['inj']['b'],'a':PROJ[p]['inj']['a'],'t':PROJ[p]['inj']['t'],
                                'c':PROJ[p]['inj']['c']} for p in v['live'] if 'inj' in PROJ[p]],key=lambda m:-(m['a']-m['b']))}
D['proj']=PROJ; D['redist']={nf(t):v for t,v in OUTREC.items()}; D.pop('passes',None)
D['injrule']={'out':sorted(OUT),'note':'Players ruled Out, Doubtful or on IR are projected at zero and their volume is handed to teammates '
  'using rates measured on 2025 absences: receiving disperses across the position group, rushing concentrates on the next back. '
  'Only %d%% of lost targets and %d%% of lost carries are recovered at all — the rest is volume that simply never happens.'%(round(100*P['absorb_tgt']),round(100*P['absorb_car']))}
D['cal']={'pit':CAL['pit'],'dev':round(CAL.get('dev',0),3),'qs':QS,'k':{'ts':P['k_ts'],'cr':P['k_cr'],'ypt':P['k_ypt']},
          'script':{'slope':round(TBL['slope']*P['script_scale'],5),'icept':round(TBL['icept'],4),'plays':round(TBL['plays'],1)},
          'def':{t:round(P['opp_scale']*v,2) for t,v in TBL['DEF'].items()},
          'base':{p:{k:round(v,4) for k,v in bb.items()} for p,bb in TBL['base'].items()},'tables':TBL['season'],'n':CAL.get('n',2301),
          'history':{'season':SEASON,'week':WEEK,'prev_weight':P['prev_weight'],'version':PV['v']}}
if QF: D['injrule']['q']=dict(seasons=QF['seasons'],reports=QF['reports'],played=QF['played'],test=QF.get('test'),
    note='Questionable players are projected for the share of games players in the same spot have actually played since %d (%d reports), '
         'and for lighter use when they do play; the rest of their simulations score zero.'%(QF['seasons'][0],QF['reports']))
json.dump(D,open(os.path.join(DATA,'gi2.json'),'w'),separators=(',',':'))
fp=hashlib.md5(json.dumps(PROJ,sort_keys=True).encode()).hexdigest()[:12]
moved=sorted(v for p,v in moved.items() if p not in base)
if moved: print('not projected until the weekly roster shows the move: '+', '.join(moved))
print('projected %d players for %d week %d (%d ruled out, %d skipped, %d with no games last season); history: this season + last season x%g (player weights version %d); injury fallout on %d teams; fingerprint %s'%(
    len(PROJ),SEASON,WEEK,sum(1 for v in PROJ.values() if v.get('out')),skipped,rookies,P['prev_weight'],PV['v'],len(OUTREC),fp))
