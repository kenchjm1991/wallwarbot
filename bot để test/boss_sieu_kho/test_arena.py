import unittest
from arena import Match, make_board, perspective, play, update_territory
from model import BUILD, MOVE, STAY, DESTROY


def order(t,d):
    return dict(type=t, dir=d)


class ArenaTests(unittest.TestCase):
    def setUp(self):
        self.b = make_board(1,11,2)
        for key in ("structures","masons"):
            self.b[key] = [[0]*11 for _ in range(11)]
        self.m = self.b["masons"]
        self.w = self.b["walls"]
        self.m[4][3], self.m[4][5] = 1,2
        self.m[3][3], self.m[3][5] = -1,-2

    def test_ally_enemy(self):
        self.m[4][4],self.m[4][5] = 2,0
        play(self.b,1,[order(BUILD,4),order(STAY,0)])
        self.assertEqual(self.w[4][4],1)
        play(self.b,1,[order(BUILD,2),order(STAY,0)])
        self.assertEqual(self.w[3][3],0)

    def test_replace(self):
        self.w[4][4] = 2
        play(self.b,1,[order(BUILD,4),order(DESTROY,8)])
        self.assertEqual(self.w[4][4],1)

    def test_collision(self):
        play(self.b,1,[order(MOVE,4),order(MOVE,8)])
        self.assertEqual(self.m[4][3:6],[1,0,2])

    def test_open(self):
        self.w[4][5]=self.w[5][4]=self.w[6][5]=self.w[5][6]=1
        update_territory(self.b)
        self.assertEqual(self.b["territories"][5][5],1)
        self.w[4][5]=0
        update_territory(self.b)
        self.assertEqual(self.b["territories"][5][5],1)
        self.w[5][5]=2
        update_territory(self.b)
        self.assertEqual(self.b["territories"][5][5],0)
        self.assertEqual(perspective(perspective(self.b,2),2),self.b)

    def test_both_sides(self):
        for first in (False,True):
            m = Match(first=first, turns=60)
            for _ in range(60):
                m.step()
            self.assertEqual(m.turn,60)
            self.assertTrue(min(m.result())>0)


if __name__ == "__main__":
    unittest.main()
