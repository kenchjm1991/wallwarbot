"""Bộ điều phối tìm kiếm của boss. Không nhận lệnh hoặc mã nguồn của đội kia."""
from typing import NamedTuple
from model import BUILD, MOVE, DESTROY, STAY
from .position import Field, pop
from .tactics import attack, predict, STYLES
from .zones import District


class Step(NamedTuple):
    state: tuple
    orders: tuple
    style: int


def alternatives(f,s,orders):
    """Thử thay một thợ mà không làm mất hiệu lực lệnh của thợ khác."""
    occupied = set(s.foes) | set(s.men)
    work = set()
    moves = set()
    for p,(kind,d) in zip(s.men,orders):
        if kind:
            (moves if kind==MOVE else work).add(p+f.delta[d])
    for i,p in enumerate(s.men):
        kind,d = orders[i]
        if kind in (DESTROY,BUILD) and sum(
            t in (DESTROY,BUILD) and start+f.delta[direction]==p+f.delta[d]
            for start,(t,direction) in zip(s.men,orders)
        )>1:
            continue
        options = [(STAY,0)]
        for q,side in f.side[p]:
            if q in work:
                continue
            if f.bit[q]&s.enemy:
                options.append((DESTROY,side))
            elif q not in s.foes and f.bit[q]&f.build and not f.bit[q]&s.walls:
                options.append((BUILD,side))
        for q,side in f.walk[p]:
            if q not in occupied and q not in moves and not f.bit[q]&(f.ponds|s.enemy):
                options.append((MOVE,side))
        for candidate in options:
            if candidate!=orders[i]:
                yield orders[:i]+(candidate,)+orders[i+1:]


class Boss:
    def __init__(self):
        self.field = None
        self.line = []
        self.goal = 0
        self.round = 0
        self.value = None
        self.last_board = None
        self.forecast = None
        self.errors = {-1:0, 1:0, 2:0, 3:0, 5:0, 7:0}
        self.model = -1

    def observe(self, start):
        """So sai số dự báo với biến động thật. Quên dần dữ liệu cũ khi
        người chơi đổi lối đánh. Không truy cập bot, seed hay lệnh đối thủ.
        """
        if self.last_board is None:
            return
        if start == self.forecast and self.model == -1:
            self.errors[-1] *= .7
            return
        f = self.field
        for model,old in self.errors.items():
            if model == self.model:
                guess = self.forecast
            else:
                moves = (predict(f,self.last_board) if model == -1 else
                         attack(f,self.last_board,model,self.remaining))
                guess = f.apply(self.last_board,moves)
            misses = pop(guess.walls ^ start.walls) + pop(guess.enemy ^ start.enemy)
            misses += sum(x!=y for x,y in zip(guess.foes,start.foes))
            self.errors[model] = .7*old + misses
        self.model = min(self.errors,key=self.errors.get)

    def decide(self, game, board):
        if self.field is None:
            self.field = Field(board, game["bonus"])
        f = self.field
        start = f.read(board)
        self.observe(start)
        turns = game["turns"]-game.get("turn",0)
        left = (turns+1)//2
        unexpected = self.forecast is not None and start != self.forecast
        if len(start.men)>=3 and (not self.round or (unexpected and self.round%10==0 and left>=12)):
            self.goal = District().choose(game,board,f)
        # Đối phương có thể chơi khác dự đoán. Không phát lại lệnh cũ
        # nếu bàn, thứ tự thợ hoặc quyền sở hữu đã thay đổi.
        if not self.line or self.line[0].state != start:
            self.line = []
            self.value = None
        if not self.goal & ~start.walls or self.round>left+5:
            self.goal = 0
        memo = {}

        def reply(after,remaining):
            if after not in memo:
                moves = (predict(f,after) if self.model == -1 else
                         attack(f,after,self.model,remaining))
                memo[after] = f.apply(after,moves)
            return memo[after]

        def try_line(style,goal=0,initial=None):
            state = start
            path = []
            for step in range(horizon):
                orders = initial if step==0 and initial else attack(f,state,style,left-step,goal & ~state.walls)
                path.append(Step(state,orders,style))
                state = f.apply(state,orders)
                if 2*step+1 == turns:
                    result = -f.margin(state)
                    break
                state = reply(state,(turns-2*step)//2)
            else:
                result = f.margin(state)
            if self.value is None or result>self.value:
                self.line,self.value = path,result

        # Các nhánh phải kết thúc cùng một lượt để so chênh lệch công bằng.
        fresh = not self.line
        horizon = min(left,10 if unexpected else 32) if fresh else len(self.line)
        if fresh:
            for style in (0,1,2,4):
                try_line(style)
            if self.goal:
                try_line(7,self.goal)
        else:
            candidate = (self.round*3+2)%len(STYLES)
            try_line(candidate)
        if horizon<=8:
            for style in (3,5,6,7):
                try_line(style)
        if horizon<=3:
            # Tối ưu trực tiếp điểm cuối ván, kể cả lượt đáp trả nếu đi trước.
            for _ in range(2 if horizon==1 else 1):
                head = self.line[0]
                for variation in alternatives(f,start,head.orders):
                    try_line(head.style,initial=variation)
        self.round += 1
        orders = self.line.pop(0).orders
        self.last_board = f.apply(start,orders)
        self.remaining = turns//2
        self.forecast = reply(self.last_board,self.remaining) if self.remaining else None
        return [dict(type=t,dir=d) for t,d in orders]
