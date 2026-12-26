from datetime import datetime, timezone
import unittest
from live_quotes import build, key


class LiveQuotesTests(unittest.TestCase):
    def test_reprices_without_changing_original_card(self):
        original={'game_id':1,'player_id':2,'stat':'rebounds','line':4.5,'pick':'UNDER','odds':-110,'book':'Old','p_display':.52,'ev':-.0073,'tier':'suggested'}
        line={'game_id':'1','player_id':'2','stat':'rebounds','line':'4.5','under_odds':'+110','under_book':'New'}
        out=build([original],[line],'2026-12-26','original',datetime.now(timezone.utc))
        quote=out['quotes'][key(1,2,'rebounds',4.5,'UNDER')]
        self.assertEqual((quote['book'],quote['odds'],quote['ev']),('New',110,.092))
        self.assertEqual((original['odds'],original['book'],original['tier']),(-110,'Old','suggested'))
        self.assertEqual(out['snapshot_id'],'original')

    def test_milestone_over_equivalence_and_public_cap(self):
        original={'game_id':1,'player_id':2,'stat':'rebounds','line':4,'pick':'YES','p_display':.5}
        line={'game_id':'1','player_id':'2','stat':'rebounds','line':'3.5','over_odds':'+120','over_book':'A'}
        k=key(1,2,'rebounds',4,'YES')
        out=build([original],[line],'2026-12-26','x',datetime.now(timezone.utc))
        self.assertEqual(out['quotes'][k]['ev'],.1)
        line['over_odds']='+150'
        out=build([original],[line],'2026-12-26','x',datetime.now(timezone.utc))
        self.assertNotIn(k,out['quotes'])

    def test_no_quote_or_push_line_does_not_invent_price(self):
        p={'game_id':1,'player_id':2,'stat':'points','line':10,'pick':'UNDER','p_display':.5}
        l={'game_id':1,'player_id':2,'stat':'points','line':10,'under_odds':-110,'under_book':'A'}
        self.assertEqual(build([p],[l],'2026-12-26','x',datetime.now(timezone.utc))['quotes'],{})
        self.assertEqual(build([p],[],'2026-12-26','x',datetime.now(timezone.utc))['quotes'],{})

    def test_large_player_ids_are_exact_not_scientific_notation(self):
        self.assertEqual(key(21718363,1091465658,'rebounds',4.5,'UNDER'),
                         '21718363|1091465658|rebounds|4.5|UNDER')

    def test_one_sided_milestone_can_price_equivalent_over(self):
        p={'game_id':1,'player_id':2,'stat':'rebounds','line':3.5,'pick':'OVER','p_display':.5}
        l={'game_id':1,'player_id':2,'stat':'rebounds','line':4,'yes_odds':110,'book':'A'}
        out=build([p],[l],'2026-12-26','x',datetime.now(timezone.utc))
        self.assertEqual(out['quotes'][key(1,2,'rebounds',3.5,'OVER')]['odds'],110)


if __name__=='__main__':unittest.main()
