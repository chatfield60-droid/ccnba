"""Convert Betstamp's pregame NBA markets to the model's line CSV."""
import argparse
import csv
import datetime as dt
import json
import math
import os
import sqlite3
import statistics
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from zoneinfo import ZoneInfo


TEAM_ALIAS = {'WSH': 'WAS', 'NY': 'NYK', 'NO': 'NOP', 'SA': 'SAS', 'GS': 'GSW',
              'BKN': 'BKN', 'BRK': 'BKN', 'PHO': 'PHX', 'UTAH': 'UTA'}
PROPS = {'Points': 'points', 'Rebounds': 'rebounds', 'Assists': 'assists',
         '3 Point FG': 'threes', 'Pts+Rebs': 'points_rebounds',
         'Pts+Asts': 'points_assists', 'Rebs+Asts': 'rebounds_assists',
         'Pts+Rebs+Asts': 'points_rebounds_assists', 'Blocks': 'blocks',
         'Steals': 'steals', 'Steals+Blocks': 'steals_blocks',
         'Double+Double': 'double_double', 'Triple+Double': 'triple_double'}
DEFAULT_BOOKS = {'100': 'FanDuel', '200': 'DraftKings', '300': 'Caesars',
                 '400': 'BetMGM group', '500': 'BetRivers group',
                 '365': 'bet365', '722': 'Fanatics'}
TEAM_MARKETS = {'Moneyline': 'moneyline', 'Spread': 'spread', 'Total': 'game_total'}
FIELDS = ['game_id','game','player_id','player','team','stat','line','over_odds',
          'under_odds','yes_odds','home_odds','away_odds','over_book','under_book',
          'book','p_book_over','line_type','quote_count']
ET = ZoneInfo('America/New_York')


def fetch(resource, **params):
    query = urllib.parse.urlencode({'league': 'NBA', **params})
    request = urllib.request.Request(f'https://api.pro.betstamp.com/api/{resource}?{query}',
                                     headers={'X-API-KEY': os.environ['BETSTAMP_API_KEY']})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return json.load(response)[resource]
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 3:
                raise
        except (TimeoutError, urllib.error.URLError):
            if attempt == 3:
                raise
        time.sleep(2 ** attempt)


def name_key(name):
    return ''.join(c for c in unicodedata.normalize('NFKD', name.casefold())
                   if c.isalnum())


def american(decimal):
    return round(100 * (decimal - 1) if decimal >= 2 else -100 / (decimal - 1))


def team_code(code):
    return TEAM_ALIAS.get(code, code)


def normalize(date, games, players, fixtures, reference_players, markets, books, tracked=None, captured=None):
    game_keys = defaultdict(list)
    for game in games:
        game_keys[(team_code(game['away']), team_code(game['home']))].append(game)
    fixture_games = {}
    for f in fixtures:
        if not f['home_abbr'] or not f['away_abbr']:
            continue
        tip = dt.datetime.fromisoformat(f['date'].replace('Z', '+00:00'))
        matches = game_keys[(team_code(f['away_abbr']), team_code(f['home_abbr']))]
        if tip.astimezone(ET).date().isoformat() == date and len(matches) == 1:
            fixture_games[f['id']] = matches[0]
    if not fixture_games:
        raise ValueError(f'No Betstamp fixtures matched NBA games for {date}')

    player_keys = defaultdict(list)
    for p in players:
        player_keys[(team_code(p['team']), name_key(p['player']))].append(p)
    player_map = {}
    for p in reference_players:
        matches = player_keys[(team_code(p['team_abbr']), name_key(p['full_name']))]
        if len(matches) == 1:
            player_map[p['id']] = matches[0]

    groups = defaultdict(dict)
    for m in markets:
        game = fixture_games.get(m['fixture_id'])
        book = books.get(str(m['odd_provider_id']))
        if not game or not book or any(m.get(k) for k in ('is_live', 'is_otb', 'i_hidden')):
            continue
        if m['period'] != 'FT' or not math.isfinite(m['odds']) or m['odds'] <= 1:
            continue
        player = player_map.get(m['player_id'])
        side = m['side_type']
        line = float(m['number'])
        if m['bet_type'] == 'Player Prop':
            stat = PROPS.get(m['prop_name'])
            if not stat or not player or team_code(player['team']) not in (team_code(game['home']), team_code(game['away'])):
                continue
        else:
            stat = TEAM_MARKETS.get(m['bet_type'])
            player = None
            if stat == 'spread' and side == 'Away':
                line = -line
        if stat in ('double_double', 'triple_double') and side in ('Yes', 'No'):
            line = 0.5
            side = 'Over' if side == 'Yes' else 'Under'
        if not stat or side not in ('Over', 'Under', 'Home', 'Away'):
            continue
        identity = (game['game_id'], player['player_id'] if player else None, stat, line)
        offer = groups[identity].get((book, side))
        if offer is None or m['updated_at'] > offer['updated_at']:
            groups[identity][(book, side)] = m

    games_by_id = {g['game_id']: g for g in games}
    players_by_id = {p['player_id']: p for p in players}
    for (gid, pid, stat, line), offers in sorted(groups.items(), key=lambda item: str(item[0])):
        if captured is not None and pid and tracked is not None:
            for (book, side), market in offers.items():
                selections = [(line, side.upper())]
                if stat in ('double_double', 'triple_double'):
                    selections.append((line, 'YES' if side == 'Over' else 'NO'))
                elif side == 'Over' and line % 1 == .5:
                    selections.append((math.ceil(line), 'YES'))
                for threshold, pick in selections:
                    if (int(gid), int(pid), stat, float(threshold), pick, book.casefold()) in tracked:
                        captured.append(dict(game_id=gid, player_id=pid, stat=stat, line=threshold,
                                             pick=pick, book=book, odds=american(market['odds']),
                                             book_updated_at=market.get('updated_at')))
        left, right = ('Home', 'Away') if stat in ('spread', 'moneyline') else ('Over', 'Under')
        pairs = [(book, offers[(book, left)], offers[(book, right)])
                 for book in sorted({book for book, _ in offers})
                 if (book, left) in offers and (book, right) in offers]
        game = games_by_id[gid]
        row = dict(game_id=gid, game=f"{game['away']} @ {game['home']}", stat=stat, line=line)
        if pid:
            row.update(players_by_id[pid])
        if pairs:
            # The consensus needs both sides at the same book. The best
            # executable quote does not: another book may offer only one side.
            best_left = max(((book, market) for (book, side), market in offers.items() if side == left),
                            key=lambda offer: offer[1]['odds'])
            best_right = max(((book, market) for (book, side), market in offers.items() if side == right),
                             key=lambda offer: offer[1]['odds'])
            left_price, right_price = american(best_left[1]['odds']), american(best_right[1]['odds'])
            row.update(over_odds=left_price, under_odds=right_price,
                       over_book=best_left[0], under_book=best_right[0], quote_count=len(pairs),
                       p_book_over=statistics.median(
                           (1 / a['odds']) / (1 / a['odds'] + 1 / b['odds']) for _, a, b in pairs),
                       line_type='alternate' if all(a['is_alt'] and b['is_alt'] for _, a, b in pairs)
                       else 'most_quoted')
            if left == 'Home':
                row.update(home_odds=left_price, away_odds=right_price)
            yield row
        elif pid and stat in ('double_double', 'triple_double'):
            yes = [(book, market) for (book, side), market in offers.items() if side == 'Over']
            if yes:
                book, best = max(yes, key=lambda offer: offer[1]['odds'])
                yield dict(row, yes_odds=american(best['odds']), book=book,
                           line_type='most_quoted', quote_count=len(yes))
        elif pid and line % 1 == .5:
            # For integer counting stats, Over 19.5 and 20+ settle identically.
            overs = [(book, m) for (book, side), m in offers.items() if side == 'Over']
            if overs:
                book, best = max(overs, key=lambda offer: offer[1]['odds'])
                yield dict(row, line=math.ceil(line), yes_odds=american(best['odds']),
                           book=book, line_type='alternate', quote_count=len(overs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date', required=True)
    parser.add_argument('--tracked-board', help='Capture per-book quotes for published Suggested and Lean props')
    parser.add_argument('--captured-quotes', help='Write tracked per-book quotes as JSON')
    args = parser.parse_args()
    books = json.loads(os.environ.get('BETSTAMP_BOOKS') or json.dumps(DEFAULT_BOOKS))
    if not books or len(set(books.values())) != len(books):
        parser.error('BETSTAMP_BOOKS must map provider IDs to distinct sportsbook names')
    with sqlite3.connect(os.environ.get('BDL_DB', 'bdl_nba.sqlite')) as db:
        db.row_factory = sqlite3.Row
        games = [dict(r) for r in db.execute('''
            SELECT g.game_id, a.abbr AS away, h.abbr AS home FROM games g
            JOIN teams a ON a.team_id=g.visitor_team_id JOIN teams h ON h.team_id=g.home_team_id
            WHERE g.date=? AND g.postponed=0
        ''', (args.date,))]
        players = [dict(r) for r in db.execute('''
            SELECT p.player_id, p.first_name || ' ' || p.last_name AS player, t.abbr AS team
            FROM active_players p JOIN teams t ON t.team_id=p.team_id
        ''')]

    tracked = None
    captured = []
    if args.tracked_board:
        tracked = set()
        for row in json.loads(open(args.tracked_board).read()):
            if row.get('tier') not in ('suggested','lean') or not row.get('player_id') or not row.get('book'):
                continue
            try:
                tracked.add((int(row['game_id']),int(row['player_id']),row['stat'],float(row['line']),row['pick'],row['book'].strip().casefold()))
            except (KeyError,ValueError,TypeError,AttributeError):
                continue
    if not games:
        rows = []
    else:
        rows = list(normalize(args.date, games, players, fetch('fixtures'), fetch('players'),
                              fetch('markets', book_ids=','.join(books),
                                    bet_types='player_prop,spread,total,moneyline',
                                    periods='FT', is_live='false'), books, tracked, captured))
        if not any(row.get('player_id') for row in rows):
            raise ValueError('No Betstamp player markets matched the NBA slate')
    writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    if args.captured_quotes:
        with open(args.captured_quotes,'w') as output:
            json.dump(captured,output,allow_nan=False)
    print(f'Betstamp matched {len(rows)} lines', file=sys.stderr)


if __name__ == '__main__':
    main()
