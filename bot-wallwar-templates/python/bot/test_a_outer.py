"""Kiểm tra A ngoài bằng các map thi đã tải, không kết nối server."""
from copy import deepcopy
import json
import unittest

from model import DIRS, MOVE, POND, my_masons
from rules import valid_actions
from runner import choose_orders
from strategy import decide
from strategy_a_outer import AOuter, Field, MAPS


GAME = dict(turns=100, turn=0, bonus=dict(wall=10,territory=30,castle=100))


def board(name="A11"):
    b = json.loads((MAPS/(name+".json")).read_bytes())["board"]
    for key in ("walls","territories"):
        b[key] = [[0]*b["width"] for _ in range(b["height"])]
    return b


def move(b, mason, x, y):
    for row in b["masons"]:
        if mason in row:
            row[row.index(mason)] = 0
    assert not b["masons"][y][x] and b["structures"][y][x]!=1
    b["masons"][y][x] = mason


class OuterTests(unittest.TestCase):
    def test_opening_on_all_maps(self):
        for w in (11,13,15,17,21,25):
            with self.subTest(width=w):
                b = board(f"A{w}")
                original = deepcopy(b)
                bot = AOuter(b)
                self.assertTrue(bot.active)
                orders = bot.decide(GAME,b)
                self.assertFalse(bot.alerts)
                self.assertEqual(len(orders),b["mason"])
                self.assertEqual(tuple(bot.goals.values()),bot.map.homes)
                moves = set()
                for (x,y),a in zip(my_masons(b),orders):
                    self.assertIn(a,valid_actions(b,x,y))
                    if a["type"]==MOVE:
                        dx,dy = DIRS[a["dir"]]
                        self.assertNotIn((x+dx,y+dy),moves)
                        moves.add((x+dx,y+dy))
                self.assertEqual(b,original)

    def test_initial_side_not_turn_order(self):
        b = board()
        g = dict(info=dict(GAME,board=deepcopy(b),first=False),board=b,turn=9)
        move(b,1,2,2)
        choose_orders(g,"a_outer",True)
        bot = g["outer"]
        self.assertTrue(bot.active)
        self.assertIsNone(bot.turn)
        first = choose_orders(g,"a_outer",False)
        self.assertEqual(bot.turn,9)
        self.assertEqual(first,choose_orders(g,"a_outer",False))
        choose_orders(g,"basic",False)
        self.assertNotIn("outer",g)

    def test_wrong_side_and_non_a_fall_back(self):
        inside = board()
        inside["masons"] = [[-n for n in row] for row in inside["masons"]]
        for b in (inside,board("B11"),board("C11")):
            bot = AOuter(b)
            self.assertFalse(bot.active)
            self.assertEqual(bot.decide(GAME,b),decide(GAME,b))

    def test_one_guard_on_each_approach(self):
        b = board()
        m = AOuter(b).map
        move(b,-1,4,3)
        move(b,-3,6,3)
        f = Field(m,GAME,b)
        attacks,_ = f.threats(m.foes,{})
        self.assertEqual(f.assign(attacks),({0:0,1:1},set()))

    def test_route_around_water_and_interception(self):
        b = board()
        m = AOuter(b).map
        move(b,1,3,1)
        move(b,-1,4,3)
        f = Field(m,GAME,b)
        attacks,_ = f.threats(m.foes,{})
        eta,_,incoming,target = attacks[0][0]
        path = list(incoming.path(target))
        self.assertEqual(eta,2)
        self.assertTrue(all(m.cells[q]!=POND for q in path))
        jobs = f.defensive_jobs(0,attacks,f.routes[0])
        self.assertGreater(jobs[3+2*m.w],jobs[1+2*m.w])

    def test_do_not_start_unaffordable_raid(self):
        b = board()
        m = AOuter(b).map
        f = Field(m,dict(GAME,turn=92),b)
        near,far = m.homes[0],m.homes[-1]
        plans = {near:(near.rim,170,4,0,False), far:(far.rim,900,4,0,True)}
        self.assertEqual(f.choose_region(0,f.routes[0],plans,None,True,1),near)

    def test_nearest_reinforcement_or_counterattack(self):
        b = board()
        m = AOuter(b).map
        for i,(x,y) in enumerate([(3,2),(2,3),(1,2)],1):
            move(b,-i,x,y)
        f = Field(m,GAME,b)
        attacks,_ = f.threats(m.foes,{})
        self.assertEqual(len(attacks[0]),3)
        self.assertEqual(f.assign(attacks),({0:0},{1,2,3}))
        move(b,2,3,1)
        f = Field(m,GAME,b)
        attacks,_ = f.threats(m.foes,{})
        self.assertEqual(f.assign(attacks),({0:0,1:0},set()))

    def test_remember_destroyed_walls(self):
        b = board("A13")
        bot = AOuter(b)
        bot.decide(GAME,b)
        self.assertTrue(bot.expected)
        # Giả lập đối thủ huỷ toàn bộ thao tác xây của lượt trước.
        blocked = set(bot.expected)
        bot.decide(dict(GAME,turn=2),b)
        self.assertTrue(blocked <= bot.avoid.keys())
        self.assertFalse(blocked & bot.expected.keys())
