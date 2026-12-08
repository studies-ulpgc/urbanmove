import json
import unittest
from datetime import datetime, timezone

from botocore.exceptions import ClientError
from handler import (
    DATALAKE_BUCKET,
    _build_document,
    _build_key,
    _event_time,
    lambda_handler,
)

EVENT_ID = "3f2b8c1e-5d4a-4b7e-9a1c-0d2e6f8a1b11"
EVENT_ID_2 = "7a9d4e22-1c3b-4f55-8e60-2b9c7d1e3f22"
EVENT_ID_3 = "c1e5a7b3-9d2f-4a68-b0c4-5e8f1a2d3c33"
QUEUE_ARN = "arn:aws:sqs:eu-west-1:123456789012:analytics-queue"
LOGGER_NAME = "analytics-ingestion"


class FakeS3Client:
    """Cliente S3 en memoria. `fail_on` simula errores transitorios de S3 por clave."""

    def __init__(self, fail_on=()):
        self.objects = {}
        self.fail_on = fail_on

    def put_object(self, Bucket, Key, Body, ContentType=None):
        if any(fragment in Key for fragment in self.fail_on):
            raise ClientError(
                {"Error": {"Code": "SlowDown", "Message": "Please reduce your request rate"}},
                "PutObject",
            )
        self.objects[Key] = {
            "bucket": Bucket,
            "content_type": ContentType,
            "body": json.loads(Body.decode("utf-8")),
        }

    def keys(self, prefix):
        return [key for key in self.objects if key.startswith(prefix)]


def build_event(**overrides):
    event = {
        "event_id": EVENT_ID,
        "timestamp": "2026-11-22T10:15:30Z",
        "source": "vehicle-service",
        "event_type": "VehicleBatteryLow",
        "schema_version": "1.0",
        "correlation_id": "corr-123",
        "payload": {"vehicle_id": "veh-01", "battery_level": 12.0},
    }
    event.update(overrides)
    return event


def sqs_record(message, message_id="msg-001"):
    """Mensaje SQS alimentado por SNS (envelope con `Message`)."""
    return {
        "messageId": message_id,
        "eventSourceARN": QUEUE_ARN,
        "body": json.dumps({"Message": json.dumps(message)}),
    }


def raw_sqs_record(body, message_id="msg-raw"):
    """Mensaje SQS con el cuerpo tal cual, sin envelope de SNS."""
    return {"messageId": message_id, "eventSourceARN": QUEUE_ARN, "body": body}


class TestAnalyticsIngestionLambda(unittest.TestCase):
    def setUp(self):
        self.s3 = FakeS3Client()

    def test_valid_event_is_stored_in_raw_with_ingestion_metadata(self):
        sqs_event = {"Records": [sqs_record(build_event())]}

        result = lambda_handler(sqs_event, client=self.s3)

        self.assertEqual(result, {"batchItemFailures": []})
        key = (
            "raw/year=2026/month=11/day=22/"
            f"event_type=VehicleBatteryLow/{EVENT_ID}.json"
        )
        self.assertEqual(self.s3.keys("raw/"), [key])

        stored = self.s3.objects[key]
        self.assertEqual(stored["bucket"], DATALAKE_BUCKET)
        self.assertEqual(stored["content_type"], "application/json")
        self.assertEqual(stored["body"]["data"], build_event())
        metadata = stored["body"]["metadata"]
        self.assertEqual(metadata["sqs_message_id"], "msg-001")
        self.assertEqual(metadata["source_queue"], "analytics-queue")
        self.assertFalse(metadata["parse_error"])
        self.assertIn("ingested_at", metadata)

    def test_event_without_sns_envelope_is_also_stored(self):
        record = raw_sqs_record(json.dumps(build_event()))

        result = lambda_handler({"Records": [record]}, client=self.s3)

        self.assertEqual(result["batchItemFailures"], [])
        stored = self.s3.objects[self.s3.keys("raw/")[0]]
        self.assertEqual(stored["body"]["data"], build_event())

    def test_partition_uses_event_timestamp_normalized_to_utc(self):
        event = build_event(timestamp="2026-11-22T23:30:00-05:00")

        lambda_handler({"Records": [sqs_record(event)]}, client=self.s3)

        self.assertTrue(self.s3.keys("raw/year=2026/month=11/day=23/"))

    def test_duplicate_event_overwrites_same_object(self):
        sqs_event = {"Records": [sqs_record(build_event())]}

        lambda_handler(sqs_event, client=self.s3)
        lambda_handler(sqs_event, client=self.s3)

        self.assertEqual(len(self.s3.keys("raw/")), 1)

    def test_same_event_redelivered_with_other_message_id_overwrites_same_object(self):
        first = {"Records": [sqs_record(build_event(), message_id="msg-1")]}
        second = {"Records": [sqs_record(build_event(), message_id="msg-2")]}

        lambda_handler(first, client=self.s3)
        lambda_handler(second, client=self.s3)

        keys = self.s3.keys("raw/")
        self.assertEqual(len(keys), 1)
        self.assertEqual(self.s3.objects[keys[0]]["body"]["metadata"]["sqs_message_id"], "msg-2")

    def test_unsafe_characters_are_sanitized_in_s3_key(self):
        event = build_event(event_type="../evil/type", event_id="a b/c")

        lambda_handler({"Records": [sqs_record(event)]}, client=self.s3)

        key = self.s3.keys("raw/")[0]
        self.assertIn("event_type=..%2Fevil%2Ftype/", key)
        self.assertTrue(key.endswith("/a%20b%2Fc.json"))

    def test_invalid_json_is_stored_in_raw_as_unknown_with_parse_error(self):
        record = raw_sqs_record("{esto no es json", message_id="msg-bad")

        result = lambda_handler({"Records": [record]}, client=self.s3)

        self.assertEqual(result["batchItemFailures"], [])
        key = self.s3.keys("raw/")[0]
        self.assertIn("/event_type=unknown/", key)
        self.assertTrue(key.endswith("/msg-bad.json"))
        stored = self.s3.objects[key]["body"]
        self.assertTrue(stored["metadata"]["parse_error"])
        self.assertEqual(stored["data"], {"raw_body": "{esto no es json"})

    def test_non_object_json_is_stored_in_raw_with_parse_error(self):
        for body in ("[1, 2, 3]", '"solo texto"', "123", "null"):
            with self.subTest(body=body):
                self.s3 = FakeS3Client()

                result = lambda_handler({"Records": [raw_sqs_record(body)]}, client=self.s3)

                self.assertEqual(result["batchItemFailures"], [])
                stored = self.s3.objects[self.s3.keys("raw/")[0]]["body"]
                self.assertTrue(stored["metadata"]["parse_error"])
                self.assertEqual(stored["data"], {"raw_body": body})

    def test_event_without_id_uses_sqs_message_id_as_object_name(self):
        event = build_event()
        del event["event_id"]

        lambda_handler({"Records": [sqs_record(event, message_id="msg-noid")]}, client=self.s3)

        key = self.s3.keys("raw/")[0]
        self.assertTrue(key.endswith("/msg-noid.json"))
        self.assertIn("event_type=VehicleBatteryLow/", key)

    def test_event_without_type_goes_to_unknown_partition(self):
        event = build_event()
        del event["event_type"]

        lambda_handler({"Records": [sqs_record(event)]}, client=self.s3)

        self.assertIn("event_type=unknown/", self.s3.keys("raw/")[0])

    def test_raw_layer_does_not_validate_content(self):
        event = build_event(event_id="evt-001", payload=[1, 2, 3])
        del event["correlation_id"]

        result = lambda_handler({"Records": [sqs_record(event)]}, client=self.s3)

        self.assertEqual(result["batchItemFailures"], [])
        self.assertEqual(self.s3.objects[self.s3.keys("raw/")[0]]["body"]["data"], event)

    def test_invalid_timestamp_falls_back_to_ingestion_date(self):
        event = build_event(timestamp="ayer por la tarde")
        before = datetime.now(timezone.utc)

        lambda_handler({"Records": [sqs_record(event)]}, client=self.s3)

        key = self.s3.keys("raw/")[0]
        self.assertIn(f"raw/year={before:%Y}/month={before:%m}/", key)

    def test_s3_failure_is_reported_as_batch_item_failure(self):
        self.s3 = FakeS3Client(fail_on=(EVENT_ID,))
        sqs_event = {"Records": [sqs_record(build_event(), message_id="msg-s3")]}

        with self.assertLogs(LOGGER_NAME, level="ERROR"):
            result = lambda_handler(sqs_event, client=self.s3)

        self.assertEqual(result["batchItemFailures"], [{"itemIdentifier": "msg-s3"}])
        self.assertEqual(len(self.s3.objects), 0)

    def test_failed_message_does_not_affect_the_rest_of_the_batch(self):
        self.s3 = FakeS3Client(fail_on=(EVENT_ID_3,))
        sqs_event = {
            "Records": [
                sqs_record(build_event(), message_id="msg-ok"),
                raw_sqs_record("{malformado", message_id="msg-bad"),
                sqs_record(build_event(event_id=EVENT_ID_3), message_id="msg-s3"),
                sqs_record(build_event(event_id=EVENT_ID_2), message_id="msg-ok-2"),
            ]
        }

        with self.assertLogs(LOGGER_NAME, level="ERROR"):
            result = lambda_handler(sqs_event, client=self.s3)

        self.assertEqual(result["batchItemFailures"], [{"itemIdentifier": "msg-s3"}])
        self.assertEqual(len(self.s3.keys("raw/")), 3)

    def test_empty_batch_does_nothing(self):
        result = lambda_handler({"Records": []}, client=self.s3)

        self.assertEqual(result, {"batchItemFailures": []})
        self.assertEqual(len(self.s3.objects), 0)

    def test_event_without_records_key_does_nothing(self):
        result = lambda_handler({}, client=self.s3)

        self.assertEqual(result, {"batchItemFailures": []})

    def test_stored_event_is_logged_in_structured_form_with_correlation_id(self):
        sqs_event = {"Records": [sqs_record(build_event())]}

        with self.assertLogs(LOGGER_NAME, level="INFO") as logs:
            lambda_handler(sqs_event, client=self.s3)

        entries = [json.loads(record.getMessage()) for record in logs.records]
        stored = next(e for e in entries if e["message"] == "event_stored_raw")
        self.assertEqual(stored["correlation_id"], "corr-123")
        self.assertEqual(stored["event_id"], EVENT_ID)
        self.assertEqual(stored["event_type"], "VehicleBatteryLow")


class TestEventTime(unittest.TestCase):
    FALLBACK = datetime(2030, 1, 1, tzinfo=timezone.utc)

    def test_uses_event_timestamp(self):
        result = _event_time({"timestamp": "2026-11-22T10:15:30Z"}, self.FALLBACK)

        self.assertEqual(result, datetime(2026, 11, 22, 10, 15, 30, tzinfo=timezone.utc))

    def test_converts_offset_to_utc(self):
        result = _event_time({"timestamp": "2026-11-22T23:30:00-05:00"}, self.FALLBACK)

        self.assertEqual(result, datetime(2026, 11, 23, 4, 30, tzinfo=timezone.utc))

    def test_falls_back_when_timestamp_is_missing_or_invalid(self):
        for data in ({}, {"timestamp": None}, {"timestamp": 123}, {"timestamp": "ayer"}):
            with self.subTest(data=data):
                self.assertEqual(_event_time(data, self.FALLBACK), self.FALLBACK)


class TestBuildKey(unittest.TestCase):
    DAY_1 = datetime(2026, 11, 22, 23, 59, tzinfo=timezone.utc)
    DAY_2 = datetime(2026, 11, 25, 0, 1, tzinfo=timezone.utc)

    def test_key_does_not_depend_on_ingestion_time_when_event_has_timestamp(self):
        record = sqs_record(build_event())

        key_1 = _build_key(_build_document(record, build_event(), self.DAY_1))
        key_2 = _build_key(_build_document(record, build_event(), self.DAY_2))

        self.assertEqual(key_1, key_2)

    def test_key_uses_ingestion_time_when_event_cannot_be_parsed(self):
        record = raw_sqs_record("{malformado", message_id="msg-bad")

        key = _build_key(_build_document(record, {}, self.DAY_2))

        self.assertEqual(key, "raw/year=2026/month=11/day=25/event_type=unknown/msg-bad.json")


if __name__ == "__main__":
    unittest.main()