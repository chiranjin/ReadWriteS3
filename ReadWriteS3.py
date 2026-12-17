"""Read/write helpers for the eikon-clinical01 S3 bucket.

Credentials come from the standard boto3 chain (~/.aws/credentials, env vars,
or a role); nothing secret lives in this file.

CLI:
    python ReadWriteS3.py put payment_data_export.csv
    python ReadWriteS3.py get payment_data_export.csv [local_path]
    python ReadWriteS3.py ls
"""
import os
import sys

import boto3
from botocore.exceptions import ClientError

BUCKET_NAME = "eikon-clinical01"
S3_FOLDER_LOC = "Audit Extract"  # key prefix ("folder") inside the bucket
S3_REGION = "us-west-2"
DEFAULT_FILE = "payment_data_export.csv"


_client_cache = None


def _client():
    """One shared client, so connections are reused instead of re-created per call."""
    global _client_cache
    if _client_cache is None:
        _client_cache = boto3.Session(region_name=S3_REGION).client("s3")
    return _client_cache


def close():
    """Close the shared client's connection pool. Safe to call more than once."""
    global _client_cache
    if _client_cache is not None:
        _client_cache.close()
        _client_cache = None


def _key(name, folder=S3_FOLDER_LOC):
    """Build an S3 key, e.g. 'Audit Extract/payment_data_export.csv'."""
    return f"{folder.strip('/')}/{name}" if folder else name


def upload_file(local_path=DEFAULT_FILE, key=None, bucket=BUCKET_NAME):
    key = key or _key(os.path.basename(local_path))
    _client().upload_file(local_path, bucket, key)
    return key


def download_file(name=DEFAULT_FILE, local_path=None, bucket=BUCKET_NAME):
    local_path = local_path or name
    _client().download_file(bucket, _key(name), local_path)
    return local_path


def read_bytes(name, bucket=BUCKET_NAME):
    body = _client().get_object(Bucket=bucket, Key=_key(name))["Body"]
    try:
        return body.read()
    finally:
        body.close()


def read_text(name, encoding="utf-8", bucket=BUCKET_NAME):
    return read_bytes(name, bucket).decode(encoding)


def write_bytes(name, data, bucket=BUCKET_NAME):
    if isinstance(data, str):
        data = data.encode("utf-8")
    _client().put_object(Bucket=bucket, Key=_key(name), Body=data)
    return _key(name)


def delete_file(name, bucket=BUCKET_NAME):
    """Delete one object inside S3_FOLDER_LOC. Irreversible unless versioning is on."""
    if not name or name.endswith("/") or ".." in name:
        raise ValueError(f"Refusing to delete {name!r}")
    _client().delete_object(Bucket=bucket, Key=_key(name))
    return _key(name)


def list_keys(prefix=S3_FOLDER_LOC, bucket=BUCKET_NAME):
    prefix = prefix.strip("/") + "/" if prefix else ""
    pages = _client().get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix)
    return [o["Key"] for p in pages for o in p.get("Contents", [])]


def main(argv):
    if not argv or argv[0] not in {"put", "get", "ls"}:
        print(__doc__)
        return 2
    cmd, args = argv[0], argv[1:]
    try:
        if cmd == "put":
            print("uploaded s3://%s/%s" % (BUCKET_NAME, upload_file(*(args[:1] or [DEFAULT_FILE]))))
        elif cmd == "get":
            print("saved", download_file(*(args[:2] or [DEFAULT_FILE])))
        else:
            print("\n".join(list_keys()))
        return 0
    except (ClientError, OSError) as err:
        print(f"S3 error: {err}", file=sys.stderr)
        return 1
    finally:
        close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
