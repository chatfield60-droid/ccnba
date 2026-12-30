"""Aggregate a read-only live Betstamp double-double coverage snapshot."""
from collections import Counter,defaultdict
from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pipeline'))
from fetch_betstamp_lines import DEFAULT_BOOKS,fetch,normalize


def band(price):
    return '400-599' if price<7 else '600-1499' if price<16 else '1500+'


def diagnose(fixtures,markets,date,books):
    ids=set()
    for f in fixtures:
        try:
            tip=datetime.fromisoformat(f['date'].replace('Z','+00:00'))
            if tip.astimezone(ZoneInfo('America/New_York')).date().isoformat()==date:ids.add(f['id'])
        except (ValueError,TypeError,KeyError,AttributeError):continue
    counts=Counter();sources=defaultdict(Counter)
    for m in markets:
        if m.get('fixture_id') not in ids or m.get('prop_name')!='Double+Double' or m.get('bet_type')!='Player Prop':continue
        if any(m.get(k) for k in ('is_live','is_otb','i_hidden')) or m.get('period')!='FT':
            counts['unavailable_or_other_period']+=1;continue
        side=m.get('side_type') or 'unknown';counts['active_'+side]+=1
        try:p=float(m['odds'])
        except (ValueError,TypeError,KeyError):continue
        if side in ('Yes','Over') and p>=5:
            name=band(p);counts['yes_'+name]+=1
            sources[books.get(str(m.get('odd_provider_id')),'unknown')][name]+=1
    return {'date':date,'matched_date_fixtures':len(ids),'raw_counts':counts,'longshot_yes_by_book':dict(sources)}


def main():
    date=datetime.now(ZoneInfo('America/New_York')).date().isoformat()
    books=json.loads(os.environ.get('BETSTAMP_BOOKS') or json.dumps(DEFAULT_BOOKS))
    fixtures=fetch('fixtures');reference=fetch('players')
    markets=fetch('markets',book_ids=','.join(books),bet_types='player_prop,spread,total,moneyline',
                  periods='FT',is_live='false')
    out=diagnose(fixtures,markets,date,books)
    with sqlite3.connect(os.environ.get('BDL_DB','bdl_nba.sqlite')) as db:
        db.row_factory=sqlite3.Row
        games=[dict(r) for r in db.execute('''select g.game_id,a.abbr as away,h.abbr as home from games g
          join teams a on a.team_id=g.visitor_team_id join teams h on h.team_id=g.home_team_id
          where g.date=? and g.postponed=0''',(date,))]
        players=[dict(r) for r in db.execute('''select p.player_id,p.first_name || ' ' || p.last_name as player,
          t.abbr as team from active_players p join teams t on t.team_id=p.team_id''')]
    if games:
        rows=list(normalize(date,games,players,fixtures,reference,markets,books))
        double=[r for r in rows if r.get('stat')=='double_double']
        prices=Counter()
        for r in double:
            try:
                american=float(r.get('yes_odds') or r.get('over_odds') or 0)
                if american>=400:prices[band(1+american/100)]+=1
            except (ValueError,TypeError):continue
        out['normalized']={'all_double_double_lines':len(double),'yes_longshot_by_band':prices}
    print(json.dumps(out,indent=2))


if __name__=='__main__':main()
