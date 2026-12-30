import sqlite3
import tempfile
import unittest
from pathlib import Path
from audit_threes_longshots import enrich, proxy
from diagnose_betstamp_threes import diagnose


class ThreePointLongshotTests(unittest.TestCase):
    def test_prior_role_excludes_target_and_future_games(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'test.sqlite'
            with sqlite3.connect(db) as conn:
                conn.execute('create table player_stats(player_id integer,date text,min real,fg3a real)')
                conn.executemany('insert into player_stats values(?,?,?,?)',
                    [(1,f'2026-01-{day:02}',30,6) for day in range(1,11)]+[(1,'2026-01-11',48,40)])
            rows=enrich([{'player_id':1,'date':'2026-01-11'}],str(db))
            self.assertEqual(rows[0]['role'],'30+')
            self.assertEqual(rows[0]['attempt_ratio'],1)

    def test_zero_proxy_strength_recovers_original_probability(self):
        row={'p_display':.16,'model_mean':2.5,'line':5,'attempt_ratio':1.3}
        self.assertAlmostEqual(proxy(row,0),.16)

    def test_diagnostic_counts_only_active_offers_for_date(self):
        fixtures=[{'id':1,'date':'2026-12-26T23:00:00Z'}]
        row={'fixture_id':1,'bet_type':'Player Prop','prop_name':'3 Point FG',
             'period':'FT','odd_provider_id':1,'side_type':'Over','odds':5.2,'is_alt':True}
        result=diagnose(fixtures,[row,dict(row,is_otb=True),dict(row,fixture_id=2)],
                        '2026-12-26',{'1':'Book'})
        self.assertEqual(result['counts']['active_400_plus_over'],1)
        self.assertEqual(result['counts']['live_or_unavailable'],1)


if __name__=='__main__':unittest.main()
