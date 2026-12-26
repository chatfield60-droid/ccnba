"""Compare props with the last observed matching pre-tip book quote.

These snapshots are not guaranteed to be the sportsbook's actual closing price.
The lines archive retains the best offered book per side, not every book.
"""
import csv
from datetime import datetime
import io
import json
import math
from pathlib import Path


def implied(odds):
    return 100 / (odds + 100) if odds > 0 else -odds / (-odds + 100)


def attach_prop_snapshot_clv(history, day, games, archive_dir=Path('out/calibration'), price_dir=Path('out/price-snapshots')):
    tips = {}
    for gid, game in games.items():
        try:
            tip = datetime.fromisoformat(game['datetime'].replace('Z', '+00:00'))
            if tip.tzinfo:
                tips[int(gid)] = tip
        except (TypeError, ValueError, AttributeError):
            pass
    quotes = {}
    for path in archive_dir.glob(f'{day}_*.json'):
        data = json.loads(path.read_text())
        if data.get('date') != day or not data.get('published_at_utc') or not data.get('lines_csv'):
            continue
        try:
            stamp = datetime.fromisoformat(data['published_at_utc'].replace('Z', '+00:00'))
        except (ValueError, TypeError):
            continue
        if not stamp.tzinfo:
            continue
        for line in csv.DictReader(io.StringIO(data['lines_csv'])):
            try:
                gid, pid = int(float(line['game_id'])), int(float(line['player_id']))
                threshold = float(line['line'])
            except (ValueError, TypeError, KeyError):
                continue
            if gid not in tips or stamp >= tips[gid] or not math.isfinite(threshold):
                continue
            for side, price_col, book_col in (('OVER','over_odds','over_book'),
                                               ('UNDER','under_odds','under_book'),
                                               ('YES','yes_odds','book')):
                try:
                    price = float(line[price_col]); book = line[book_col].strip()
                except (KeyError, ValueError, TypeError, AttributeError):
                    continue
                if not book or not math.isfinite(price) or abs(price) < 100:
                    continue
                key = (gid, pid, line['stat'], threshold, side, book.casefold())
                quotes.setdefault(key, []).append((stamp, price, book, 'model refresh', None))
    for path in price_dir.glob(f'{day}_*.json'):
        data = json.loads(path.read_text())
        if data.get('date') != day or not data.get('captured_at_utc'):
            continue
        try:
            stamp = datetime.fromisoformat(data['captured_at_utc'].replace('Z', '+00:00'))
        except (TypeError, ValueError):
            continue
        if not stamp.tzinfo:
            continue
        for item in data.get('quotes', []):
            try:
                gid=int(item['game_id']); pid=int(item['player_id']); threshold=float(item['line'])
                book=item['book'].strip(); price=float(item['odds']); side=item['pick']
                if gid not in tips or stamp >= tips[gid] or side not in ('OVER','UNDER','YES','NO') or not book or not math.isfinite(price) or abs(price)<100 or not math.isfinite(threshold):
                    continue
                key=(gid,pid,item['stat'],threshold,side,book.casefold())
                quotes.setdefault(key, []).append((stamp,price,book,'30-minute refresh',item.get('book_updated_at')))
            except (KeyError,ValueError,TypeError,AttributeError):
                continue
    matched = 0
    for row in history:
        if row.get('date') != day or not row.get('player_id') or row.get('pick') not in ('OVER','UNDER','YES','NO'):
            continue
        if row.get('result') not in ('win','loss','push') or not row.get('book') or not row.get('posted_at'):
            continue
        try:
            key = (int(row['game_id']), int(row['player_id']), row['stat'], float(row['line']),
                   row['pick'], row['book'].strip().casefold())
            posted = datetime.fromisoformat(row['posted_at'].replace('Z', '+00:00'))
            offered = float(row['odds'])
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
        if not posted.tzinfo or not math.isfinite(offered) or abs(offered) < 100:
            continue
        candidates = [q for q in quotes.get(key, []) if q[0] > posted]
        if not candidates:
            continue
        stamp, price, book, source, book_updated_at = max(candidates, key=lambda q: q[0])
        row.update(close_book=book, close_line=row['line'], close_odds=price,
                   close_snapshot_at=stamp.isoformat(),
                   close_source=source,
                   close_book_updated_at=book_updated_at,
                   close_minutes_before_tip=round((tips[key[0]] - stamp).total_seconds() / 60, 2),
                   close_price_clv=round(implied(price) - implied(offered), 6))
        matched += 1
    print(f'Prop same-book, same-line later pre-tip snapshots: {matched} matched')
