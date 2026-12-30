"""Bàn dự đoán nội bộ. Mỗi bit là một ô, hai mép có đệm chống nối nhầm hàng."""
from typing import NamedTuple
from model import DIRS, BUILD, DESTROY, MOVE, CASTLE, POND

pop = getattr(int, "bit_count", lambda n: bin(n).count("1"))


class Position(NamedTuple):
    walls: int
    enemy: int
    land: int
    theirs: int
    men: tuple
    foes: tuple


class Field:
    def __init__(self, board, bonus):
        self.wall,self.land,self.castle = (bonus[k] for k in ("wall","territory","castle"))
        w,h = board["width"],board["height"]
        s = self.stride = w+2
        self.cells = [(x,y,(y+1)*s+x+1) for y in range(h) for x in range(w)]
        self.square = {(x,y):k for x,y,k in self.cells}
        self.bit = bits = [1<<i for i in range(s*(h+2))]
        self.all = sum(bits[k] for _,_,k in self.cells)
        self.edge = sum(bits[k] for x,y,k in self.cells if x in (0,w-1) or y in (0,h-1))
        self.ponds = self.castles = 0
        self.delta = [dy*s+dx for dx,dy in DIRS]
        self.side = {}
        self.walk = {}
        self.rings = {k:[] for _,_,k in self.cells}
        self.large = {k:[] for _,_,k in self.cells}
        self.forts = []
        for x,y,k in self.cells:
            terrain = board["structures"][y][x]
            if terrain == CASTLE:
                self.castles |= bits[k]
            if terrain == POND:
                self.ponds |= bits[k]
            self.side[k] = [(k+self.delta[d],d) for d in (2,4,6,8) if bits[k+self.delta[d]] & self.all]
            self.walk[k] = [(k+off,d) for d,off in enumerate(self.delta) if d and bits[k+off] & self.all]
        self.build = self.all ^ self.castles
        for x,y,k in self.cells:
            around = self.side[k]
            if len(around)!=4:
                continue
            rim = sum(bits[q] for q,_ in around)
            if not rim & self.castles:
                value = self.land
                if self.castles & bits[k]:
                    value += self.castle
                    self.forts.append((bits[k],rim))
                for q,_ in around:
                    self.rings[q].append((bits[k],rim,value))
            if min(x,w-x-1,y,h-y-1)>=2:
                border = [k+i+j*s for i,j in ((2,0),(-2,0),(0,2),(0,-2),(1,1),(1,-1),(-1,1),(-1,-1))]
                outside = sum(bits[q] for q in border)
                if not outside & self.castles:
                    for q in border:
                        self.large[q].append((rim | bits[k],outside))

    def read(self, board):
        a = b = c = d = 0
        men,foes = {},{}
        for x,y,k in self.cells:
            bit = self.bit[k]
            wall = board["walls"][y][x]
            if wall==1:
                a |= bit
            elif wall==2:
                b |= bit
            land = board["territories"][y][x]
            if land&1:
                c |= bit
            if land&2:
                d |= bit
            m = board["masons"][y][x]
            if m>0:
                men[m] = k
            elif m<0:
                foes[-m] = k
        return Position(a,b,c,d,tuple(men[i] for i in sorted(men)),tuple(foes[i] for i in sorted(foes)))

    def closed(self, walls):
        free = self.all ^ walls
        reach = free & self.edge
        s = self.stride
        while True:
            more = reach | (free & ((reach<<1)|(reach>>1)|(reach<<s)|(reach>>s)))
            if reach == more:
                return free ^ reach
            reach = more

    def apply(self, state, orders):
        """Áp dụng các lệnh hợp lệ rồi đổi góc nhìn sang đội kia."""
        walls,enemy,land,theirs,men,foes = state
        builds = hits = 0
        positions = list(men)
        for i,(kind,d) in enumerate(orders):
            q = men[i]+self.delta[d]
            if kind==MOVE:
                positions[i] = q
            elif kind==BUILD:
                builds |= self.bit[q]
            elif kind==DESTROY:
                hits |= self.bit[q]
        if builds or hits:
            walls = (walls & ~hits) | builds
            enemy &= ~hits
            mine,other = self.closed(walls),self.closed(enemy)
            keep = ~(mine | other | walls | enemy)
            land = mine | (land & keep)
            theirs = other | (theirs & keep)
        return Position(enemy,walls,theirs,land,foes,tuple(positions))

    def margin(self, state):
        a,b,c,d,_,_ = state
        return (self.wall*(pop(a)-pop(b)) + self.land*(pop(c)-pop(d))
                + self.castle*(pop(self.castles&c)-pop(self.castles&d)))
