"""One-use local form. No request or credential logging."""

import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

page = """<!doctype html><html lang=vi><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>VietMarket Map · Tra địa chỉ</title>
<style>body{margin:0;background:#eef5f6;font:16px/1.55 system-ui;color:#15313e}main{background:white;max-width:500px;padding:36px;margin:7vh auto;border-radius:20px;box-shadow:0 5px 25px #15313e10}b{color:#006757}h1{font-size:25px;line-height:1.3}label{display:block;font-weight:640;margin-top:18px}input,button{font:inherit;padding:11px 14px;border:1px solid #b4c7cd;border-radius:9px;width:100%;box-sizing:border-box;margin-top:5px}button{margin-top:24px;background:#006757;color:white;font-weight:650;cursor:pointer}small{color:#385361}section{display:flex;gap:20px}section label{width:50%}</style>
<main><b>VIETMARKET MAP · HÀ NỘI</b><h1>Tra tọa độ doanh nghiệp</h1>%s</main></html>"""
form = """<p>Có %d địa chỉ đang chờ tra. Chương trình có thể tra thêm địa chỉ mới trong lúc thu thập, tới giới hạn bên dưới.</p>
<form action="/run" method="post" autocomplete="off"><input type=hidden name=nonce value="%s">
<label>API Key WeMap<input type=password required name=credential autofocus autocomplete=off maxlength=512></label>
<section><label>Số lượt tối đa<input type=number name=limit value=5 min=1 max=99999 required></label>
<label>Nghỉ mỗi lượt (giây)<input type=number name=delay value=2 min=1 max=999 required></label></section>
<p><small>Chọn số lượt phù hợp với hạn mức, chi phí và quyền lưu kết quả của gói. Khóa chỉ ở trong bộ nhớ khi chạy. Địa chỉ và khóa chỉ gửi đi qua HTTPS tới apis.wemap.asia. Kết quả lưu trên máy của bạn.</small></p>
<button type=submit>Bắt đầu tra cứu</button></form>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, msg, status=200):
        output = page.replace("%s", msg).encode("utf8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(output)))
        self.end_headers()
        self.wfile.write(output)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host or self.path != "/":
            self.reply("Đường dẫn không hợp lệ.", 404)
            return
        self.reply(form % (self.server.count, self.server.nonce))

    def do_POST(self):
        if (
            self.path != "/run"
            or self.headers.get("Host") != self.server.host
            or self.headers.get("Origin") != "http://" + self.server.host
            or self.headers.get_content_type() != "application/x-www-form-urlencoded"
        ):
            self.reply("Vui lòng dùng địa chỉ cục bộ.", 403)
            return
        try:
            nbytes = int(self.headers.get("Content-Length", 0))
            if not 0 < nbytes < 4096:
                raise ValueError
            values = parse_qs(self.rfile.read(nbytes).decode(), strict_parsing=True, max_num_fields=4)
            if not secrets.compare_digest(values["nonce"][0], self.server.nonce):
                raise ValueError
            n = int(values["limit"][0])
            delay = int(values["delay"][0])
            secret = values["credential"][0].strip()
            if not (
                1 <= n <= 99999
                and 1 <= delay <= 999
                and secret
                and secret.isascii()
                and secret.isprintable()
                and " " not in secret
            ):
                raise ValueError
        except (ValueError, TypeError, KeyError, IndexError):
            self.reply("Hãy mở lại trang và kiểm tra khóa, số lượt và thời gian nghỉ.", 400)
            return
        self.server.selection = (secret, n, delay)
        self.reply(
            f"<p>Đã nhận yêu cầu tối đa {n} lượt. Bạn có thể đóng trang này. Không cần lưu khóa trong trình duyệt.</p>"
        )


class Local(HTTPServer):
    def handle_error(self, *args):
        pass

    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(8)
        return sock, addr


def prompt(total, timeout=1200):
    with Local(("127.0.0.1", 0), Handler) as server:
        server.timeout = 1
        server.selection = None
        server.count = total
        server.nonce = secrets.token_urlsafe(32)
        server.host = "127.0.0.1:" + str(server.server_port)
        deadline = time.monotonic() + timeout
        print("Mở trên máy này http://" + server.host + "/", flush=True)
        while not server.selection and time.monotonic() < deadline:
            server.handle_request()
        return server.selection
