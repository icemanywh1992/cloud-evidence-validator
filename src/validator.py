"""Validate CSV and JSON evidence uploaded to S3."""
import csv
import hashlib
import io
import json
import logging
import os
from pathlib import PurePosixPath
from urllib.parse import unquote_plus

MAX_BYTES = 2 * 1024 * 1024
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def inspect(key, data):
    extension = PurePosixPath(key).suffix.lower()
    result = {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    try:
        if not data:
            raise ValueError("empty_file")
        if extension not in {".json", ".csv"}:
            raise ValueError("unsupported_extension")
        decoded = data.decode("utf-8-sig")
        if extension == ".json":
            parsed = json.loads(decoded)
            if not isinstance(parsed, (dict, list)):
                raise ValueError("expected_json_object_or_array")
        else:
            rows = list(csv.reader(io.StringIO(decoded, newline=""), strict=True))
            if not rows or len(rows[0]) < 2 or any(not field.strip() for field in rows[0]):
                raise ValueError("expected_csv_header")
            if any(len(row) != len(rows[0]) for row in rows[1:]):
                raise ValueError("inconsistent_csv_columns")
    except (UnicodeError, json.JSONDecodeError, csv.Error):
        return {**result, "status": "rejected", "reason": "invalid_format"}
    except ValueError as exc:
        return {**result, "status": "rejected", "reason": str(exc)}
    return {**result, "status": "accepted"}


def process_record(record, s3, report_bucket):
    source = record["s3"]
    bucket = source["bucket"]["name"]
    obj = source["object"]
    key = unquote_plus(obj["key"])
    version = obj["versionId"]
    request = {"Bucket": bucket, "Key": key, "VersionId": version}
    size = s3.head_object(**request)["ContentLength"]
    if size > MAX_BYTES:
        result = {"status": "rejected", "reason": "size_limit", "size_bytes": size}
    else:
        stream = s3.get_object(**request)["Body"]
        try:
            result = inspect(key, stream.read(MAX_BYTES + 1))
        finally:
            stream.close()
    identity = json.dumps([bucket, key, version], separators=(",", ":"))
    report_id = hashlib.sha256(identity.encode()).hexdigest()
    report_key = f"reports/{report_id}.json"
    result.update(source_bucket=bucket, source_key=key, source_version=version)
    s3.put_object(
        Bucket=report_bucket, Key=report_key,
        Body=json.dumps(result, sort_keys=True), ContentType="application/json",
    )
    logger.info("report=%s status=%s", report_key, result["status"])
    return result


def handler(event, context):
    import boto3

    s3 = boto3.client("s3")
    for record in event.get("Records", []):
        process_record(record, s3, os.environ["REPORT_BUCKET"])
