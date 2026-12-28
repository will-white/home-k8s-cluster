#!/usr/bin/env python3
"""Alertmanager webhook receiver. Spools each notification to /work for forward.sh.

Alertmanager POSTs {"alerts": [{"status", "labels", "annotations"}...]}. This keeps only the
fields Hermes' receiver accepts; that script sanitises them again (it is the trust boundary).
Spooling to disk and forwarding from a second container keeps the SSH key out of the process
that parses network input, and survives Hermes being briefly down (forward.sh retries).
"""
import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

SPOOL = "/work"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_GET(self):    # probes
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 1 << 20)))
            out = []
            for a in body.get("alerts", [])[:100]:
                lab, ann = a.get("labels", {}), a.get("annotations", {})
                out.append({"alertname": lab.get("alertname", ""), "severity": lab.get("severity", ""),
                            "status": a.get("status", ""), "summary": ann.get("summary", ""),
                            "instance": lab.get("instance", ""), "node": lab.get("node", ""),
                            "namespace": lab.get("namespace", ""), "pod": lab.get("pod", "")})
            name = f"{SPOOL}/{time.time_ns()}.json"
            with open(name + ".tmp", "w", encoding="utf-8") as fh:
                json.dump({"alerts": out}, fh)
            os.replace(name + ".tmp", name)
            self.send_response(200)
        except (ValueError, TypeError, OSError):
            self.send_response(400)
        self.end_headers()


HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
