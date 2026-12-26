import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from prop_close import attach_prop_snapshot_clv


class PropCloseTests(unittest.TestCase):
    def test_only_later_exact_book_side_and_line_before_tip(self):
        game = {1: {'datetime': '2026-12-23T23:00:00+00:00'}}
        pick = {'date':'2026-12-23','game_id':1,'player_id':2,'stat':'threes',
                'line':2.5,'pick':'OVER','book':'Book A','odds':110,
                'posted_at':'2026-12-23T15:00:00+00:00','result':'win'}
        fields = ['game_id','player_id','stat','line','over_odds','under_odds','over_book','under_book','yes_odds','book']
        with tempfile.TemporaryDirectory() as d:
            def archive(name, timestamp, book, odds, line='2.5'):
                stream=io.StringIO();writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
                writer.writerow({'game_id':1,'player_id':2,'stat':'threes','line':line,'over_odds':odds,'over_book':book})
                Path(d,f'2026-12-23_{name}.json').write_text(json.dumps({'date':'2026-12-23','published_at_utc':timestamp,'lines_csv':stream.getvalue()}))
            archive('original','2026-12-23T15:00:00+00:00','Book A','110')
            archive('valid','2026-12-23T22:40:00+00:00','Book A','-110')
            archive('otherbook','2026-12-23T22:50:00+00:00','Book B','-150')
            archive('otherline','2026-12-23T22:55:00+00:00','Book A','-160','3.5')
            archive('aftertip','2026-12-23T23:01:00+00:00','Book A','-180')
            attach_prop_snapshot_clv([pick], '2026-12-23', game, Path(d))
        self.assertEqual(pick['close_odds'],-110)
        self.assertEqual(pick['close_snapshot_at'],'2026-12-23T22:40:00+00:00')
        self.assertEqual(pick['close_minutes_before_tip'],20)
        self.assertAlmostEqual(pick['close_price_clv'],.047619,places=6)

    def test_opening_quote_alone_is_not_a_close(self):
        game = {1: {'datetime':'2026-12-23T23:00:00+00:00'}}
        pick = {'date':'2026-12-23','game_id':1,'player_id':2,'stat':'threes','line':2.5,
                'pick':'OVER','book':'A','odds':100,'posted_at':'2026-12-23T15:00:00+00:00','result':'win'}
        with tempfile.TemporaryDirectory() as d:
            attach_prop_snapshot_clv([pick], '2026-12-23', game, Path(d))
        self.assertNotIn('close_odds',pick)

    def test_half_hour_snapshots_take_latest_before_tip_and_keep_original_price(self):
        game={1:{'datetime':'2026-12-23T23:00:00+00:00'}}
        pick={'date':'2026-12-23','game_id':1,'player_id':2,'stat':'threes','line':2.5,'pick':'OVER','book':'A','odds':110,'posted_at':'2026-12-23T15:00:00+00:00','result':'win'}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            def snap(name,time,odds,book='A'):
                item={'game_id':1,'player_id':2,'stat':'threes','line':2.5,'pick':'OVER','book':book,'odds':odds}
                (p/f'2026-12-23_{name}.json').write_text(json.dumps({'date':'2026-12-23','captured_at_utc':time,'quotes':[item]}))
            snap('earlier','2026-12-23T22:00:00+00:00',-105)
            snap('latest','2026-12-23T22:50:00+00:00',-110)
            snap('wrongbook','2026-12-23T22:55:00+00:00',-150,'B')
            snap('late','2026-12-23T23:01:00+00:00',-170)
            attach_prop_snapshot_clv([pick],'2026-12-23',game,Path(d)/'no-model-archives',p)
        self.assertEqual(pick['odds'],110);self.assertEqual(pick['close_odds'],-110)
        self.assertEqual(pick['close_minutes_before_tip'],10)
        self.assertEqual(pick['close_source'],'30-minute refresh')


if __name__ == '__main__': unittest.main()
