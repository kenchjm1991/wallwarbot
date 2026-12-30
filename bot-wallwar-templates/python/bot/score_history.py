"""Điểm thật theo từng ván, kèm phục dựng các lượt bị bỏ qua nếu có nhật ký."""
from collections import deque

from model import BUILD, CASTLE, DESTROY, DIRS, MOVE, scores


def closed(cells, edge, walls):
    """Đi từ biên theo bốn hướng, bỏ lại các ô được tường bao kín."""
    inside = cells - walls
    queue = deque(inside & edge)
    inside -= edge
    while queue:
        x, y = queue.popleft()
        for q in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if q in inside:
                inside.remove(q)
                queue.append(q)
    return inside


def replay(info, start, end, first, last, logs, frames=None):
    """Chỉ phát lại hành động thành công. Không dùng kết quả nếu bàn cuối lệch."""
    entries = {entry["turn"]: entry["actions"] for entry in logs}
    w, h = start["width"], start["height"]
    cells = {(x,y) for y in range(h) for x in range(w)}
    edge = {(x,y) for x,y in cells if x in (0,w-1) or y in (0,h-1)}
    castles = {(x,y) for x,y in cells if start["structures"][y][x] == CASTLE}

    def state(board):
        men = {board["masons"][y][x]:(x,y) for x,y in cells if board["masons"][y][x]}
        walls = [{(x,y) for x,y in cells if board["walls"][y][x]==i}
                 if board.get("walls") else set() for i in (1,2)]
        land = [{(x,y) for x,y in cells if board["territories"][y][x] & i}
                if board.get("territories") else set() for i in (1,2)]
        return men, walls, land

    men, walls, land = state(start)
    bonus = info["bonus"]
    result = {}
    for turn in range(first+1,last+1):
        team = 0 if (turn%2 == 1) == info["first"] else 1
        orders = []
        for number, action in enumerate(entries[turn],1):
            if not action["succeeded"]:
                continue
            key = number if team==0 else -number
            x,y = men[key]
            dx,dy = DIRS[action["dir"]]
            orders.append((action["type"],key,(x+dx,y+dy)))
        for kind,_,p in orders:
            if kind == DESTROY:
                for side in walls:
                    side.discard(p)
        for kind,key,p in orders:
            if kind == BUILD:
                walls[team].add(p)
            elif kind == MOVE:
                men[key] = p
        if any(kind in (BUILD,DESTROY) for kind,_,_ in orders):
            enclosed = [closed(cells,edge,side) for side in walls]
            keep = cells - walls[0] - walls[1] - enclosed[0] - enclosed[1]
            land = [enclosed[i] | (keep & land[i]) for i in (0,1)]
        result[turn] = tuple(len(walls[i])*bonus["wall"] + len(land[i])*bonus["territory"]
                             + len(land[i] & castles)*bonus["castle"] for i in (0,1))
        if frames is not None:
            board = dict(start)
            for key in ("masons","walls","territories"):
                board[key] = [[0]*w for _ in range(h)]
            for number,(x,y) in men.items():
                board["masons"][y][x] = number
            for i in (0,1):
                for x,y in walls[i]:
                    board["walls"][y][x] = i+1
                for x,y in land[i]:
                    board["territories"][y][x] |= i+1
            frames.append(board)
    return result if end is None or (men,walls,land) == state(end) else {}


def record(game, data):
    """Gọi trước khi runner thay bàn cũ. Xuất bản bản sao để GUI đọc an toàn."""
    info, board, turn = game["info"], data["board"], data["turn"]
    history = game.get("points", {})
    if turn in history:
        return
    points = history.copy()
    previous = game["turn"] if history else 0
    start = game.get("board") if history else info.get("board")
    if start and not history:
        points[0] = tuple(scores(info,start))
    if start and turn > previous+1 and data.get("logs"):
        try:
            points.update(replay(info,start,board,previous,turn,data["logs"]))
        except (KeyError,IndexError,TypeError):
            # Nhật ký thiếu hoặc khác định dạng không được làm gián đoạn gửi lệnh.
            pass
    points[turn] = tuple(scores(info,board))
    game["points"] = points
