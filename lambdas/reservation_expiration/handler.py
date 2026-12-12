import logging
import os
import uuid

from shared.lambda_utils import OrderClient, UrllibOrderClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("reservation-expiration-lambda")
logger.setLevel(logging.INFO)

RESERVATIONS_URL = os.getenv("RESERVATIONS_URL", "http://reservations-service:8011")
RIDES_URL = os.getenv("RIDES_URL", "http://rides-service:8012")


def lambda_handler(event: dict, context=None, client: OrderClient | None = None) -> dict:
    http_client = client or UrllibOrderClient()
    correlation_id = f"expiration-{uuid.uuid4()}"
    expired_ok = _call(http_client, f"{RESERVATIONS_URL}/reservations/expire-overdue", correlation_id)
    releases_ok = _call(http_client, f"{RIDES_URL}/rides/retry-releases", correlation_id)
    return {"statusCode": 200, "expire_overdue": expired_ok, "retry_releases": releases_ok}


def _call(client: OrderClient, url: str, correlation_id: str) -> bool:
    try:
        status = client.post_order(url, {}, correlation_id)
    except Exception as error:
        logger.warning(f'"Call to {url} failed: {error}", "correlation_id": "{correlation_id}"')
        return False
    logger.info(f'"Called {url}: status={status}", "correlation_id": "{correlation_id}"')
    return True