"""Report aggregate live Betstamp three-point market coverage, without keys."""
from collections import Counter, defaultdict
from datetime import datetime
import json
import os
import sqlite3
import sys
from zoneinfo import ZoneInfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pipeline'))
from fetch_betstamp_lines import DEFAULT_BOOKS, fetch, normalize


def diagnose(fixtures, markets, date, books):
    ids = set()
    for fixture in fixtures:
        try:
            tip = datetime.fromisoformat(fixture['date'].replace('Z','+00:00'))
            if tip.astimezone(ZoneInfo('America/New_York')).date().isoformat() == date:
                ids.add(fixture['id'])
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
    totals = Counter()
    names = Counter()
    all_props = Counter()
    sources = defaultdict(Counter)
    per_name = defaultdict(Counter)
    for m in markets:
        if m.get('fixture_id') not in ids:
            continue
        label = str(m.get('prop_name') or '')
        if m.get('bet_type') == 'Player Prop' and m.get('period') == 'FT' and not any(m.get(k) for k in ('is_live','is_otb','i_hidden')):
            all_props[label] += 1
        if not any(x in label.casefold() for x in ('3', 'three')):
            continue
        names[label] += 1
        if m.get('bet_type') != 'Player Prop':
            totals['not_player_prop'] += 1
            continue
        if any(m.get(k) for k in ('is_live', 'is_otb', 'i_hidden')):
            totals['live_or_unavailable'] += 1
            continue
        if m.get('period') != 'FT':
            totals['other_period'] += 1
            continue
        provider=books.get(str(m.get('odd_provider_id')), 'unknown')
        side=m.get('side_type') or 'unknown'
        per_name[label]['active'] += 1
        per_name[label]['side_'+side] += 1
        totals['active_threes'] += 1
        if m.get('is_alt'):
            totals['active_alt'] += 1
        try:
            price=float(m['odds'])
        except (KeyError,TypeError,ValueError):
            totals['invalid_price'] += 1
            continue
        if price >= 5 and side in ('Over','Yes'):
            per_name[label]['400_plus_over'] += 1
            totals['active_400_plus_over'] += 1
            sources[provider]['400_plus_over'] += 1
            if m.get('is_alt'):
                totals['active_400_plus_over_alt'] += 1
        sources[provider]['active_threes'] += 1
    return {'date':date,'matched_date_fixtures':len(ids),'active_prop_names':all_props,'matched_name_counts':names,
            'counts':totals,'by_prop_name':dict(per_name),'books':dict(sources)}


def main():
    date=datetime.now(ZoneInfo('America/New_York')).date().isoformat()
    books=json.loads(os.environ.get('BETSTAMP_BOOKS') or json.dumps(DEFAULT_BOOKS))
    fixtures=fetch('fixtures')
    reference=fetch('players')
    markets=fetch('markets',book_ids=','.join(books),bet_types='player_prop,spread,total,moneyline',
                  periods='FT',is_live='false')
    report=diagnose(fixtures,markets,date,books)
    with sqlite3.connect(os.environ.get('BDL_DB','bdl_nba.sqlite')) as db:
        db.row_factory=sqlite3.Row
        games=[dict(r) for r in db.execute('''select g.game_id,a.abbr as away,h.abbr as home from games g
          join teams a on a.team_id=g.visitor_team_id join teams h on h.team_id=g.home_team_id
          where g.date=? and g.postponed=0''',(date,))]
        players=[dict(r) for r in db.execute('''select p.player_id,p.first_name || ' ' || p.last_name as player,
          t.abbr as team from active_players p join teams t on t.team_id=p.team_id''')]
    if games:
        rows=list(normalize(date,games,players,fixtures,reference,markets,books))
        threes=[r for r in rows if r.get('stat')=='threes']
        def longprice(r):
            return max((float(r.get(k) or 0) for k in ('over_odds','yes_odds')),default=0)>=400
        report['normalized']={'all_lines':len(rows),'threes_lines':len(threes),
                              'threes_400_plus_over':sum(longprice(r) for r in threes)}
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
