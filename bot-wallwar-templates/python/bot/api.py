"""Không cần sửa file này: gọi API của hệ thống thi đấu."""

import collections
import json
import time
import urllib.error
import urllib.request

# Server giới hạn mỗi token tối đa 5 request trong bất kỳ 5 giây nào (gửi dồn được, trung bình 1 request/giây).
MAX_REQUESTS = 5
WINDOW = 5.2  # giây (5 giây + 0,2 giây dự phòng độ trễ mạng)


class Api:
    def __init__(self, server, token):
        self.server, self.token = server.rstrip("/"), token
        self.sent = collections.deque()  # thời điểm các request gần nhất

    def available_in(self, reserve=0):
        """Thời gian chờ một request, có thể chừa suất cho lệnh sắp gửi."""
        used = len(self.sent) + reserve
        if used < MAX_REQUESTS:
            return 0.0
        return max(0.0, self.sent[used-MAX_REQUESTS] + WINDOW - time.monotonic())

    def req(self, method, path, body=None):
        """Trả về (mã HTTP, dữ liệu JSON hoặc chuỗi). Tự giãn cách và thử lại khi gặp 429."""
        for _ in range(5):
            while len(self.sent) >= MAX_REQUESTS:  # đã đủ 5 request trong cửa sổ: chờ request cũ nhất ra khỏi cửa sổ
                wait = self.available_in()
                if wait > 0:
                    time.sleep(wait)
                self.sent.popleft()
            self.sent.append(time.monotonic())
            data = json.dumps(body).encode() if body is not None else None
            r = urllib.request.Request(self.server + path, data=data, method=method, headers={
                "procon-token": self.token, "Content-Type": "application/json", "User-Agent": "bot-wallwar-template"})
            try:
                with urllib.request.urlopen(r, timeout=10) as resp:
                    raw = resp.read()
                    return resp.status, json.loads(raw) if raw else None
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    # Runner sẽ đọc lại lượt trước khi thử gửi lại lệnh.
                    if method == "POST":
                        return 429, "Too Many Requests"
                    time.sleep(1)
                    continue
                return e.code, e.read().decode(errors="replace")
            except OSError as e:
                return 0, str(e)
        return 429, "Too Many Requests"
