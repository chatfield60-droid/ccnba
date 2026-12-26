import unittest
from fetch_betstamp_lines import normalize


class TrackedQuotesTests(unittest.TestCase):
    def test_captures_posted_book_even_when_another_book_is_best(self):
        games=[{'game_id':1,'away':'AAA','home':'BBB'}]
        players=[{'player_id':2,'player':'Test Player','team':'AAA'}]
        fixtures=[{'id':10,'away_abbr':'AAA','home_abbr':'BBB','date':'2026-12-26T23:00:00Z'}]
        reference=[{'id':20,'full_name':'Test Player','team_abbr':'AAA'}]
        def m(provider,side,odds):
            return {'fixture_id':10,'odd_provider_id':provider,'is_live':False,'is_otb':False,'i_hidden':False,
                    'period':'FT','odds':odds,'player_id':20,'side_type':side,'number':4.5,
                    'bet_type':'Player Prop','prop_name':'Rebounds','updated_at':'2026-12-26T20:00:00Z','is_alt':False}
        markets=[m(1,'Over',1.91),m(1,'Under',1.8),m(2,'Over',1.91),m(2,'Under',2.1)]
        captured=[];targets={(1,2,'rebounds',4.5,'UNDER','book a')}
        rows=list(normalize('2026-12-26',games,players,fixtures,reference,markets,{'1':'Book A','2':'Book B'},targets,captured))
        self.assertEqual(rows[0]['under_book'],'Book B')
        self.assertEqual(captured,[{'game_id':1,'player_id':2,'stat':'rebounds','line':4.5,'pick':'UNDER','book':'Book A','odds':-125,'book_updated_at':'2026-12-26T20:00:00Z'}])

    def test_milestone_captures_equivalent_over(self):
        games=[{'game_id':1,'away':'AAA','home':'BBB'}];players=[{'player_id':2,'player':'Test Player','team':'AAA'}]
        fixtures=[{'id':10,'away_abbr':'AAA','home_abbr':'BBB','date':'2026-12-26T23:00:00Z'}];ref=[{'id':20,'full_name':'Test Player','team_abbr':'AAA'}]
        market={'fixture_id':10,'odd_provider_id':1,'period':'FT','odds':1.8,'player_id':20,'side_type':'Over','number':3.5,'bet_type':'Player Prop','prop_name':'Rebounds','updated_at':'2026-12-26T20:00:00Z','is_alt':True}
        captured=[];list(normalize('2026-12-26',games,players,fixtures,ref,[market],{'1':'Book A'},{(1,2,'rebounds',4.0,'YES','book a')},captured))
        self.assertEqual(captured[0]['line'],4);self.assertEqual(captured[0]['pick'],'YES')

if __name__ == '__main__': unittest.main()
