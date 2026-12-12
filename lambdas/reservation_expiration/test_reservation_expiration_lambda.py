import unittest

from handler import RESERVATIONS_URL, RIDES_URL, lambda_handler

EXPIRE_URL = f"{RESERVATIONS_URL}/reservations/expire-overdue"
RETRY_URL = f"{RIDES_URL}/rides/retry-releases"
SCHEDULED_EVENT = {"source": "aws.events", "detail-type": "Scheduled Event", "detail": {}}


class FakeHttpClient:
    def __init__(self, down_urls: tuple[str, ...] = ()):
        self.down_urls = down_urls
        self.requests: list[tuple[str, dict, str]] = []

    def post_order(self, url: str, payload: dict, correlation_id: str) -> int:
        self.requests.append((url, payload, correlation_id))
        if url in self.down_urls:
            raise ConnectionError("Connection refused")
        return 200


class TestReservationExpirationLambda(unittest.TestCase):
    def called_urls(self, client: FakeHttpClient) -> list[str]:
        return [url for url, _, _ in client.requests]

    def test_calls_expire_overdue_and_retry_releases(self):
        client = FakeHttpClient()

        result = lambda_handler(SCHEDULED_EVENT, client=client)

        self.assertEqual(self.called_urls(client), [EXPIRE_URL, RETRY_URL])
        self.assertTrue(result["expire_overdue"])
        self.assertTrue(result["retry_releases"])

    def test_sends_empty_body_and_same_correlation_id(self):
        client = FakeHttpClient()

        lambda_handler(SCHEDULED_EVENT, client=client)

        (_, first_payload, first_id), (_, second_payload, second_id) = client.requests
        self.assertEqual(first_payload, {})
        self.assertEqual(second_payload, {})
        self.assertEqual(first_id, second_id)
        self.assertTrue(first_id.startswith("expiration-"))

    def test_each_execution_has_its_own_correlation_id(self):
        client = FakeHttpClient()

        lambda_handler(SCHEDULED_EVENT, client=client)
        lambda_handler(SCHEDULED_EVENT, client=client)

        self.assertNotEqual(client.requests[0][2], client.requests[2][2])

    def test_reservations_down_still_retries_releases(self):
        client = FakeHttpClient(down_urls=(EXPIRE_URL,))

        result = lambda_handler(SCHEDULED_EVENT, client=client)

        self.assertEqual(self.called_urls(client), [EXPIRE_URL, RETRY_URL])
        self.assertFalse(result["expire_overdue"])
        self.assertTrue(result["retry_releases"])

    def test_rides_down_still_expires_reservations(self):
        client = FakeHttpClient(down_urls=(RETRY_URL,))

        result = lambda_handler(SCHEDULED_EVENT, client=client)

        self.assertTrue(result["expire_overdue"])
        self.assertFalse(result["retry_releases"])

    def test_both_services_down_does_not_raise(self):
        client = FakeHttpClient(down_urls=(EXPIRE_URL, RETRY_URL))

        result = lambda_handler(SCHEDULED_EVENT, client=client)

        self.assertEqual(result["statusCode"], 200)
        self.assertFalse(result["expire_overdue"])
        self.assertFalse(result["retry_releases"])

    def test_works_with_empty_event(self):
        client = FakeHttpClient()

        result = lambda_handler({}, client=client)

        self.assertEqual(len(client.requests), 2)
        self.assertTrue(result["expire_overdue"])


if __name__ == "__main__":
    unittest.main()