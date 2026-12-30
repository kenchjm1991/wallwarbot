"""Kiểm tra lịch gửi với đồng hồ giả, không cần token hay mạng."""
import unittest
from unittest.mock import Mock, patch

from api import Api, WINDOW
from runner import Bot, Settings, send_time
from gui import breakdown
from test_strategy import GAME, make_board


class TimingTests(unittest.TestCase):
    def setUp(self):
        clock = patch("runner.time.monotonic")
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.clock.return_value = 100.0
        self.api = Mock()
        self.bot = Bot(self.api)
        self.board = make_board([(2,3),(3,4)])
        self.g = dict(info=dict(GAME, turnSeconds=5), checked=99.0, turn=1,
                      observed=99.0, latest=99.0, done=False, posted=None)
        self.key = GAME["id"]

    def read(self,t):
        self.api.req.return_value = 200, dict(turn=t,board=self.board)
        self.bot.step(self.g)

    def test_switch_to_boss_while_waiting(self):
        from runner import choose_orders
        self.board["masons"][8][8:10] = [-1, -2]
        self.bot.settings[self.key] = Settings(2, False)
        self.read(2)
        self.bot.settings[self.key] = Settings(2, False, "boss")
        self.clock.return_value = 102
        self.bot.flush(self.g)
        self.assertIn("Boss", self.g["log"])
        state = self.g["boss_state"]
        self.assertEqual(self.api.req.call_args.args[2]["actions"], state[2])
        other = dict(info=dict(GAME,id=8), board=self.board, turn=2)
        choose_orders(other,"boss",False)
        self.assertIsNot(other["boss_state"][1], state[1])
        self.g["turn"] = 3
        choose_orders(self.g,"boss",True)
        self.assertIs(self.g["boss_state"], state)
        choose_orders(self.g,"basic",False)
        self.assertNotIn("boss_state",self.g)

    def test_manual_and_live_edit(self):
        self.bot.settings[self.key] = Settings(2.5,False)
        self.read(2)
        self.clock.return_value = 101.1
        self.bot.flush(self.g)
        self.assertEqual(self.api.req.call_count,1)
        self.bot.settings[self.key] = Settings(1,False)
        self.bot.flush(self.g)
        self.assertEqual(self.api.req.call_args.args[2]["turn"],3)
        self.read(2)
        self.assertEqual(self.api.req.call_count,3)

    def test_advance_and_replace(self):
        self.bot.settings[self.key] = Settings(1,True)
        self.read(1)
        self.assertEqual(self.api.req.call_args.args[2]["turn"],3)
        self.clock.return_value = 101
        self.read(2)
        self.assertEqual(self.api.req.call_count,3)
        self.clock.return_value = 102
        self.bot.flush(self.g)
        self.assertEqual(self.api.req.call_args.args[2]["turn"],3)
        self.assertEqual(len(self.g["history"]),2)

    def test_clamp_and_end(self):
        self.bot.settings[self.key] = Settings(4,False)
        self.read(2)
        self.assertEqual(send_time(self.g["pending"],self.bot.config(self.g)),103)
        self.read(GAME["turns"])
        self.assertTrue(self.g["done"])
        self.assertIsNone(self.g["pending"])
        self.assertEqual(self.api.req.call_count,2)

    def test_disable_early_and_retry(self):
        self.bot.settings[self.key] = Settings(None,False)
        self.read(1)
        self.assertEqual(self.api.req.call_count,1)
        self.api.req.side_effect = [(200,dict(turn=2,board=self.board)),(429,"limit")]
        self.bot.step(self.g)
        self.assertIsNone(self.g["posted"])
        self.api.req.side_effect = None
        self.read(2)
        self.assertEqual(self.g["posted"],2)

    def test_join_and_no_stale_post(self):
        self.g.pop("checked")
        self.bot.settings[self.key] = Settings(3,False)
        self.read(2)
        self.assertEqual(self.g["posted"],2)
        self.clock.return_value = 101
        self.read(4)
        self.clock.return_value = 107
        self.bot.flush(self.g)
        self.assertIsNone(self.g["pending"])
        self.assertEqual(self.api.req.call_count,3)

    def test_rate_limit_reservation(self):
        api = Api("https://example.invalid","")
        api.sent.extend([98,98,99,99])
        self.assertEqual(api.available_in(),0)
        self.assertAlmostEqual(api.available_in(1),WINDOW-2)
        api.sent.append(100)
        self.assertAlmostEqual(api.available_in(),WINDOW-2)

    def test_shared_castle(self):
        self.board["walls"][1][1] = 1
        self.board["structures"][2][3] = 2
        self.board["territories"][2][3] = 3
        self.assertEqual(breakdown(self.board),[(1,1,1),(0,1,1)])

    def test_switch_while_waiting(self):
        self.board["walls"][3][1] = 2
        self.bot.settings[self.key] = Settings(2,False)
        self.read(2)
        self.assertEqual(self.g["pending"].actions[0]["type"],2)
        self.bot.settings[self.key] = Settings(2,False,"attack")
        self.clock.return_value = 102
        self.bot.flush(self.g)
        sent = self.api.req.call_args.args[2]
        self.assertEqual(sent["actions"][0], {"type":3,"dir":8})
        self.assertEqual(self.g["posted_style"],"attack")

    def test_switch_after_post(self):
        self.read(2)
        self.bot.settings[self.key] = Settings(style="castle")
        self.read(2)
        self.read(2)
        self.assertEqual(self.g["posted_style"],"castle")
        self.assertEqual(self.api.req.call_count,5)  # 3 GET, 2 POST
        self.assertEqual(self.bot.config({"info":{"id":99}}).style,"basic")
