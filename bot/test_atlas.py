"""Kiểm thử Atlas trên bàn giả và các sân thi đã tải."""
import unittest
from copy import deepcopy
from unittest.mock import patch

from atlas.player import Atlas
from atlas.core import LABELS
from atlas.profiles import PROFILES, original, identify, rotate, real_orders, read_book
from model import BUILD, CASTLE, DIRS, MOVE, POND, my_masons
from runner import choose_orders
from test_strategy import GAME, make_board


def board(name, side=1):
    b = deepcopy(original(name))
    if side==2:
        b["masons"] = [[-v for v in row] for row in b["masons"]]
    for key in ("walls","territories"):
        b[key] = [[0]*b["width"] for _ in range(b["height"])]
    return b


class AtlasTests(unittest.TestCase):
    def test_all_36_spawns_and_book(self):
        keys = set()
        for family in "ABC":
            for size in (11,13,15,17,21,25):
                name = family+str(size)
                for side in (1,2):
                    b = board(name,side)
                    key,q = identify(b)
                    keys.add(key)
                    self.assertEqual(key,name+(("_out" if side==1 else "_in") if family=="A" else ""))
                    rotated = rotate(b,q)
                    self.assertEqual([list(r) for r in rotated["structures"]],b["structures"])
                    if family!="A":
                        self.assertEqual(set(my_masons(rotated)),set(my_masons(board(name))))
        self.assertEqual(keys,set(PROFILES))
        data = read_book()
        self.assertEqual(len(data),48)
        for key in keys:
            for tag in ("/first","/second"):
                row = data[key+tag]
                self.assertEqual(sorted(r["plan"] for r in row["ranking"]),list(range(len(LABELS))))
                self.assertTrue(all(len(r["margins"])==len(row["models"]) for r in row["ranking"]))

    def test_inverse_all_directions(self):
        for turns in (0,1,2):
            for d,(x,y) in enumerate(DIRS):
                u,v = x,y
                for _ in range(turns):
                    u,v = -v,u
                result = real_orders([(MOVE,DIRS.index((u,v)))],turns)
                self.assertEqual(result[0]["dir"],d)

    def test_safe_moves_and_no_mutation(self):
        for name,side in (("A11",1),("A11",2),("B15",2),("C11",2)):
            b = board(name,side)
            before = deepcopy(b)
            bot = Atlas(b)
            orders = bot.decide(dict(GAME,turn=0),b)
            self.assertEqual(len(orders),len(my_masons(b)))
            self.assertEqual(before,b)
            for (x,y),a in zip(my_masons(b),orders):
                dx,dy = DIRS[a["dir"]]
                u,v = x+dx,y+dy
                self.assertTrue(0<=u<b["width"] and 0<=v<b["height"])
                if a["type"]==MOVE:
                    self.assertEqual(b["masons"][v][u],0)
                    self.assertNotEqual(b["structures"][v][u],POND)
                if a["type"]==BUILD:
                    self.assertGreaterEqual(b["masons"][v][u],0)
                    self.assertNotEqual(b["structures"][v][u],CASTLE)

    def test_preview_idempotence_switch_and_isolation(self):
        b = board("A11")
        g = dict(info=dict(GAME,board=deepcopy(b)),board=b,turn=0)
        first = choose_orders(g,"atlas",False)
        bot = g["atlas"]
        first[0]["dir"] = 99
        self.assertNotEqual(choose_orders(g,"atlas",False)[0]["dir"],99)
        state = bot.after,bot.forecast,bot.errors.copy(),bot.turn,bot.summary
        g["turn"] = 1
        choose_orders(g,"atlas",True)
        self.assertEqual(state,(bot.after,bot.forecast,bot.errors,bot.turn,bot.summary))
        h = dict(info=g["info"],board=b,turn=0)
        choose_orders(h,"atlas",True)
        self.assertIsNot(h["atlas"],bot)
        choose_orders(g,"basic",False)
        self.assertNotIn("atlas",g)

    def test_unknown_map_no_book(self):
        b = make_board([(2,3),(3,4)])
        b["masons"][8][8] = -1
        with patch("atlas.player.read_book",return_value={}):
            bot = Atlas(b)
        self.assertEqual(bot.key,"other")
        self.assertTrue(bot.ranking(True))
        self.assertEqual(len(bot.decide(dict(GAME,turn=58),b)),2)

    def test_finish_castle_in_last_move(self):
        b = make_board([(4,3)])
        b["masons"][8][8] = -1
        b["structures"][4][5] = CASTLE
        for x,y in ((4,4),(6,4),(5,5)):
            b["walls"][y][x] = 1
        bot = Atlas(b)
        self.assertEqual(bot.decide(dict(GAME,turn=58,turns=59),b),[dict(type=BUILD,dir=4)])

    def test_build_on_ally_but_not_foe(self):
        b = make_board([(4,3),(5,3)])
        b["masons"][8][8] = -1
        b["structures"][4][5] = CASTLE
        for x,y in ((4,4),(6,4),(5,5)):
            b["walls"][y][x] = 1
        g = dict(GAME,turn=58,turns=59)
        self.assertEqual(Atlas(b).decide(g,b)[0],dict(type=BUILD,dir=4))
        b["masons"][8][8],b["masons"][3][5] = 2,-1
        self.assertNotEqual(Atlas(b).decide(g,b)[0],dict(type=BUILD,dir=4))

    def test_web_deadline_still_returns_orders(self):
        b = board("A11")
        bot = Atlas(b)
        with patch("atlas.player.monotonic",side_effect=[0]+[1]*100):
            orders = bot.decide(dict(GAME,turnSeconds=1),b)
        self.assertEqual(len(orders),b["mason"])
