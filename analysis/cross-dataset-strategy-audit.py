#!/usr/bin/env python3
"""Reproduce the two-session first-10s Pump.fun strategy comparison."""
import argparse, glob, json, statistics
from collections import defaultdict

def load_a(root):
    out=[]
    for fn in glob.glob(root.rstrip('/')+'/**/coin_windows_10s.jsonl',recursive=True):
        for line in open(fn):
            w=json.loads(line); ev=[]
            for ti,tx in enumerate(w.get('events',[])):
                if tx.get('status')!='successful': continue
                for ii,ins in enumerate(tx.get('trade_instructions',[])):
                    a=(ins.get('decoded') or {}).get('args') or {}
                    if a.get('mint')!=w['mint'] or a.get('mayhem_mode') is not False: continue
                    try:
                        vs=float(a['virtual_sol_reserves'])/1e9; vt=float(a['virtual_token_reserves'])/1e6
                        if vs<=0 or vt<=0: continue
                        ev.append(dict(t=float(tx.get('elapsed_ms',0)),p=vs/vt,
                          sol=float(a.get('sol_amount',a.get('quote_amount',0)))/1e9,
                          buy=bool(a.get('is_buy')),user=a.get('user'),creator=a.get('creator'),o=(ti,ii)))
                    except (KeyError,TypeError,ValueError): pass
            if ev: out.append((w['mint'],ev))
    return out

def load_b(root):
    paths=glob.glob(root.rstrip('/')+'/**/trade_events.jsonl',recursive=True)
    if not paths: raise FileNotFoundError('trade_events.jsonl missing')
    d=defaultdict(list)
    for line in open(paths[0]):
        e=json.loads(line)
        if e.get('status')!='successful' or e.get('mayhem_mode') is not False: continue
        try:
            vs=float(e['virtual_sol_reserves'])/1e9; vt=float(e['virtual_token_reserves'])/1e6
            if vs<=0 or vt<=0: continue
            d[e['mint']].append(dict(t=float(e.get('elapsed_ms',0)),p=vs/vt,
              sol=float(e.get('sol_amount') or e.get('quote_amount') or 0)/1e9,
              buy=bool(e['is_buy']),user=e.get('user'),creator=e.get('creator'),
              o=(e.get('slot') or 0,e.get('signature') or '')))
        except (KeyError,TypeError,ValueError): pass
    return list(d.items())

def sim(data, *, min_buyers=0,min_buys=0,min_net=-1e9,tp=8,sl=5,rolling=False):
    out=[]
    for mint,raw in data:
        e=sorted((x for x in raw if 0<=x['t']<=10000),key=lambda x:(x['t'],str(x['o'])))
        if len(e)<3: continue
        creator=next((x['creator'] for x in e if x.get('creator')),None)
        entry=None
        if rolling:
            for j,x in enumerate(e):
                if x['t']<2000 or x['t']>8500: continue
                w=[z for z in e if x['t']-500<z['t']<=x['t'] and z['user']!=creator]
                b=[z for z in w if z['buy']]; s=[z for z in w if not z['buy']]
                if len({z['user'] for z in b if z.get('user')})<min_buyers or len(b)<min_buys or sum(z['sol'] for z in b)-sum(z['sol'] for z in s)<min_net: continue
                entry=next((z for z in e[j+1:] if z['t']>x['t']),None)
                if entry: break
        else:
            w=[x for x in e if x['t']<=2000 and x['user']!=creator]
            b=[x for x in w if x['buy']]; s=[x for x in w if not x['buy']]
            if len({x['user'] for x in b if x.get('user')})<min_buyers or len(b)<min_buys or sum(x['sol'] for x in b)-sum(x['sol'] for x in s)<min_net: continue
            entry=next((x for x in e if x['t']>2000 and x['buy'] and x['user']!=creator),None)
        if not entry: continue
        px=None; typ='TIME'
        for x in e:
            if x['t']<=entry['t']: continue
            r=(x['p']/entry['p']-1)*100
            if r>=tp: px=x['p'];typ='TP';break
            if r<=-sl: px=x['p'];typ='SL';break
        if px is None:
            last=next((x for x in reversed(e) if x['t']>entry['t']),None)
            if not last: continue
            px=last['p']
        out.append(((px/entry['p']-1)*100-2.5,typ))
    return out

def show(v):
    x=[z[0] for z in v]
    if not x:return 'n=0'
    return f"n={len(x)} mean={statistics.mean(x):.2f}% median={statistics.median(x):.2f}% positive={sum(z>0 for z in x)/len(x)*100:.1f}% worst={min(x):.2f}% TP/SL/T={[sum(z[1]==k for z in v) for k in ('TP','SL','TIME')]}"

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--session-a',required=True);p.add_argument('--session-b',required=True);a=p.parse_args()
    data={'A':load_a(a.session_a),'B':load_b(a.session_b)}
    print('covered normal launches',{k:len(v) for k,v in data.items()})
    print('>=3 marks',{k:sum(len(e)>=3 for _,e in v) for k,v in data.items()})
    tests=[
      ('post-2s external buy TP8/SL5',dict()),
      ('first-2s >=2 buyers, >=2 buys, net >=0.10 SOL TP8/SL5',dict(min_buyers=2,min_buys=2,min_net=.1)),
      ('first-2s >=2 buyers, >=2 buys, net >=0.20 SOL TP8/SL5',dict(min_buyers=2,min_buys=2,min_net=.2)),
      ('first-2s >=2 buyers, >=2 buys, net >=0 TP15/SL8',dict(min_buyers=2,min_buys=2,min_net=0,tp=15,sl=8)),
      ('first-2s >=2 buyers, >=2 buys, net >=0 TP25/SL12',dict(min_buyers=2,min_buys=2,min_net=0,tp=25,sl=12)),
      ('rolling 500ms >=2 buyers, >=2 buys, net >=0.20 SOL TP8/SL5',dict(min_buyers=2,min_buys=2,min_net=.2,rolling=True)),
    ]
    for label,cfg in tests:
        print('\n'+label)
        for k,v in data.items():print(k,show(sim(v,**cfg)))
