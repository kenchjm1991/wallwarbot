"""Kiểm tra bằng bộ luật của phòng tập, không dùng mạng."""
from copy import deepcopy
import unittest

from arena import Match, perspective, play
from model import BUILD, DESTROY, MOVE, STAY, CASTLE, POND, DIRS, my_masons
from text.position import Field
from text.tactics import attack, predict, STYLES
from text.boss import alternatives


class BossTests(unittest.TestCase):
    def verify_orders(self, b, orders):
        starts = my_masons(b)
        self.assertEqual(len(orders),len(starts))
        moves,builds,hits = set(),set(),set()
        for (x,y),(t,d) in zip(starts,orders):
            if t==STAY:
                self.assertEqual(d,0)
                continue
            self.assertIn(t,(MOVE,DESTROY,BUILD))
            self.assertIn(d,range(1,9) if t==MOVE else (2,4,6,8))
            dx,dy = DIRS[d]
            x,y = x+dx,y+dy
            self.assertTrue(0<=x<b["width"] and 0<=y<b["height"])
            tile = (x,y)
            if t==MOVE:
                self.assertNotIn(tile,moves)
                self.assertEqual(b["masons"][y][x],0)
                self.assertNotEqual(b["structures"][y][x],POND)
                self.assertNotEqual(b["walls"][y][x],2)
                moves.add(tile)
            elif t==DESTROY:
                self.assertNotIn(tile,hits)
                self.assertEqual(b["walls"][y][x],2)
                hits.add(tile)
            else:
                self.assertNotIn(tile,builds)
                self.assertGreaterEqual(b["masons"][y][x],0)
                self.assertNotEqual(b["structures"][y][x],CASTLE)
                builds.add(tile)
        for x,y in builds-hits:
            self.assertEqual(b["walls"][y][x],0)

    def test_simulator_matches_arena(self):
        m = Match(44,13,5)
        f = Field(m.board,m.info["bonus"])
        for i in range(64):
            team = 1+i%2
            b = perspective(m.board,team)
            s = f.read(b)
            actions = predict(f,s) if team==1 else attack(f,s,(i//2)%len(STYLES),32-i//2)
            self.verify_orders(b,actions)
            if i>=60:
                for proposal in alternatives(f,s,actions):
                    self.verify_orders(b,proposal)
            forecast = f.apply(s,actions)
            play(m.board,team,[dict(type=t,dir=d) for t,d in actions])
            self.assertEqual(forecast,f.read(perspective(m.board,3-team)))
            a,bscore = m.result()
            self.assertEqual(f.margin(forecast),bscore-a if team==1 else a-bscore)

    def test_replan_on_unexpected_action(self):
        m = Match(8,11,3,60,False)
        f = Field(m.board,m.info["bonus"])
        for turn in range(0,20,2):
            b = perspective(m.board,2)
            before = deepcopy(b)
            result = m.boss.decide(dict(m.info,turn=turn),b)
            self.assertEqual(before,b)
            self.verify_orders(b,[(a["type"],a["dir"]) for a in result])
            play(m.board,2,result)
            if turn<6:
                other = [(STAY,0)]*3
            else:
                other = attack(f,f.read(m.board),5,30-turn//2)
            play(m.board,1,[dict(type=t,dir=d) for t,d in other])
        self.assertEqual(m.boss.model,5)


if __name__ == "__main__":
    unittest.main()
