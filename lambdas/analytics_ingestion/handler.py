import json
import logging
import os
from datetime import datetime, timezone
from functools import lru_cache
from urllib.parse import quote

import boto3

from shared.lambda_utils import parse_sqs_record

logger = logging.getLogger("analytics-ingestion")
logger.setLevel(logging.INFO)

DATALAKE_BUCKET = os.getenv("DATALAKE_BUCKET", "urbanmove-datalake")



def lambda_handler(event: dict,  context=None, client=None) -> dict:
    s3 = client or _get_s3_client()
    records = event.get("Records", [])
    failures = [f for r in records if (f := _try_store(r, s3))]
    _log("batch_done", total=len(records), failed=len(failures))
    return {"batchItemFailures": failures}


def _try_store(record: dict, s3) -> dict | None:
    try:
        _save_to_raw(record, s3)
    except Exception:
        return _failure_item(record)


def _failure_item(record: dict) -> dict:
    logger.exception("Error processing message %s", record.get("messageId"))
    return {"itemIdentifier": record["messageId"]}


def _save_to_raw(record: dict, s3) -> None:
    doc = _build_document(record, _safe_parse(record), datetime.now(timezone.utc))
    key = _build_key(doc)
    _put_json(s3, key, doc)
    _log_stored(key, doc)


def _safe_parse(record: dict) -> dict:
    try:
        return _as_dict(parse_sqs_record(record))
    except (ValueError, KeyError, TypeError):
        return {}


def _as_dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _event_time(data: dict, fallback: datetime) -> datetime:
    try:
        return datetime.fromisoformat(data["timestamp"].replace("Z", "+00:00")).astimezone(timezone.utc)
    except (KeyError, AttributeError, ValueError):
        return fallback


def _build_metadata(record: dict, now: datetime, parse_error: bool) -> dict:
    queue = record.get("eventSourceARN", "").split(":")[-1]
    return {"sqs_message_id": record["messageId"], "ingested_at": now.isoformat(),
            "source_queue": queue, "parse_error": parse_error}


def _build_document(record: dict, envelope: dict, now: datetime) -> dict:
    meta = _build_metadata(record, now, parse_error=not envelope)
    data = envelope or {"raw_body": record.get("body")}
    return {"metadata": meta, "data": data}


def _event_id(doc: dict) -> str:
    return doc["data"].get("event_id") or doc["metadata"]["sqs_message_id"]


def _date_prefix(when: datetime) -> str:
    return f"raw/year={when:%Y}/month={when:%m}/day={when:%d}"


def _build_key(doc: dict) -> str:
    data, meta = doc["data"], doc["metadata"]
    when = _event_time(data, datetime.fromisoformat(meta["ingested_at"]))
    event_type = _safe_path(data.get("event_type", "unknown"))
    return f"{_date_prefix(when)}/event_type={event_type}/{_safe_path(_event_id(doc))}.json"


def _safe_path(value) -> str:
    return quote(str(value), safe="-_.")


@lru_cache(maxsize=1)
def _get_s3_client():
    endpoint = os.getenv("AWS_ENDPOINT_URL")
    return boto3.client("s3", endpoint_url=endpoint) if endpoint else boto3.client("s3")


def _put_json(s3, key: str, body: dict) -> None:
    payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
    s3.put_object(Bucket=DATALAKE_BUCKET, Key=key, Body=payload, ContentType="application/json")


def _log(message: str, **fields) -> None:
    logger.info(json.dumps({"message": message, **fields}, ensure_ascii=False))


def _log_stored(key: str, doc: dict) -> None:
    data = doc["data"]
    _log("event_stored_raw", key=key, event_id=_event_id(doc),
         event_type=data.get("event_type", "unknown"), correlation_id=data.get("correlation_id"))