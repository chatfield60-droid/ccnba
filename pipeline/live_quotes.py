"""Publish a separately timestamped quote overlay; never mutate the posted card."""
import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path


def key(game, player, stat, line, side):
    def number(x):
        try:
            n=float(x)
            return str(int(n)) if math.isfinite(n) and n.is_integer() else f'{n:g}'
        except (TypeError, ValueError): return ''
    return '|'.join((number(game), number(player), str(stat), number(line), str(side)))


def price(value):
    try:
        x=float(value)
        return x if math.isfinite(x) and abs(x)>=100 else None
    except (TypeError, ValueError): return None


def build(predictions, lines, date, snapshot_id, now):
    index={}
    for line in lines:
        for side, odds_field, book_field in (('OVER','over_odds','over_book'),('UNDER','under_odds','under_book'),('HOME','home_odds','over_book'),('AWAY','away_odds','under_book'),('YES','yes_odds','book')):
            odd=price(line.get(odds_field));book=(line.get(book_field) or '').strip()
            if odd is None or not book: continue
            ident=key(line.get('game_id'),line.get('player_id'),line.get('stat'),line.get('line'),side)
            if ident not in index or odd>index[ident][0]:index[ident]=(odd,book)
            # For integer counting stats, Over 3.5 is the same settlement as 4+.
            if side=='OVER' and line.get('player_id'):
                try:
                    n=float(line['line'])
                    if n%1==.5:
                        ident=key(line['game_id'],line['player_id'],line['stat'],math.ceil(n),'YES')
                        if ident not in index or odd>index[ident][0]:index[ident]=(odd,book)
                except (TypeError,ValueError,KeyError): pass
            elif side=='YES' and line.get('player_id') and line.get('stat') not in ('double_double','triple_double'):
                try:
                    n=float(line['line'])
                    if n.is_integer():
                        ident=key(line['game_id'],line['player_id'],line['stat'],n-.5,'OVER')
                        if ident not in index or odd>index[ident][0]:index[ident]=(odd,book)
                except (TypeError,ValueError,KeyError): pass
    quotes={}
    def add(row, side, prob):
        ident=key(row.get('game_id'),row.get('player_id'),row.get('stat'),row.get('line'),side)
        offer=index.get(ident)
        try:
            p=float(prob); ln=float(row['line'])
            # Integer-line O/U or spread markets can push; a conditional hit
            # probability alone does not support a correct expected return.
            if side in ('OVER','UNDER','HOME','AWAY') and ln.is_integer() and row.get('stat')!='moneyline': return
            if not (0<p<1) or not offer:return
            odd,book=offer;decimal=1+odd/100 if odd>0 else 1+100/-odd
            ev=p*decimal-1
            # Preserve the site's 15% publication ceiling.
            if not math.isfinite(ev) or ev>=.15:return
            quotes[ident]={'odds':odd,'book':book,'ev':round(ev,4)}
        except (TypeError,ValueError,KeyError): pass
    for row in predictions:
        add(row,row.get('pick'),row.get('p_display'))
        for side, quote in (row.get('market_sides') or {}).items():add(row,side,quote.get('p_display'))
    return {'date':date,'snapshot_id':snapshot_id,'checked_at':now.astimezone(timezone.utc).isoformat(),'quotes':quotes}


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--date',required=True);ap.add_argument('--lines',default='lines.csv');ap.add_argument('--publish',default='publish');a=ap.parse_args()
    dest=Path(a.publish)/'slates'/a.date
    predictions=json.loads((dest/'predictions.json').read_text());meta=json.loads((dest/'meta.json').read_text())
    with open(a.lines,newline='') as f:lines=list(csv.DictReader(f))
    result=build(predictions,lines,a.date,meta.get('snapshot_id'),datetime.now(timezone.utc))
    (dest/'live-quotes.json').write_text(json.dumps(result,allow_nan=False))
    print(f'Quote overlay for {a.date}: {len(result["quotes"])} priced selections')

if __name__=='__main__':main()
