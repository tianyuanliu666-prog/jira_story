import json
import time 
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ready_at = time.monotonic() + 8

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/api/health":
            self.send_error(404)
            return 

        ready = time.monotonic() >= ready_at
        body = json.dumps({"status":"ok" if ready else "starting"}).encode()
        self.send_response(200 if ready else 503)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0",5000),Handler).serve_forever()

