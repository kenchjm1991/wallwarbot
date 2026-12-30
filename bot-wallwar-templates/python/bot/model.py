"""Không cần sửa file này: hằng số và hàm tiện ích về sân (dùng chung cho mọi file)."""

STAY, MOVE, BUILD, DESTROY = 0, 1, 2, 3
# dir 0..8 -> (dx, dy): 0 không, 1 ↖, 2 ↑, 3 ↗, 4 →, 5 ↘, 6 ↓, 7 ↙, 8 ←
DIRS = [(0, 0), (-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)]
POND, CASTLE = 1, 2  # board["structures"][y][x]


def my_masons(board):
    """Vị trí (x, y) của thợ 1..n của mình."""
    pos = {}
    for y, row in enumerate(board["masons"]):
        for x, v in enumerate(row):
            if v > 0:
                pos[v] = (x, y)
    return [pos[k] for k in sorted(pos)]


def scores(game, board):
    """(điểm mình, điểm đối thủ) theo cách tính của đề."""
    b = game["bonus"]
    res = []
    for wall, bit in ((1, 1), (2, 2)):
        s = 0
        for y in range(board["height"]):
            for x in range(board["width"]):
                if board.get("walls") and board["walls"][y][x] == wall:
                    s += b["wall"]
                if board.get("territories") and board["territories"][y][x] & bit:
                    s += b["territory"] + (b["castle"] if board["structures"][y][x] == CASTLE else 0)
        res.append(s)
    return res
