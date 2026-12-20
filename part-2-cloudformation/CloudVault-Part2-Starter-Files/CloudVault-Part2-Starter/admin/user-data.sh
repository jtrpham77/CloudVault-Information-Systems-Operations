#!/bin/bash
# CloudVault admin server. Paste this whole file into EC2 User data.
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3-boto3 python3-pymysql python3-cryptography
mkdir -p /opt/cloudvault
cat > /opt/cloudvault/app.py << 'PYEOF'
import html
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

import boto3
import pymysql

PREFIX = os.environ.get("PARAM_PREFIX", "/cloudvault")


def settings():
    ssm = boto3.client("ssm", region_name=os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))
    out = {}
    token = None
    while True:
        args = {"Path": PREFIX, "Recursive": True, "WithDecryption": True}
        if token:
            args["NextToken"] = token
        resp = ssm.get_parameters_by_path(**args)
        for p in resp["Parameters"]:
            out[p["Name"].rsplit("/", 1)[1]] = p["Value"]
        token = resp.get("NextToken")
        if not token:
            return out


def query_all():
    c = settings()
    conn = pymysql.connect(
        host=c["DB_HOST"], user=c["DB_USER"], password=c["DB_PASSWORD"],
        database=c["DB_NAME"], connect_timeout=5, cursorclass=pymysql.cursors.DictCursor,
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n, COALESCE(SUM(size_bytes),0) AS b FROM files WHERE status='REGISTERED'")
            totals = cur.fetchone()
            cur.execute("SELECT COUNT(*) AS n FROM files WHERE status='REJECTED'")
            rejected = cur.fetchone()["n"]
            cur.execute("SELECT id, owner, filename, size_bytes, status, uploaded_at FROM files ORDER BY id DESC LIMIT 50")
            rows = cur.fetchall()
    finally:
        conn.close()
    return totals, rejected, rows


def page():
    try:
        totals, rejected, rows = query_all()
    except Exception as exc:
        return "<h1>CloudVault admin</h1><p>Database error: %s</p>" % html.escape(str(exc))
    body = "".join(
        "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
        % tuple(html.escape(str(r[k])) for k in ("id", "owner", "filename", "size_bytes", "status", "uploaded_at"))
        for r in rows
    )
    return (
        "<html><head><title>CloudVault admin</title></head>"
        "<body style='font-family:Arial,sans-serif;margin:30px'>"
        "<h1>CloudVault admin</h1>"
        "<p>Registered files: %s<br>Total size: %s bytes<br>Rejected uploads: %s</p>"
        "<table border='1' cellpadding='5' style='border-collapse:collapse'>"
        "<tr><th>ID</th><th>Owner</th><th>File</th><th>Bytes</th><th>Status</th><th>Time (UTC)</th></tr>"
        "%s</table></body></html>"
        % (totals["n"], totals["b"], rejected, body)
    )


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        data = page().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 80), Handler).serve_forever()
PYEOF
cat > /etc/systemd/system/cloudvault-admin.service << 'SVCEOF'
[Unit]
Description=CloudVault admin page
After=network-online.target

[Service]
Environment=AWS_DEFAULT_REGION=us-east-1
Environment=PARAM_PREFIX=/cloudvault
ExecStart=/usr/bin/python3 /opt/cloudvault/app.py
Restart=always

[Install]
WantedBy=multi-user.target
SVCEOF
systemctl daemon-reload
systemctl enable --now cloudvault-admin
