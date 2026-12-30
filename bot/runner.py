"""Chơi các ván trên một luồng. Không ngủ riêng để chờ gửi lệnh của một ván."""
import threading
import time
from typing import NamedTuple, Optional

from strategy import STYLES, decide
from score_history import record


class Settings(NamedTuple):
    delay: Optional[float] = None  # None = tự động, số giây tính từ khi thấy lượt
    early: bool = True
    style: str = "basic"


class Pending(NamedTuple):
    target: int
    early: bool
    observed: float
    latest: float
    actions: list
    style: str = "basic"


def delay_limit(info):
    """Chừa tối thiểu một giây để truyền lệnh."""
    return max(0, info.get("turnSeconds", 0) - 1)


def send_time(pending, settings):
    # Khi đối phương đang đi, bản dự phòng được gửi sớm nhất có thể.
    delay = 0 if pending.early else settings.delay or 0
    return min(pending.observed + delay, pending.latest)


class Bot(threading.Thread):
    def __init__(self, api, only=None):
        super().__init__(daemon=True)
        self.api, self.only = api, only
        self.games = {}
        self.on_finish = None
        self.settings = {}  # GUI thay nguyên bộ cấu hình theo ID, không gọi API
        self.msg = "Đang kết nối…"

    def config(self, g):
        return self.settings.get(g["info"]["id"], Settings())

    def refresh(self):
        code, data = self.api.req("GET", "/matches")
        if code != 200:
            self.msg = f"Không lấy được danh sách ván (HTTP {code})"
            return
        for info in data["matches"]:
            if self.only is None or info["id"] == self.only:
                self.games.setdefault(info["id"], dict(
                    info=info, board=info["board"], turn=0, status="Chờ", posted=None,
                    done=False, log="", pending=None, poll=0))
        self.msg = f"Đã kết nối   •   {len(self.games)} ván"

    def run(self):
        next_list = 0
        while True:
            now = time.monotonic()
            active = [g for g in self.games.values() if not g["done"]]
            waiting = [g for g in active if g.get("pending")]
            due = min(waiting, key=lambda g: send_time(g["pending"], self.config(g)), default=None)
            g = None
            try:
                # Ưu tiên POST trước GET. Khi đang đợi, giữ một suất request
                # và tránh bắt đầu GET ngay sát giờ gửi.
                if due and send_time(due["pending"], self.config(due)) <= now:
                    if not self.api.available_in():
                        g = due
                        self.flush(g)
                        continue
                elif not due or send_time(due["pending"], self.config(due))-now > 0.4:
                    if self.api.available_in(reserve=1 if due else 0):
                        time.sleep(0.05)
                        continue
                    ready = [item for item in active if not item.get("pending") and item["poll"] <= now]
                    if now >= next_list:
                        next_list = now + (15 if active else 3)
                        self.refresh()
                        continue
                    if ready:
                        g = min(ready, key=lambda item:item["poll"])
                        self.step(g, scheduled=True)
                        continue
            except Exception as exc:
                if g is None:
                    self.msg = f"Lỗi kết nối: {exc!r}"
                else:
                    g.update(log=f"Lỗi: {exc!r}", pending=None, poll=now+1)
            time.sleep(0.05)

    def step(self, g, scheduled=False):
        info = g["info"]
        began = time.monotonic()
        code, data = self.api.req("GET", f"/matches/{info['id']}")
        now = time.monotonic()
        g["poll"] = now + 1.35
        if code == 403 and "TooEarly" in str(data):
            g.update(status="Chưa bắt đầu", poll=now+4)
            return
        if code != 200:
            g["status"] = f"Lỗi kết nối ({code})"
            return

        board, t, turns = data["board"], data["turn"], info["turns"]
        record(g, data)
        previous = g.get("checked")
        if previous is None or g.get("turn") != t:
            # Lần GET trước vẫn còn ở lượt cũ. Dùng mốc đó để ước tính
            # hạn sớm nhất. Nếu mới vào giữa ván thì không biết giờ bắt đầu.
            seconds = info.get("turnSeconds", 0)
            guard = max(1.0, 2*(now-began), 2*g.get("rtt", 0))
            latest = previous + seconds - guard if previous is not None else now
            g.update(pending=None, observed=now, latest=max(now, latest))
        g.update(board=board, turn=t, checked=began)
        if t >= turns:
            g.update(done=True, status="Kết thúc", pending=None)
            if self.on_finish:
                try:
                    if self.on_finish(info,data):
                        self.msg = f"Đã lưu ván #{info['id']}"
                except Exception as exc:
                    self.msg = f"Lưu ván #{info['id']} thất bại ({type(exc).__name__})"
            return

        cur = t + 1
        mine = (cur % 2 == 1) == info["first"]
        target = cur if mine else cur+1
        g["status"] = "Lượt của bạn" if mine else "Lượt đối thủ"
        cfg = self.config(g)
        unchanged = g["posted"] == t and g.get("posted_style") == cfg.style
        if target > turns or unchanged or (not mine and not cfg.early):
            return
        if not g.get("pending"):
            actions = decide(dict(info, style=cfg.style), board)
            g["pending"] = Pending(target, not mine, g["observed"], g["latest"], actions, cfg.style)
        if not scheduled:
            self.flush(g)

    def flush(self, g):
        p = g["pending"]
        config = self.config(g)
        if g.get("done") or (p.early and not config.early):
            g["pending"] = None
            return
        now = time.monotonic()
        if now < send_time(p, config):
            return
        # Đổi chiến thuật trong lúc chờ không làm đặt lại đồng hồ.
        if p.style != config.style:
            actions = decide(dict(g["info"], style=config.style), g["board"])
            p = p._replace(actions=actions, style=config.style)
            g["pending"] = p
            if self.config(g) != config:
                return
            now = time.monotonic()
        # Trong lúc chờ API, lượt có thể đã qua. Đọc lại trước khi gửi.
        seconds = g["info"].get("turnSeconds", 0)
        if seconds and now-p.observed >= seconds:
            g.update(pending=None, poll=0, observed=now, latest=now)
            return
        g.update(pending=None, sending=p.target)
        try:
            code, _ = self.api.req("POST", f"/matches/{g['info']['id']}",
                                   {"turn":p.target, "actions":p.actions})
        finally:
            g["sending"] = None
        end = time.monotonic()
        kind = "Gửi trước" if p.early else "Gửi"
        result = "OK" if code == 200 else f"Lỗi {code}"
        message = f"{kind} lượt {p.target} · {STYLES[p.style]} · {result}"
        entry = (time.strftime("%H:%M:%S"), message, code)
        g.update(log=message, http=code, rtt=end-now, elapsed=end-p.observed,
                 history=(entry,)+g.get("history", ())[:5])
        if code in (0,429) or code >= 500:
            # Chỉ thử lại sau khi xác nhận bàn mới nhất.
            g.update(poll=end+1, observed=end, latest=end)
        else:
            g.update(posted=g["turn"], posted_style=p.style)
