"""Kiểm tra lịch sử điểm mà không cần mở mạng."""
import unittest
from copy import deepcopy

from score_history import record
from score_chart import tick_size
from test_strategy import GAME, make_board


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.start = make_board([(5,5)])
        self.start["masons"][8][8] = -1
        self.start["structures"][5][5] = 2
        self.game = {"info":dict(GAME,board=self.start)}
        self.end = deepcopy(self.start)
        for x,y in [(4,5),(6,5),(5,4),(5,6)]:
            self.end["walls"][y][x] = 1
        self.end["territories"][5][5] = 1
        self.logs = [dict(turn=i,actions=[dict(type=2,dir=d,succeeded=bool(d))])
                     for i,d in enumerate([2,0,4,0,6,0,8],1)]

    def test_late_join(self):
        record(self.game,dict(turn=7,board=self.end,logs=self.logs[::-1]))
        pts = self.game["points"]
        self.assertEqual(sorted(pts),list(range(8)))
        self.assertEqual(pts[6],(30,0))
        self.assertEqual(pts[7],(170,0))

    def test_incomplete_and_inconsistent_logs(self):
        for logs in ([],self.logs[1:],self.logs):
            game = self.game.copy()
            record(game,dict(turn=7,board=self.start,logs=logs))
            self.assertEqual(game["points"],{0:(0,0),7:(0,0)})

    def test_duplicate_and_scale(self):
        data = dict(turn=7,board=self.end)
        record(self.game,data)
        before = self.game["points"]
        record(self.game,data)
        self.assertIs(self.game["points"],before)
        self.assertGreaterEqual(tick_size(2660)*4,2660)
