"""Chronological, pregame double-double longshot calibration replay.

Inputs are private forecast archives and an authorized box-score database.
Output consists only of aggregate statistics; do not publish inputs.
"""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sqlite3
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'model'))
from audit_longshot_edges import load_rows
from audit_threes_longshots import metrics, game_bootstrap
from bdlbox.longshots import _fit_offset, adjust_probability, market_blend

CATEGORIES=('pts','reb','ast','stl','blk')


def band(odds):
    return '400-599' if odds<600 else '600-1499' if odds<1500 else '1500+'


def select(rows):
    """One highest archived offered price per player-game; outcomes unused."""
    grouped={}
    for r in rows:
        if r['stat']!='double_double' or r['pick']!='YES' or r['odds']<400:
            continue
        key=(r['date'],r['game_id'],r['player_id'])
        if key not in grouped or r['odds']>grouped[key]['odds']:
            grouped[key]=r
    return list(grouped.values())


def enrich(rows,database):
    history=defaultdict(list)
    boxes={}
    with sqlite3.connect(f'file:{database}?mode=ro',uri=True) as db:
        db.row_factory=sqlite3.Row
        for r in db.execute('select game_id,player_id,date,min,pts,reb,ast,stl,blk from player_stats order by date'):
            try:
                minutes=float(r['min'] or 0)
                if minutes<=0 or any(r[k] is None for k in CATEGORIES):continue
                success=tuple(k for k in CATEGORIES if float(r[k])>=10)
                history[r['player_id']].append((r['date'],minutes,int(len(success)>=2)))
                boxes[(r['game_id'],r['player_id'])]=success
            except (ValueError,TypeError):continue
    output=[]
    for r in rows:
        past=[x for x in history[r['player_id']] if x[0]<r['date']][-20:]
        actual=boxes.get((r['game_id'],r['player_id']))
        if len(past)<10 or actual is None:continue
        min10=sum(x[1] for x in past[-10:])/10
        role='30+' if min10>=30 else '20-29' if min10>=20 else '<20'
        output.append(dict(r,prior_hits=sum(x[2] for x in past),prior_n=len(past),role=role,
                           price_band=band(r['odds']),actual_categories=actual))
    return output


def historical_probability(r,strength):
    # Empirical Bayes: shrinking prior played-game DD frequency toward the
    # current forecast; no present/future box score is used.
    p=r['p_display']
    recent=(r['prior_hits']+20*p)/(r['prior_n']+20)
    return p+strength*(recent-p)


def eligible(rows,ps):
    picked=[]
    for r,p in zip(rows,ps):
        reason=r.get('reason','')
        # Research counterfactual ignores only the 50% direction gate and
        # the historical no-edge reason; it retains game and other blockers.
        if not reason.startswith('value is on '):continue
        if any(x!='no edge after calibration' for x in reason.split('; ')[1:]):continue
        ev=p*(1+r['odds']/100)-1
        if .08<=ev<.15:picked.append(r)
    return picked


def hypothetical(rows,ps):
    picked=eligible(rows,ps)
    n=len(picked);wins=sum(r['result']=='win' for r in picked);profit=sum(r['units'] for r in picked)
    return {'n':n,'wins':wins,'losses':n-wins,'units':round(profit,2),'roi':round(profit/n,4) if n else None}


def population(rows):
    n=len(rows);wins=sum(r['result']=='win' for r in rows);profit=sum(r['units'] for r in rows)
    return {'n':n,'wins':wins,'losses':n-wins,'units':round(profit,2),'roi':round(profit/n,4) if n else None,
            'mean_break_even':round(sum(100/(100+r['odds']) for r in rows)/n,5) if n else None}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--archives',required=True);ap.add_argument('--database',required=True)
    ap.add_argument('--test-start',default='2026-12-10');ap.add_argument('--out',required=True)
    ap.add_argument('--selections',help='Private local path for exact-match CLV investigation')
    args=ap.parse_args()
    raw,coverage,games=load_rows(args.archives,args.database)
    selected=select(raw);rows=enrich(selected,args.database)
    train=[r for r in rows if r['date']<args.test_start]
    valid=[r for r in rows if r['date']>=args.test_start]
    obs=lambda subset:[(r['p_display'],r['result']=='win',1.) for r in subset]
    pooled=_fit_offset(obs(train)) if train else 0.
    offsets={}
    for key in ('400-599','600-1499','1500+'):
        subset=[r for r in train if r['price_band']==key]
        offsets[key]=_fit_offset(obs(subset),prior=pooled,strength=10) if subset else pooled
    # One-sided offered price includes vig. This fits a regularized intercept
    # around a fixed half-blend, not a two-sided or no-vig consensus.
    half=[(market_blend(r['p_display'],r['odds'],0,.5),r['result']=='win',1.) for r in train]
    half_offset=_fit_offset(half) if half else 0.
    grid=(0.,.25,.5,1.)
    chosen=min(grid,key=lambda w:metrics(train,[historical_probability(r,w) for r in train])['log_loss']) if train else 0.
    candidates={
      'baseline':[r['p_display'] for r in valid],
      'pooled_offset':[adjust_probability(r['p_display'],pooled) for r in valid],
      'odds_band_offsets':[adjust_probability(r['p_display'],offsets[r['price_band']]) for r in valid],
      'offered_price_half_blend':[market_blend(r['p_display'],r['odds'],half_offset,.5) for r in valid],
      'recent_history':[historical_probability(r,chosen) for r in valid],
    }
    groups={}
    for group in ('price_band','role'):
        labels=('400-599','600-1499','1500+') if group=='price_band' else ('30+','20-29','<20')
        groups[group]={}
        for label in labels:
            subset=[r for r in valid if r[group]==label]
            indices=[i for i,r in enumerate(valid) if r[group]==label]
            candidate_metrics={}
            for name,ps in candidates.items():
                current=[ps[i] for i in indices]
                candidate_metrics[name]={**metrics(subset,current),
                    'log_loss_improvement_ci':game_bootstrap(subset,
                        [r['p_display'] for r in subset],current)}
            groups[group][label]={**metrics(subset,[r['p_display'] for r in subset]),
                                  'offered_population':population(subset),
                                  'candidate_metrics':candidate_metrics}
    categories=Counter('+'.join(r['actual_categories']) for r in valid if len(r['actual_categories'])>=2)
    out={'method':'Earliest pre-tip forecast per game; best archived YES price >=+400 per player-game, selected without outcomes. Final boxes and at least ten prior appearances with complete categories required. Fit before test-start, evaluate on later dates. Missing over-cap and zero-probability rows bias this exported population. Candidate fits and dates are retrospective.',
         'coverage':coverage,'all_archived_games':games,'all_eligible_offers':len(selected),
         'excluded_insufficient_history_or_boxes':len(selected)-len(rows),
         'train_dates':dict(sorted(Counter(r['date'] for r in train).items())),
         'validation_dates':dict(sorted(Counter(r['date'] for r in valid).items())),
         'train_bands':dict(Counter(r['price_band'] for r in train)),
         'train_roles':dict(Counter(r['role'] for r in train)),
         'pooled_offset':pooled,'band_offsets':offsets,'market_half_offset':half_offset,
         'recent_history_training':{str(w):metrics(train,[historical_probability(r,w) for r in train]) for w in grid},
         'selected_history_weight':chosen,
         'validation':{name:{**metrics(valid,ps),'hypothetical_bets':hypothetical(valid,ps),
                            'log_loss_improvement_ci':game_bootstrap(valid,candidates['baseline'],ps)}
                       for name,ps in candidates.items()},
         'validation_by_group':groups,'validation_actual_categories':categories}
    if args.selections:
        Path(args.selections).write_text(json.dumps({k:eligible(valid,p) for k,p in candidates.items()}))
    Path(args.out).write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))


if __name__=='__main__':main()
