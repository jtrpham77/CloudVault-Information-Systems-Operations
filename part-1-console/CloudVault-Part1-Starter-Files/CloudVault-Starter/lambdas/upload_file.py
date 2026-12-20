import base64
import json
import os
import re
from datetime import datetime, timezone

import boto3
import pymysql

PREFIX = os.environ.get("PARAM_PREFIX", "/cloudvault")
ALLOWED = {".pdf", ".png", ".jpg", ".jpeg", ".txt", ".csv"}
MAX_BYTES = 3 * 1024 * 1024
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
        autocommit=True,
    )


def reply(code, body):
    return {"statusCode": code, "headers": HEADERS, "body": json.dumps(body)}


def clean(text):
    return re.sub(r"[^A-Za-z0-9._-]", "_", text.strip())[:100]


def save_row(owner, key, filename, size, ctype, status, now):
    conn = connect()
    try:
        with conn.cursor() as cur:
            if status == "REGISTERED":
                cur.execute(
                    "DELETE FROM files WHERE file_key = %s AND status = 'REGISTERED'",
                    (key,),
                )
            cur.execute(
                "INSERT INTO files (file_key, owner, filename, size_bytes, content_type, status, uploaded_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (key, owner, filename, size, ctype, status, now),
            )
    finally:
        conn.close()


def lambda_handler(event, context):
    try:
        body = json.loads(event.get("body") or "{}")
        owner = clean(body.get("owner", ""))
        filename = clean(body.get("filename", ""))
        data = body.get("data", "")
        ctype = body.get("content_type") or "application/octet-stream"
    except (ValueError, AttributeError):
        return reply(400, {"error": "Request body must be JSON."})

    if not owner or not filename or not data:
        return reply(400, {"error": "owner, filename and data are required."})

    cfg = settings()
    sns = boto3.client("sns")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    key = "%s/%s" % (owner, filename)
    ext = os.path.splitext(filename)[1].lower()

    if ext not in ALLOWED:
        print("REJECTED %s extension=%s" % (key, ext or "none"))
        save_row(owner, key, filename, 0, ctype, "REJECTED", now)
        sns.publish(
            TopicArn=cfg["TOPIC_ARN"],
            Subject="CloudVault: upload rejected",
            Message="File %s from %s was rejected (extension %s)." % (filename, owner, ext or "none"),
        )
        return reply(400, {"error": "File type %s is not allowed." % (ext or "none")})

    try:
        raw = base64.b64decode(data)
    except ValueError:
        return reply(400, {"error": "data is not valid base64."})
    if len(raw) > MAX_BYTES:
        return reply(413, {"error": "File is larger than 3 MB."})

    boto3.client("s3").put_object(
        Bucket=cfg["UPLOAD_BUCKET"], Key=key, Body=raw, ContentType=ctype
    )
    save_row(owner, key, filename, len(raw), ctype, "REGISTERED", now)
    sns.publish(
        TopicArn=cfg["TOPIC_ARN"],
        Subject="CloudVault: file registered",
        Message="File %s from %s was registered (%d bytes)." % (filename, owner, len(raw)),
    )
    print("REGISTERED %s size=%d" % (key, len(raw)))
    return reply(200, {"message": "File registered.", "file_key": key})
