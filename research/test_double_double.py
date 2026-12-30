import sqlite3
import tempfile
from pathlib import Path
import unittest
from audit_double_double import enrich,historical_probability,select
from diagnose_betstamp_doubles import diagnose


class DoubleDoubleAuditTests(unittest.TestCase):
    def test_selection_uses_best_price_without_looking_at_result(self):
        base={'date':'2026-01-11','game_id':2,'player_id':4,'stat':'double_double','pick':'YES'}
        a=dict(base,odds=400,result='win');b=dict(base,odds=600,result='loss')
        self.assertEqual(select([a,b])[0]['odds'],600)

    def test_history_excludes_target_game(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'test.sqlite'
            with sqlite3.connect(db) as c:
                c.execute('create table player_stats(game_id integer,player_id integer,date text,min real,pts real,reb real,ast real,stl real,blk real)')
                c.executemany('insert into player_stats values(?,?,?,?,?,?,?,?,?)',
                    [(d,4,f'2026-01-{d:02}',30,9,9,1,0,0) for d in range(1,11)]+[(11,4,'2026-01-11',35,20,10,1,0,0)])
            row={'player_id':4,'game_id':11,'date':'2026-01-11','p_display':.12,'odds':500}
            out=enrich([row],str(db))[0]
            self.assertEqual(out['prior_hits'],0)
            self.assertEqual(out['actual_categories'],('pts','reb'))
            self.assertEqual(historical_probability(out,0),.12)

    def test_diagnostic_excludes_unavailable_and_distinguishes_price_bands(self):
        fixtures=[{'id':1,'date':'2026-12-26T23:00:00Z'}]
        row={'fixture_id':1,'bet_type':'Player Prop','prop_name':'Double+Double','period':'FT',
             'odd_provider_id':1,'side_type':'Yes','odds':5}
        result=diagnose(fixtures,[row,dict(row,odds=7),dict(row,is_otb=True)],'2026-12-26',{'1':'Book'})
        self.assertEqual(result['raw_counts']['yes_400-599'],1)
        self.assertEqual(result['raw_counts']['yes_600-1499'],1)
        self.assertEqual(result['raw_counts']['unavailable_or_other_period'],1)


if __name__=='__main__':unittest.main()
