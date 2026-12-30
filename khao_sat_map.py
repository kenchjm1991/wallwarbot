"""Đo 18 sân WallWar trên server bằng client hiện có, chạy độc lập với bot."""
import sys, time, subprocess, json
from pathlib import Path
from datetime import datetime
root = Path(__file__).resolve().parent
sys.path.insert(0,str(root/'bot-wallwar-templates'/'python'/'bot'))
from main import SERVER,TOKEN,Api,Bot
from model import scores
api=Api(SERVER,TOKEN)
out=root/'Ghi-chu-18-map.md'
state=root/'.wallwar-ketqua.json'
db=json.loads(state.read_text(encoding='utf8')) if state.exists() else {}
maps=[]
def get(path):
    for _ in range(6):
        code,data=api.req('GET',path)
        if code in (200,403):return data
        if code==401:raise RuntimeError('401')
        time.sleep(10)
    raise RuntimeError('GET '+path)

def matches():
    return get('/matches')['matches']

def same(m,g):
    b=g['board']
    return (g['opponent']=='bot (easy)' and b['width']==m['width'] and b['height']==m['height'] and
            b['mason']==m['mason'] and [sum(r.count(i) for r in b['structures']) for i in (1,2)]==[m['ponds'],m['castles']])

def suggestion(m):
    density=m['ponds']/(m['width']*m['height'])
    if density>=.21:return 'Thử Lâu đài. Kiểm tra lối tiếp cận qua ao trước khi dồn quân.'
    if m['castles']>=25:return 'Thử Bắt cá lớn ở cụm gần thợ, đổi sang Lâu đài nếu không khép được vòng.'
    if m['mason']<=3:return 'Ưu tiên Lâu đài. Kèm người chỉ còn một thợ xây.'
    return 'Mở bằng Cơ bản. Chỉ thử Hủy diệt khi có tường địch ít được bảo vệ.'

def report(status):
    print(datetime.now().strftime('%H:%M:%S'),status,flush=True)
    state.write_text(json.dumps(db,ensure_ascii=False),encoding='utf8')
    lines=['# WallWar · Ghi chú 18 sân', '',f'**{sum(len(v)==2 for v in db.values())}/18 sân đủ hai ván** · {datetime.now():%d/%m/%Y %H:%M} · {status}',
    '', 'Đấu tự do trên server với bot easy. Điểm ghi theo thứ tự mình / đối thủ. Dấu — là chưa có kết quả cuối. A13 dùng cặp ván đã mở trước khi khảo sát, có lỗi 429 khi hai tiến trình cùng gửi trong ván 194.',
    '', '## Kết quả và cách đánh nên thử','',
    '| Sân | Thợ | Thành | Ao | Đi trước | Đi sau | Tổng chênh lệch | Gợi ý theo địa hình, chưa kiểm chứng |',
    '|---|---:|---:|---:|---|---|---:|---|']
    for m in maps:
        r=db.get(m['name'],{})
        vals=[r.get(str(i),{}).get('score','—') for i in (1,0)]
        delta=sum(v['diff'] for v in r.values())
        lines.append('| '+' | '.join(map(str,[m['name'],m['mason'],m['castles'],m['ponds'],*vals,f'{delta:+}' if len(r)==2 else '—',suggestion(m)]))+' |')
    lines+=['','## Việc cần kiểm tra trước khi thi','',
    '- Chỉ mở một bot dùng token đội. Nếu có lỗi 429, kiểm tra các tiến trình đang gửi cùng lúc.',
    '- So cả hai ván đi trước và đi sau. Bot easy chỉ là mốc tập, chưa đủ để dự đoán kết quả thi.',
    '- Ưu tiên xem lại các sân thua, số lượt cả đội đứng yên cao hoặc ít lâu đài được giữ. Đứng yên có thể do chiến thuật hoặc thiếu lệnh, nhật ký không đủ phân biệt.',
    '- Không đổi chiến thuật tự động trong đợt đo. Kết quả phụ thuộc cấu hình cửa sổ bot đang chạy.',
    '', '## Nhật ký ván đã kết thúc','']
    for name,results in db.items():
        for r in results.values():lines.append('- **'+name+'** '+r['note'])
    out.write_text('\n'.join(lines)+'\n',encoding='utf8')

def save(m,g,data):
    b=data['board']
    a,z=scores(g,b)
    logs=[l['actions'] for l in data['logs'] if (l['turn']%2==1)==g['first']]
    idle=sum(all(not x['type'] for x in row) for row in logs)
    fail=sum(1 for row in logs for x in row if x['type'] and not x['succeeded'])
    castles=sum(v==2 and bool(b['territories'][y][x]&1) for y,row in enumerate(b['structures']) for x,v in enumerate(row))
    note=f"#{g['id']} · {g['turns']} lượt × {g['turnSeconds']} giây · {a}/{z} điểm · giữ {castles}/{m['castles']} lâu đài · đứng yên {idle}/{len(logs)} lượt · {fail} lệnh thất bại."
    db.setdefault(m['name'],{})[str(int(g['first']))]=dict(score=f'{a} / {z}',diff=a-z,note=note)
    report('Đã ghi ván '+str(g['id']))

def watch(m,gs):
    for g in gs:
        if str(int(g['first'])) in db.get(m['name'],{}): continue
        last=-1
        while True:
            data=get('/matches/'+str(g['id']))
            if not isinstance(data,dict):
                time.sleep(10);continue
            t=data['turn']
            if t>=g['turns']:
                save(m,g,data);break
            if t!=last:
                report(f"{m['name']} · ván #{g['id']} · đã xong {t}/{g['turns']} lượt")
                last=t
            time.sleep(min(50,max(5,(g['turns']-t)*g['turnSeconds']-4)))

def run():
    global maps
    maps=get('/api/team/maps')['maps']
    assert len(maps)==18
    report('Đang kiểm tra các ván của đội')
    for m in sorted(maps,key=lambda x:x['name']!='A13'):
        if len(db.get(m['name'],{}))==2:continue
        gs=matches()
        pair=[g for g in gs if same(m,g)]
        if len(pair)!=2:
            check = "if (Get-Process -Name python,pythonw -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -eq 'WallWar  •  Điều khiển bot Python' }) {exit 0} else {exit 1}"
            if subprocess.run(['powershell.exe','-NoProfile','-Command',check], creationflags=subprocess.CREATE_NO_WINDOW).returncode:
                report('Tạm dừng vì cửa sổ bot đã đóng');return
            report('Chuẩn bị '+m['name'])
            code,d=api.req('POST','/api/team/freeplay',dict(mapId=m['id'],botLevel='easy',startDelaySec=30))
            print('HTTP',code,list(d) if isinstance(d,dict) else str(d)[:120],flush=True)
            if code not in (200,201):raise RuntimeError('freeplay '+str(code))
            for _ in range(12):
                time.sleep(5)
                pair=[g for g in matches() if same(m,g)]
                if len(pair)==2:break
        if len(pair)!=2:raise RuntimeError('Thiếu ván '+m['name'])
        watch(m,sorted(pair,key=lambda g:g['id']))
    report('Hoàn tất')
if __name__ == '__main__':
    try:run()
    except Exception as e:
        if maps: report('Tạm dừng · '+str(e)[:90])
        raise
