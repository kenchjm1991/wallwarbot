"""Các chính sách dùng cho mô phỏng. Chỉ nhận trạng thái mà hai bên đều thấy."""
from model import BUILD, MOVE, DESTROY, STAY
from .position import pop

# Khoảng cách, phá, chặn, lấy đất, đánh cụm, lâu đài, phối hợp hai thợ.
STYLES = (
    (1.0, 1.10, .16, .35, .00, 1.00, False),
    (1.3, 1.55, .68, .75, .10, 1.15, True),
    (.70, .60, .08, .10, .60, 1.35, False),
    (1.5, .40, .00, .04, .35, .85, False),
    (.85, 1.20, .30, .60, .25, 1.85, True),
    (1.1, 1.80, .24, .90, .00, .65, True),
    (.90, .90, .25, .20, .12, 1.15, False),
    (1.2, .65, .07, .18, .07, 1.00, True),
)


def predict(f,s):
    """Giả thuyết đối phương ưu tiên vòng ngắn. Dừng BFS khi cận trên
    của mọi việc ở xa hơn không thể vượt được lựa chọn hiện có.
    """
    a,b,c,_,men,foes = s
    bits = f.bit
    occupied = sum(bits[p] for p in foes)
    walk = f.all & ~(f.ponds | b | occupied | sum(bits[p] for p in men))
    targets = f.build & ~a & ~(occupied & ~b)
    blocked = 0
    orders = []
    busy = a | c
    shortest = min((4-pop(rim&a)+pop(rim&b) for center,rim in f.forts if not center&busy),default=99)
    cache = {}
    bounds = []
    for start in men:
        seen = 0
        visited = {start}
        wave = [(start,0)]
        best,job,action = 0,0,(STAY,0)
        steps = 0
        while wave:
            if steps==len(bounds):
                limit = f.land/(steps+1)
                if shortest<99:
                    limit = max(limit,(f.land+f.castle)/(shortest+steps))
                bounds.append(f.wall/(steps+1)+limit)
            if best>=bounds[steps]:
                break
            following = []
            for p,first in wave:
                for q,d in f.side[p]:
                    bit = bits[q]
                    if not (bit&targets) or seen&bit:
                        continue
                    seen |= bit
                    if q not in cache:
                        gain = f.wall-(f.land if bit&c and not bit&b else 0)
                        cache[q] = gain,[(value,4-pop(rim&a)+pop(rim&b))
                                         for center,rim,value in f.rings[q] if not center&busy]
                    gain,rings = cache[q]
                    bonus = 0
                    for value,work in rings:
                        score = value/(steps+work)
                        if score>bonus:
                            bonus = score
                    value = gain/(steps+1)+bonus
                    if value>best:
                        best,job = value,bit
                        action = (MOVE,first) if steps else (DESTROY if bit&b else BUILD,d)
                for q,d in f.walk[p]:
                    if q in visited or not bits[q]&walk or (not steps and bits[q]&blocked):
                        continue
                    visited.add(q)
                    following.append((q,first or d))
            wave = following
            steps += 1
        orders.append(action)
        targets &= ~job
        if action[0]==MOVE:
            blocked |= bits[start+f.delta[action[1]]]
    return tuple(orders)


def attack(f,s,style,left,goal=0):
    """Gán việc, cập nhật phần tường dự kiến sau từng thợ và thử phối hợp."""
    distance,raid,deny,steal,cluster,royal,pair = STYLES[style]
    a,b,c,d,men,foes = s
    bits = f.bit
    occupied = sum(bits[p] for p in foes)
    walk = f.all & ~(f.ponds | b | occupied | sum(bits[p] for p in men))
    targets = f.build & ~a & ~(occupied & ~b)
    blocked = 0
    orders = [(STAY,0)]*len(men)
    free = set(range(len(men)))
    predicted = a
    # Chỉ xét vùng gần mỗi thợ khi không có công trình chung.
    max_dist = min(left-1, 3 if not goal else 9)
    for i,start in enumerate(men):
        if i not in free:
            continue
        free.remove(i)
        seen = 0
        visited = {start}
        wave = [(start,0)]
        best,job,action = 0,0,(STAY,0)
        for steps in range(max_dist+1):
            following = []
            for p,first in wave:
                for q,side in f.side[p]:
                    t = bits[q]
                    if not (targets & t) or seen&t:
                        continue
                    seen |= t
                    v = f.wall
                    if not b&t:
                        if t&c:
                            v -= f.land
                        if t&d:
                            v += f.land*steal
                    for center,rim,points in f.rings[q]:
                        if points>f.land:
                            points *= royal
                        if not center & (predicted|c):
                            need = 4-pop(rim&predicted)+pop(rim&b)
                            v += points/(need**1.4)
                        if not (center&(d|b) or t&b):
                            ready = pop(rim&b)
                            if ready>=2:
                                v += deny*points/(4-ready)
                    if cluster:
                        for core,rim in f.large[q]:
                            need = 8-pop(rim&predicted)+pop(rim&b)
                            if need<=5:
                                inside = core & ~(predicted|c)
                                v += cluster*(f.land*pop(inside)+f.castle*pop(inside&f.castles))/(need**1.5)
                    if b&t:
                        v *= raid
                    if goal&t:
                        v += 8*(f.land+f.castle+f.wall)
                    value = v/(1+distance*steps)
                    if value>best:
                        best,job = value,q
                        action = (MOVE,first) if steps else (DESTROY if b&t else BUILD,side)
                if steps<max_dist:
                    for q,side in f.walk[p]:
                        if q not in visited and bits[q]&walk and (steps or not bits[q]&blocked):
                            visited.add(q)
                            following.append((q,first or side))
            wave = following
            if not wave or (not goal and best>(f.land+f.castle)*0.52/(steps+1)):
                break
        orders[i] = action
        if not job:
            continue
        targets &= ~bits[job]
        if action[0]==MOVE:
            blocked |= bits[start+f.delta[action[1]]]
        elif action[0]==BUILD:
            predicted |= bits[job]
        elif pair and not bits[job]&occupied:
            for j in sorted(free):
                direction = next((d for q,d in f.side[men[j]] if q==job),0)
                if direction:
                    free.remove(j)
                    orders[j] = (BUILD,direction)
                    predicted |= bits[job]
                    break
    return tuple(orders)
