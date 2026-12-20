import os
from datetime import datetime, timedelta, timezone

import boto3
import pymysql

PREFIX = os.environ.get("PARAM_PREFIX", "/cloudvault")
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


def lambda_handler(event, context):
    cfg = settings()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM files WHERE status = 'REGISTERED'"
            )
            files, total = cur.fetchone()
            cur.execute(
                "SELECT COUNT(*) FROM files WHERE status = 'REJECTED' AND uploaded_at >= %s",
                (cutoff,),
            )
            rejected = cur.fetchone()[0]
    finally:
        conn.close()

    result = {"files": int(files), "bytes": int(total), "rejected_24h": int(rejected)}
    boto3.client("sns").publish(
        TopicArn=cfg["TOPIC_ARN"],
        Subject="CloudVault daily report",
        Message="Registered files: %d\nTotal size: %d bytes\nRejected uploads in the last 24 hours: %d"
        % (result["files"], result["bytes"], result["rejected_24h"]),
    )
    print("Daily report sent: %s" % result)
    return result
