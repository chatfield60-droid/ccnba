"""Chronological study of archived +400 to +599 three-point forecasts.

Private archived predictions and box scores are inputs; only aggregate
statistics are emitted. Every candidate is specified before the later dates.
"""
import argparse
from collections import Counter, defaultdict
import math
from pathlib import Path
import random
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'model'))
from audit_longshot_edges import load_rows
from audit_threes import poisson_over
from bdlbox.longshots import _fit_offset, adjust_probability


def logit(p):
    p = max(1e-8, min(1-1e-8, p))
    return math.log(p/(1-p))


def logistic(x):
    return 1/(1+math.exp(-max(-30, min(30, x))))


def enrich(rows, database):
    history = defaultdict(list)
    with sqlite3.connect(f'file:{database}?mode=ro', uri=True) as db:
        for pid, day, minutes, attempts in db.execute(
            'select player_id,date,min,fg3a from player_stats order by date'):
            try:
                minutes, attempts = float(minutes or 0), float(attempts or 0)
            except (TypeError, ValueError):
                continue
            if minutes > 0:
                history[pid].append((day, minutes, attempts))
    for r in rows:
        prior = [x for x in history[r['player_id']] if x[0] < r['date']][-20:]
        if len(prior) < 10:
            continue
        rate20 = sum(x[2] for x in prior)/sum(x[1] for x in prior)
        if rate20 <= 0:
            continue
        rate5 = sum(x[2] for x in prior[-5:])/sum(x[1] for x in prior[-5:])
        m10 = sum(x[1] for x in prior[-10:])/10
        r.update(prior_games=len(prior), role='30+' if m10>=30 else '20-29' if m10>=20 else '<20',
                 attempt_ratio=rate5/rate20)
    return [r for r in rows if 'role' in r]


def baseline(rows):
    return [r['p_display'] for r in rows]


def proxy(row, strength):
    """Approximate a rate change; not a new simulation or attempt forecast."""
    p = row['p_display']
    try:
        mean = max(.01, float(row['model_mean']))
        line = float(row['line']) - 1  # YES is >= an integer threshold
        factor = max(.8, min(1.2, row['attempt_ratio'] ** strength))
        old, new = poisson_over(mean, line), poisson_over(mean*factor, line)
        # At +400..+599 the live one-sided threes path applies a .88 tail
        # factor after the logit blend. Recover it before shifting the model
        # component, then apply it once again.
        pre_tail = max(1e-8, min(1-1e-8, p/.88))
        return .88*logistic(logit(pre_tail)+.414*(logit(new)-logit(old)))
    except (ValueError, TypeError, KeyError, OverflowError):
        return p


def metrics(rows, probabilities):
    n = len(rows)
    if not n:
        return {'n': 0}
    nll = brier = hit = 0.
    for r,p in zip(rows,probabilities):
        y = int(r['result']=='win')
        p = max(1e-8,min(1-1e-8,p))
        nll -= y*math.log(p)+(1-y)*math.log(1-p)
        brier += (p-y)**2
        hit += y
    return dict(n=n, predicted=round(sum(probabilities)/n,5), observed=round(hit/n,5),
                log_loss=round(nll/n,6), brier=round(brier/n,6))


def game_bootstrap(rows, a, b):
    grouped = defaultdict(list)
    for r,pa,pb in zip(rows,a,b):
        y=int(r['result']=='win')
        loss=lambda p: -(y*math.log(max(p,1e-8))+(1-y)*math.log(max(1-p,1e-8)))
        grouped[r['game_id']].append(loss(pa)-loss(pb))
    games=list(grouped.values())
    if not games: return None
    rng=random.Random(37); samples=[]
    for _ in range(1000):
        draw=[x for _ in games for x in rng.choice(games)]
        samples.append(sum(draw)/len(draw))
    samples.sort()
    return {'games':len(games),'replicates':len(samples),'p025':round(samples[24],6),
            'p975':round(samples[974],6)}


def betting(rows, probabilities):
    eligible=[]
    for r,p in zip(rows,probabilities):
        reason=r.get('reason','')
        # Only remove the directional check in this hypothetical. Do not
        # silently remove a failed game check or other hard exclusion.
        if not reason.startswith('value is on '): continue
        if any(x!='no edge after calibration' for x in reason.split('; ')[1:]): continue
        ev=p*(1+r['odds']/100)-1
        if .08<=ev<.15:
            eligible.append((r,ev))
    won=sum(r['result']=='win' for r,_ in eligible)
    units=sum(r['units'] for r,_ in eligible)
    return {'n':len(eligible),'wins':won,'losses':len(eligible)-won,'units':round(units,2),
            'roi':round(units/len(eligible),4) if eligible else None}


def offered_population(rows):
    if not rows: return {'n':0}
    wins=sum(r['result']=='win' for r in rows)
    units=sum(r['units'] for r in rows)
    return {'n':len(rows),'wins':wins,'losses':len(rows)-wins,'units':round(units,2),
            'roi':round(units/len(rows),4),
            'mean_break_even':round(sum(100/(100+r['odds']) for r in rows)/len(rows),5)}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--archives',required=True);ap.add_argument('--database',required=True)
    ap.add_argument('--test-start',default='2026-12-10');ap.add_argument('--out',required=True)
    args=ap.parse_args()
    raw, coverage, _ = load_rows(args.archives,args.database)
    raw=[r for r in raw if r['stat']=='threes' and r['pick']=='YES' and 400<=r['odds']<600]
    # Fixed, outcome-blind quote selection: best archived model EV per player-game.
    grouped={}
    for r in raw:
        key=(r['date'],r['game_id'],r['player_id'])
        if key not in grouped or float(r['ev_calibrated_raw'])>float(grouped[key]['ev_calibrated_raw']):
            grouped[key]=r
    rows=enrich(list(grouped.values()),args.database)
    train=[r for r in rows if r['date']<args.test_start]
    valid=[r for r in rows if r['date']>=args.test_start]
    # Learned on earlier dates only. This choice is not selected using validation.
    obs=[(r['p_display'],r['result']=='win',1) for r in train]
    pooled=_fit_offset(obs) if obs else 0.
    role_offsets={}
    for role in ('30+','20-29','<20'):
        part=[(r['p_display'],r['result']=='win',1) for r in train if r['role']==role]
        role_offsets[role]=_fit_offset(part, prior=pooled, strength=10) if part else pooled
    grid=(0.,.25,.5,.75)
    chosen=min(grid,key=lambda k:metrics(train,[proxy(r,k) for r in train])['log_loss']) if train else 0.
    variants={
        'baseline':baseline(valid),
        'pooled_offset':[adjust_probability(r['p_display'],pooled) for r in valid],
        'role_offset':[adjust_probability(r['p_display'],role_offsets[r['role']]) for r in valid],
        'attempt_proxy':[proxy(r,chosen) for r in valid],
    }
    import json
    result={'method':'Earliest archived pre-tip game snapshot; highest-EV +400..+599 YES threes quote per player-game, selected without outcomes. Excludes DNP, missing boxes, >=15% raw EV rows absent from archives, and fewer than 10 prior appearances. Prior dates only. Fit on dates before test-start; evaluate fixed candidates on later dates. All candidates are retrospective; betting ignores only directional gate, not game checks, and does not reconstruct all Suggested checks.',
            'coverage':coverage,'total_filtered_quotes':len(raw),'player_games':len(rows),
            'train_dates':dict(sorted(Counter(r['date'] for r in train).items())),
            'validation_dates':dict(sorted(Counter(r['date'] for r in valid).items()),),
            'train_roles':dict(Counter(r['role'] for r in train)),
            'validation_roles':dict(Counter(r['role'] for r in valid)),
            'validation_all_offers_descriptive':offered_population(valid),
            'pooled_offset':pooled,'role_offsets':role_offsets,
            'attempt_proxy_train':{str(k):metrics(train,[proxy(r,k) for r in train]) for k in grid},
            'selected_attempt_strength':chosen,
            'validation':{k:{**metrics(valid,p),'hypothetical_bets':betting(valid,p),
                              'log_loss_improvement_ci':game_bootstrap(valid,variants['baseline'],p)}
                          for k,p in variants.items()},
            'validation_by_role':{role:metrics([r for r in valid if r['role']==role],
                                         [r['p_display'] for r in valid if r['role']==role])
                                  for role in ('30+','20-29','<20')}}
    Path(args.out).write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))


if __name__=='__main__':main()
