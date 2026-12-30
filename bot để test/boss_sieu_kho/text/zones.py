"""Tìm một vùng lớn khả thi để so với các phương án chia quân."""
from random import Random
from .cut import reroute
from model import CASTLE, DIRS, POND, my_masons

FOUR = (2,4,6,8)


def near(p,d):
    return p[0]+DIRS[d][0], p[1]+DIRS[d][1]


def dist(a,b):
    return max(abs(a[0]-b[0]),abs(a[1]-b[1]))


class District:
    def __init__(self):
        self.plan = set()
        self.inner = set()
        self.retries = 0

    def search(self, budget):
        best = 0
        goal = set()
        rng = Random(self.retries)
        self.retries += 1
        cap = min(self.w,self.h)//2
        centers = sorted(self.floor)
        rng.shuffle(centers)
        centers = [(self.w//2,self.h//2)] + centers[:60]
        wall,land,castle = self.prices
        risk = {p:sum(max(0,6-dist(p,q)) for q in self.foes) for p in self.floor}
        for cx,cy in centers:
            for r in range(1,cap+1):
                if r > min(cx,cy,self.w-1-cx,self.h-1-cy):
                    break
                if r*6 > budget+len(self.own)+6:
                    break
                for rx,cut in [(r,r),(r,max(1,r//2)),(min(cx,self.w-1-cx,r*2),max(1,r//2))]:
                    inner = {(cx+i,cy+j) for i in range(1-rx,rx) for j in range(1-r,r)
                             if abs(i)+abs(j)<rx+r-cut}
                    rim = set()
                    todo = list(inner)
                    while todo:
                        p = todo.pop()
                        for d in FOUR:
                            v = near(p,d)
                            if v in inner or v in rim:
                                continue
                            if v in self.castles:
                                inner.add(v)
                                todo.append(v)
                            else:
                                rim.add(v)
                    missing = rim-self.own
                    if not missing or not missing <= self.accessible or not rim <= self.floor:
                        continue
                    fresh = inner-self.territory-self.own
                    if not fresh:
                        continue
                    benefit = land*(len(fresh)-len(missing & self.territory))+castle*len(fresh & self.castles)
                    cost = 1.78*len(missing)+1.3*len(missing & self.enemy)
                    cost += sum(min(7,min(dist(p,q) for q in missing)) for p in self.men)*0.65
                    threat = sum(risk[p] for p in missing)
                    score = benefit/(cost+2+16*threat) * min(1, budget*0.43/(cost+1))**3
                    if score > best:
                        best, goal = score, rim
                        self.inner = inner
        return goal

    def choose(self, game, board, field):
        self.w,self.h = board["width"],board["height"]
        self.men = my_masons(board)
        self.floor = {(x,y) for y in range(self.h) for x in range(self.w)}
        def select(key,test):
            return {(x,y) for x,y in self.floor if test(board[key][y][x])}
        self.castles = select("structures",lambda v:v==CASTLE)
        self.own = select("walls",lambda v:v==1)
        self.enemy = select("walls",lambda v:v==2)
        self.foes = select("masons",lambda v:v<0)
        self.territory = select("territories",lambda v:v&1)
        ponds = select("structures",lambda v:v==POND)
        self.accessible = {near(p,d) for p in self.floor-ponds for d in FOUR}
        self.prices = wall,land,castle = [game["bonus"][k] for k in ("wall","territory","castle")]
        left = (game["turns"]-game.get("turn",0)+1)//2
        count = len(self.men)
        self.plan = self.search(left*count)
        if not self.plan:
            return 0
        route = reroute(self) or self.plan-self.own
        return sum(field.bit[field.square[p]] for p in route)
