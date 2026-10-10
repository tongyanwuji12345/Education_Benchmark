from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from pathlib import Path

site = Path(__file__).resolve().parent / "site"
handler = partial(SimpleHTTPRequestHandler, directory=str(site))
server = ThreadingHTTPServer(("127.0.0.1", 8000), handler)
print("练习网站已启动：http://127.0.0.1:8000", flush=True)
print("保持窗口运行；停止时按 Ctrl+C。", flush=True)
try:
    server.serve_forever()
except KeyboardInterrupt:
    print("网站已停止")
finally:
    server.server_close()
