"""Sân tập ngoại tuyến. Đội 1 là bot của bạn, đội 2 là boss."""
from collections import Counter, deque
from copy import deepcopy
from pathlib import Path
import random
import sys

TEMPLATE = Path(__file__).resolve().parents[2] / "bot-wallwar-templates" / "python" / "bot"
sys.path.insert(0, str(TEMPLATE))
from model import BUILD, CASTLE, DESTROY, DIRS, MOVE, POND, my_masons, scores
from strategy import decide as player
from text.boss import Boss


def make_board(seed, size, count):
    rng = random.Random(seed)
    b = dict(width=size, height=size, mason=count)
    for key in ("structures", "walls", "territories", "masons"):
        b[key] = [[0]*size for _ in range(size)]
    # Đối xứng qua tâm để hai bên xuất phát trong điều kiện tương đương.
    cells = [(x,y) for y in range(size) for x in range(size) if y < size//2]
    rng.shuffle(cells)
    for i,(x,y) in enumerate(cells):
        layer = "masons" if i < count else "structures"
        v = i+1 if i < count else rng.choices([0,POND,CASTLE], [81,11,8])[0]
        b[layer][y][x] = v
        b[layer][size-1-y][size-1-x] = -v if i < count else v
    b["structures"][size//2][size//2] = CASTLE
    return b


def perspective(board, team):
    b = deepcopy(board)
    if team == 2:
        for key in ("territories", "walls"):
            b[key] = [[(0,2,1,3)[v] for v in row] for row in b[key]]
        b["masons"] = [[-v for v in row] for row in b["masons"]]
    return b


def enclosed(b, team):
    # Lan từ biên theo 4 hướng. Các ô không tới được là vùng đóng.
    w,h = b["width"], b["height"]
    inside = {(x,y) for y in range(h) for x in range(w) if b["walls"][y][x] != team}
    q = deque(p for p in inside if p[0] in (0,w-1) or p[1] in (0,h-1))
    inside.difference_update(q)
    while q:
        x,y = q.popleft()
        for p in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if p in inside:
                inside.remove(p)
                q.append(p)
    return inside


def update_territory(b):
    a,c = enclosed(b,1), enclosed(b,2)
    for y,row in enumerate(b["territories"]):
        for x,old in enumerate(row):
            closed = int((x,y) in a) + 2*int((x,y) in c)
            row[x] = closed or (0 if b["walls"][y][x] else old)


def play(b, team, actions):
    sign = 1 if team == 1 else -1
    starts = my_masons(perspective(b,team))
    if len(actions) != len(starts):
        raise ValueError("Sai số lệnh")
    orders = []
    for (x,y),a in zip(starts,actions):
        t,d = a["type"], a["dir"]
        if t not in range(4) or d not in range(9):
            raise ValueError(a)
        dx,dy = DIRS[d]
        if not d or (t != MOVE and d%2):
            continue
        if 0 <= x+dx < b["width"] and 0 <= y+dy < b["height"]:
            orders.append((t,x,y,x+dx,y+dy))
    dest = Counter((u,v) for t,x,y,u,v in orders if t == MOVE)
    m,w,s = b["masons"],b["walls"],b["structures"]
    occupied = {(x,y) for y,row in enumerate(m) for x,k in enumerate(row) if k}
    for phase in (DESTROY,BUILD,MOVE):
        for t,x,y,u,v in orders:
            if t != phase:
                continue
            if t == DESTROY:
                w[v][u] = 0
            elif t == BUILD and not w[v][u] and s[v][u] != CASTLE and m[v][u]*sign >= 0:
                w[v][u] = team
            elif (t == MOVE and dest[u,v] == 1 and (u,v) not in occupied
                  and s[v][u] != POND and w[v][u] != 3-team):
                m[v][u],m[y][x] = m[y][x],0
    update_territory(b)


class Match:
    def __init__(self, seed=1, size=15, count=4, turns=80, first=True, bonus=None):
        self.board = make_board(seed,size,count)
        self.info = dict(id=seed,turns=turns,first=first,opponent="Boss siêu khó",
                         bonus=bonus or dict(wall=10,territory=30,castle=100))
        self.boss = Boss()
        self.turn = 0

    def step(self):
        if self.turn >= self.info["turns"]:
            return
        team = 1 if (self.turn%2 == 0) == self.info["first"] else 2
        game = dict(self.info, first=team == (1 if self.info["first"] else 2),
                    turn=self.turn, opponent="Bot Python" if team == 2 else "Boss siêu khó")
        decide = player if team == 1 else self.boss.decide
        play(self.board,team,decide(game,perspective(self.board,team)))
        self.turn += 1

    def result(self):
        return scores(self.info,self.board)
