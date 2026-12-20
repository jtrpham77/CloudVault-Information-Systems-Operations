import json
import os
from urllib.parse import quote

import boto3
import pymysql

PREFIX = os.environ.get("PARAM_PREFIX", "/cloudvault")
HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "content-type",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}

_cfg = {}


def settings():
    if not _cfg:
        ssm = boto3.client("ssm")
        token = None
        while True:
            args = {"Path": PREFIX, "Recursive": True, "WithDecryption": True}
            if token:
                args["NextToken"] = token
            resp = ssm.get_parameters_by_path(**args)
            for p in resp["Parameters"]:
                _cfg[p["Name"].rsplit("/", 1)[1]] = p["Value"]
            token = resp.get("NextToken")
            if not token:
                break
    return _cfg


def connect():
    c = settings()
    return pymysql.connect(
        host=c["DB_HOST"],
        user=c["DB_USER"],
        password=c["DB_PASSWORD"],
        database=c["DB_NAME"],
        connect_timeout=5,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


def lambda_handler(event, context):
    cfg = settings()
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT file_key, owner, filename, size_bytes, content_type, uploaded_at "
                "FROM files WHERE status = 'REGISTERED' ORDER BY uploaded_at DESC"
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    items = []
    for r in rows:
        items.append(
            {
                "file_key": r["file_key"],
                "owner": r["owner"],
                "filename": r["filename"],
                "size_bytes": int(r["size_bytes"]),
                "content_type": r["content_type"],
                "uploaded_at": str(r["uploaded_at"]),
                "download_url": "https://%s.s3.amazonaws.com/%s"
                % (cfg["UPLOAD_BUCKET"], quote(r["file_key"])),
            }
        )
    return {"statusCode": 200, "headers": HEADERS, "body": json.dumps(items)}
