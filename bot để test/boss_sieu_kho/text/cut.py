from collections import deque


def reroute(bot):
    cells = sorted(bot.floor)
    ids = {p:2*i for i,p in enumerate(cells)}
    source = 2*len(cells)
    sink = source+1
    graph = [[] for _ in range(sink+1)]
    def link(u,v,c):
        a = [v,c,None]
        b = [u,0,a]
        a[2] = b
        graph[u].append(a)
        graph[v].append(b)

    inf = 1000000
    for x,y in cells:
        p = x,y
        i = ids[p]
        neighbors = [(x+1,y),(x-1,y),(x,y+1),(x,y-1)]
        if p in bot.own:
            continue
        if p in bot.inner:
            safe = min(max(abs(x-a),abs(y-b)) for a,b in bot.foes)
            link(source,i, (130 if p in bot.castles else 62) if safe>=3 else 4)
        risk = sum(q in bot.foes for q in neighbors)
        cost = 100 if p in bot.plan else 121
        cost += 360*risk + 700*(p in bot.enemy) + 900*(p in bot.foes)
        if p in bot.castles or p not in bot.accessible:
            cost = inf
        link(i,i+1,cost)
        for q in neighbors:
            if q not in ids:
                link(i+1,sink,inf)
                break
            link(i+1,ids[q],inf)

    def push(u,amount):
        if u==sink:
            return amount
        while ptr[u]<len(graph[u]):
            edge = graph[u][ptr[u]]
            v,cap,back = edge
            if cap and level[v]==level[u]+1:
                f = push(v,min(amount,cap))
                if f:
                    edge[1] -= f
                    back[1] += f
                    return f
            ptr[u] += 1
        return 0

    while True:
        level = [-1]*len(graph)
        level[source] = 0
        queue = deque([source])
        while queue:
            u = queue.popleft()
            for v,cap,_ in graph[u]:
                if cap and level[v]<0:
                    level[v] = level[u]+1
                    queue.append(v)
        if level[sink]<0:
            break
        ptr = [0]*len(graph)
        while push(source,inf):
            pass
    result = {p for p,i in ids.items() if p not in bot.own and level[i]>=0 and level[i+1]<0}
    # Bỏ các tham chiếu vòng sau mỗi lần tìm đường cắt.
    for row in graph:
        for edge in row:
            edge[2] = None
    return result
