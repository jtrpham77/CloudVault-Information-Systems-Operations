import json
import os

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


CREATE_SQL = """
CREATE TABLE IF NOT EXISTS files (
    id INT AUTO_INCREMENT PRIMARY KEY,
    file_key VARCHAR(512) NOT NULL,
    owner VARCHAR(100) NOT NULL,
    filename VARCHAR(255) NOT NULL,
    size_bytes BIGINT NOT NULL,
    content_type VARCHAR(100),
    status VARCHAR(20) NOT NULL,
    uploaded_at DATETIME NOT NULL
)
"""


def lambda_handler(event, context):
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            cur.execute("SELECT COUNT(*) FROM files")
            rows = cur.fetchone()[0]
    finally:
        conn.close()
    print("Table files is ready. Rows: %s" % rows)
    return {"table": "files", "rows": rows}
