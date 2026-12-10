import logging
import os
import time
from abc import ABC, abstractmethod

import httpx
from fastapi import HTTPException

logger = logging.getLogger("reservations")

MAX_ATTEMPTS = 3
TIMEOUT_SECONDS = 2.0


class AvailabilityGateway(ABC):
    @abstractmethod
    def lock(self, vehicle_id: str, correlation_id: str) -> dict:
        pass

    @abstractmethod
    def release(self, vehicle_id: str, correlation_id: str) -> None:
        pass


class HttpAvailabilityGateway(AvailabilityGateway):
    def __init__(self, base_url: str | None = None):
        self.base_url = base_url or os.getenv("AVAILABILITY_URL", "http://availability-service:8002")

    def lock(self, vehicle_id: str, correlation_id: str) -> dict:
        response = self._post(f"/availability/{vehicle_id}/lock", correlation_id)
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail="Vehicle not found")
        if response.status_code == 409:
            raise HTTPException(status_code=409, detail="Vehicle not available")
        if response.status_code != 200:
            raise HTTPException(status_code=503, detail="Availability service error")
        return response.json()

    def release(self, vehicle_id: str, correlation_id: str) -> None:
        response = self._post(f"/availability/{vehicle_id}/release", correlation_id)
        if response.status_code != 200:
            raise HTTPException(status_code=503, detail="Availability service error")

    def _post(self, path: str, correlation_id: str) -> httpx.Response:
        headers = {"x-correlation-id": correlation_id}
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                return httpx.post(f"{self.base_url}{path}", headers=headers, timeout=TIMEOUT_SECONDS)
            except (httpx.ConnectError, httpx.ConnectTimeout) as error:
                logger.warning(
                    f'"Availability unreachable (attempt {attempt}/{MAX_ATTEMPTS}): {error}", '
                    f'"correlation_id": "{correlation_id}"'
                )
                if attempt < MAX_ATTEMPTS:
                    time.sleep(0.5 * attempt)
            except httpx.TimeoutException:
                break
        raise HTTPException(status_code=503, detail="Availability service unavailable")