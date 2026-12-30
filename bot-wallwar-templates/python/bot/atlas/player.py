"""Atlas 24. Một đối tượng cho mỗi phe mỗi ván."""
from copy import copy
from time import monotonic
from typing import NamedTuple

from .profiles import GENERIC, PROFILES, identify, read_book, real_orders, rotate
from .core import LABELS, Plans, alternatives, pop, reply
from .commander import command


class Line(NamedTuple):
    score: float
    plan: int
    orders: tuple
    after: tuple
    forecast: tuple


def name(key):
    return key.replace("_out"," ngoài").replace("_in"," trong").replace("other","Sân khác")


class Atlas:
    def __init__(self, initial):
        self.key,self.rotation = identify(initial)
        self.profile = PROFILES.get(self.key,GENERIC)
        self.book = read_book()
        self.plans = None
        self.turn = None
        self.after = None
        self.forecast = None
        self.errors = {i:0 for i in range(-1,8)}
        self.model = -1
        self.last = 0
        self.roles = ()
        self.summary = name(self.key)+" · Sẵn sàng"

    def observe(self, s, remaining):
        # f.apply đổi góc nhìn sau mỗi lượt. after là bàn dưới góc nhìn đối thủ.
        errors = {}
        f = self.plans.f
        for i,old in self.errors.items():
            guess = f.apply(self.after,reply(f,self.after,i,remaining))
            misses = pop(guess.walls^s.walls)+pop(guess.enemy^s.enemy)
            misses += sum(a!=b for a,b in zip(guess.foes,s.foes))
            errors[i] = .68*old+misses
        self.errors = errors
        self.model = min(errors,key=errors.get)

    def ranking(self,first):
        key = self.key+("/first" if first else "/second")
        try:
            rows = self.book[key]["ranking"]
            result = [row["plan"] for row in rows if row["plan"] in range(len(LABELS))]
            if result:
                return result
        except (KeyError,TypeError):
            pass
        return [8,self.profile.policy,0]

    def decide(self,game,board,preview=False):
        if preview:
            # Các trường thay đổi trong _choose đều gán mới. Bảng điểm lỗi
            # và kế hoạch của lượt thật không bị bản gửi trước ghi đè.
            return copy(self)._choose(game,board,True)
        return self._choose(game,board,False)

    def _choose(self,game,board,preview):
        start = monotonic()
        turn = game.get("turn",0)
        if self.turn==turn:
            return [a.copy() for a in self.orders]
        remaining = game["turns"]-turn
        if remaining<=0:
            return []
        left = (remaining+1)//2
        seconds = game.get("turnSeconds")
        # Ngưỡng mềm cho luồng web dùng chung giữa các ván. Offline xét đủ nhánh.
        budget = min(.42,max(.04,seconds*.15)) if seconds else float("inf")
        stop = start+(.065 if preview else budget)
        view = rotate(board,self.rotation)
        if self.plans is None:
            self.plans = Plans(view,game["bonus"],self.profile)
        plans = self.plans
        f = plans.f
        s = f.read(view)
        linked = self.turn==turn-2 and self.after is not None
        broken = 0
        if linked and not preview:
            self.observe(s,remaining//2+1)
            broken = self.after.enemy & ~s.walls
        elif not linked:
            self.model = -1
            self.errors = dict.fromkeys(self.errors,0)
        age = turn//2
        opening = age<self.profile.opening
        ranking = self.ranking(game.get("first",turn%2==0))
        # Khi đọc đúng cách đánh của đối thủ, cho phép nhìn xa hơn.
        horizon = self.profile.horizon
        if linked and self.forecast==s:
            horizon += 4
        if opening:
            horizon = max(horizon,self.profile.opening-age+3)
        depth = min(left,3 if preview else horizon)
        cache = {}

        def respond(after,n,model):
            key = (after,n,model)
            if key not in cache:
                cache[key] = f.apply(after,reply(f,after,model,n))
            return cache[key]

        def evaluate(plan,first=None,limit=depth,model=self.model):
            state = s
            for i in range(limit):
                if i and monotonic()>=stop:
                    return None
                moves = first if i==0 and first is not None else plans.moves(state,plan,left-i,age+i)
                after = f.apply(state,moves)
                if i==0:
                    head,own = moves,after
                    forecast = None
                if 2*i+1==remaining:
                    score = -f.margin(after)
                    break
                state = respond(after,remaining//2-i,model)
                if i==0:
                    forecast = state
            else:
                score = f.margin(state)
            return Line(score,plan,head,own,forecast)

        primary = ranking[0] if opening else self.profile.policy
        options = [primary]
        if linked:
            options.append(self.last)
        if opening:
            options.extend([8,*ranking[1:3]])
        else:
            options.append(5 if f.margin(s)<0 else 3)
        options.extend((0,1,2,4))
        if left<=6:
            options.extend((3,5,6,7))
        candidates = []
        for plan in dict.fromkeys(options):
            if monotonic()>=stop:
                break
            line = evaluate(plan)
            if line:
                candidates.append(line)
        if monotonic()<stop:
            coordinated,roles = command(plans,s,left,broken)
            line = evaluate(self.profile.policy,coordinated)
            if line:
                candidates.append(line)
        else:
            coordinated,roles = None,[]
        if not candidates:
            # Hết ngân sách tìm kiếm vẫn phải trả đủ lệnh cho cả đội.
            depth = 1
            candidates.append(evaluate(primary,limit=1))
        candidates.sort(key=lambda c:-c.score)
        best = candidates[0]
        # So hai nước đầu khác nhau với một kiểu đáp trả khác.
        if not preview and left>2 and monotonic()<stop:
            challenger = next((c for c in candidates if c.orders!=best.orders),None)
            if challenger:
                backup = 1 if self.model!=1 else 2
                n = min(depth,5)
                tested = []
                for c in (best,challenger):
                    expected = evaluate(c.plan,c.orders,n)
                    adverse = evaluate(c.plan,c.orders,n,backup)
                    if expected and adverse:
                        risk = self.profile.risk*max(0,expected.score-adverse.score)
                        tested.append((c.score-risk,c))
                if len(tested)==2:
                    best = max(tested,key=lambda v:v[0])[1]
        # Tàn cuộc: thử sửa từng lệnh, giữ các lệnh khác và tính đến đúng lượt cuối.
        if left<=3 and not preview:
            for _ in range(2 if left==1 else 1):
                for moves in alternatives(f,s,best.orders):
                    if monotonic()>=stop:
                        break
                    line = evaluate(best.plan,moves)
                    if line and line.score>best.score:
                        best = line
        self.last,self.turn = best.plan,turn
        self.after,self.forecast = best.after,best.forecast
        self.orders = real_orders(best.orders,self.rotation)
        phase = "Tàn cuộc" if left<=3 else ("Khai cuộc" if opening else "Trung cuộc")
        self.roles = tuple(roles) if best.orders is coordinated else ()
        title = "Phối hợp" if self.roles else LABELS[best.plan]
        self.summary = f"{name(self.key)} · {phase} · {title} · nhìn {depth} lượt"
        return [a.copy() for a in self.orders]
