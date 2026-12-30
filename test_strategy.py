"""Thử bot trên sân giả, không gọi mạng. Chạy python -m unittest -v test_strategy."""

import unittest
from copy import deepcopy
from unittest.mock import Mock

from model import BUILD, CASTLE, DESTROY, MOVE, POND, STAY, my_masons
from rules import valid_actions
from runner import Bot
from strategy import decide, neighbor, reachable_positions


def make_board(positions, width=11, height=11):
    """Tạo sân trống, đặt thợ ta theo thứ tự trong danh sách (x, y)."""
    board = {"width": width, "height": height, "mason": len(positions)}
    for key in ("structures", "walls", "territories", "masons"):
        board[key] = [[0] * width for _ in range(height)]
    for number, (x, y) in enumerate(positions, 1):
        board["masons"][y][x] = number
    return board


GAME = {"id": 7, "first": True, "turns": 60,
        "bonus": {"wall": 10, "territory": 30, "castle": 100}}


class BotTests(unittest.TestCase):
    def test_build_under_ally_but_never_move_onto_mason(self):
        board = make_board([(3, 5), (4, 5)])
        board["structures"][5][5] = CASTLE
        board["masons"][5][2] = -1
        acts = valid_actions(board, 3, 5)
        self.assertIn({"type": BUILD, "dir": 4}, acts)
        self.assertNotIn({"type": BUILD, "dir": 8}, acts)
        for direction in (4, 8):
            self.assertNotIn({"type": MOVE, "dir": direction}, acts)
        self.assertEqual(decide(GAME, board)[0], {"type": BUILD, "dir": 4})

    def test_pond_and_castle(self):
        board = make_board([(4, 4)])
        board["structures"][3][4] = POND
        board["structures"][5][4] = CASTLE
        acts = valid_actions(board, 4, 4)
        self.assertIn({"type": BUILD, "dir": 2}, acts)
        self.assertNotIn({"type": MOVE, "dir": 2}, acts)
        self.assertNotIn({"type": BUILD, "dir": 6}, acts)
        self.assertIn({"type": MOVE, "dir": 6}, acts)

    def test_bfs_avoids_pond_and_reserved_first_step(self):
        board = make_board([(2, 4)])
        board["structures"][4][3] = POND
        # Hai đường ngắn nhất đi qua (3,3) hoặc (3,5). Thợ khác đã chọn (3,3).
        paths = reachable_positions(board, (2, 4), {(3, 3)})
        route = next((steps, first) for pos, steps, first, _ in paths if pos == (4, 4))
        self.assertEqual(route, (2, 5))

    def test_complete_castle_ring(self):
        # Chỉ mô phỏng MOVE và BUILD của một thợ tới lúc khép vòng.
        board = make_board([(1, 5)])
        board["structures"][5][5] = CASTLE
        for _ in range(10):
            start = my_masons(board)[0]
            action = decide(GAME, board)[0]
            self.assertIn(action, valid_actions(board, *start))
            x, y = neighbor(start, action["dir"])
            if action["type"] == MOVE:
                board["masons"][start[1]][start[0]] = 0
                board["masons"][y][x] = 1
            else:
                self.assertEqual(action["type"], BUILD)
                board["walls"][y][x] = 1
            if all(board["walls"][sy][sx] == 1 for sx, sy in [(4, 5), (6, 5), (5, 4), (5, 6)]):
                return
        self.fail("Chưa khép vòng quanh lâu đài sau 10 lần hành động")

    def test_destroy_then_build(self):
        board = make_board([(3, 5)])
        board["structures"][5][5] = CASTLE
        board["walls"][5][4] = 2
        for x, y in [(6, 5), (5, 4), (5, 6)]:
            board["walls"][y][x] = 1
        self.assertEqual(decide(GAME, board)[0], {"type": DESTROY, "dir": 4})
        board["walls"][5][4] = 0
        self.assertEqual(decide(GAME, board)[0], {"type": BUILD, "dir": 4})

    def test_two_masons_do_not_build_same_wall(self):
        board = make_board([(5, 5), (3, 5)])
        board["structures"][5][5] = CASTLE
        for x, y in [(6, 5), (5, 4), (5, 6)]:
            board["walls"][y][x] = 1
        first, second = decide(GAME, board)
        self.assertEqual(first, {"type": BUILD, "dir": 8})
        self.assertNotEqual(second, {"type": BUILD, "dir": 4})

    def test_stay_when_blocked(self):
        board = make_board([(0, 0)])
        for x, y in [(1, 0), (0, 1), (1, 1)]:
            board["structures"][y][x] = POND
            board["walls"][y][x] = 1
        self.assertEqual(decide(GAME, board), [{"type": STAY, "dir": 0}])

    def test_runner_with_six_masons(self):
        # Giả lập GET và POST để kiểm tra đúng định dạng gửi cho server.
        board = make_board([(9, 5), (1, 2), (5, 9), (5, 1), (2, 7), (8, 7)], 25, 15)
        board["structures"][5][5] = CASTLE
        original = deepcopy(board)
        api = Mock()
        api.req.side_effect = [(200, {"turn": 0, "board": board}), (200, {})]
        Bot(api).step({"info": GAME, "posted": None})
        method, path, body = api.req.call_args.args
        self.assertEqual((method, path, body["turn"]), ("POST", "/matches/7", 1))
        self.assertEqual(board, original)
        self.assertEqual(len(body["actions"]), 6)
        moves = set()
        for start, action in zip(my_masons(board), body["actions"]):
            self.assertIn(action, valid_actions(board, *start))
            if action["type"] == MOVE:
                dest = neighbor(start, action["dir"])
                self.assertNotIn(dest, moves)
                moves.add(dest)


if __name__ == "__main__":
    unittest.main()
