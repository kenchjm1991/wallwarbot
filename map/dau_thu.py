"""Chạy từ thư mục dự án bằng python -B map/dau_thu.py. Không gọi mạng."""
import json
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'bot để test' / 'boss_sieu_kho'))
from arena import Boss, perspective, play, scores, player
from strategy import decide, STYLES
from strategy_a_outer import AOuter
from atlas.player import Atlas


def duel(args):
    name, first, style = args
    board = json.loads((HERE / (name+'.json')).read_text())['board']
    for key in ('walls','territories'):
        board[key] = [[0]*board['width'] for _ in range(board['height'])]
    turns = 100
    bonus = dict(wall=10,territory=30,castle=100)
    enemy = Boss()
    controller = {"a_outer":AOuter,"atlas":Atlas}.get(style)
    agent = controller(board) if controller else None
    if style not in STYLES:
        raise ValueError("Chiến thuật không còn hỗ trợ: "+style)
    trace = []
    for t in range(turns):
        side = 1 if (t%2==0)==first else 2
        g = dict(first=t%2==0,turn=t,turns=turns,bonus=bonus)
        view = perspective(board,side)
        if side==1:
            orders = agent.decide(g,view) if agent else decide(dict(g,style=style),view)
        else:
            orders = enemy.decide(g,view)
        play(board,side,orders)
        trace.append(scores(g,board))
    stats = []
    for team in (1,2):
        tiles = [(x,y) for y,row in enumerate(board['territories']) for x,tile in enumerate(row) if tile & team]
        stats.append([sum(r.count(team) for r in board['walls']),len(tiles),sum(board['structures'][y][x]==2 for x,y in tiles)])
    return dict(map=name,first=first,style=style,stats=stats,points=trace)


if __name__=='__main__':
    maps=json.loads((HERE/'danh-sach.json').read_text())
    styles=sys.argv[1:] or ['basic']
    # Trộn kích thước sân cho các tiến trình.
    tasks=[(m['name'],f,s) for s in styles for m in sorted(maps,key=lambda x:-x['width']) for f in (True,False)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        for data in pool.map(duel,tasks):
            result=HERE/'ket-qua'/data['style']
            result.mkdir(exist_ok=True,parents=True)
            file=data['map']+('-truoc' if data['first'] else '-sau')
            (result/(file+'.json')).write_text(json.dumps(data))
            print(file,data['style'],data['points'][-1],flush=True)
