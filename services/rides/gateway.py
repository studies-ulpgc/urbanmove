import logging
import os
import time
from abc import ABC, abstractmethod

import httpx
from fastapi import HTTPException

logger = logging.getLogger("rides")

MAX_ATTEMPTS = 3
TIMEOUT_SECONDS = 2.0


class AvailabilityGateway(ABC):
    @abstractmethod
    def lock(self, vehicle_id: str, correlation_id: str) -> dict:
        pass

    @abstractmethod
    def release_at(self, vehicle_id: str, zone_id: str, correlation_id: str) -> None:
        pass


class ReservationsGateway(ABC):
    @abstractmethod
    def use(self, reservation_id: str, vehicle_id: str, token: str, correlation_id: str) -> dict:
        pass

    @abstractmethod
    def find_active(self, token: str, correlation_id: str) -> dict | None:
        pass


class HttpAvailabilityGateway(AvailabilityGateway):
    def __init__(self, base_url: str | None = None):
        self.base_url = base_url or os.getenv("AVAILABILITY_URL", "http://availability-service:8002")

    def lock(self, vehicle_id: str, correlation_id: str) -> dict:
        response = _post(f"{self.base_url}/availability/{vehicle_id}/lock", correlation_id)
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail="Vehicle not found")
        if response.status_code == 409:
            raise HTTPException(status_code=409, detail="Vehicle not available")
        if response.status_code != 200:
            raise HTTPException(status_code=503, detail="Availability service error")
        return response.json()

    def release_at(self, vehicle_id: str, zone_id: str, correlation_id: str) -> None:
        released = _post(f"{self.base_url}/availability/{vehicle_id}/release", correlation_id)
        if released.status_code != 200:
            raise HTTPException(status_code=503, detail="Availability service error")
        vehicle = {"vehicle_id": vehicle_id, "vehicle_type": released.json()["vehicle_type"], "zone_id": zone_id}
        moved = _post(f"{self.base_url}/availability", correlation_id, json=vehicle)
        if moved.status_code != 201:
            raise HTTPException(status_code=503, detail="Availability service error")


class HttpReservationsGateway(ReservationsGateway):
    def __init__(self, base_url: str | None = None):
        self.base_url = base_url or os.getenv("RESERVATIONS_URL", "http://reservations-service:8011")

    def use(self, reservation_id: str, vehicle_id: str, token: str, correlation_id: str) -> dict:
        response = _post(
            f"{self.base_url}/reservations/{reservation_id}/use",
            correlation_id,
            json={"vehicle_id": vehicle_id},
            token=token,
        )
        if response.status_code in (403, 404, 409):
            raise HTTPException(status_code=response.status_code, detail=response.json().get("detail"))
        if response.status_code != 200:
            raise HTTPException(status_code=503, detail="Reservations service error")
        return response.json()

    def find_active(self, token: str, correlation_id: str) -> dict | None:
        response = _request("GET", f"{self.base_url}/reservations/active", correlation_id, token=token)
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise HTTPException(status_code=503, detail="Reservations service error")
        return response.json()


def _post(url: str, correlation_id: str, json: dict | None = None, token: str | None = None) -> httpx.Response:
    return _request("POST", url, correlation_id, json=json, token=token)


def _request(
    method: str, url: str, correlation_id: str, json: dict | None = None, token: str | None = None
) -> httpx.Response:
    headers = {"x-correlation-id": correlation_id}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return httpx.request(method, url, json=json, headers=headers, timeout=TIMEOUT_SECONDS)
        except (httpx.ConnectError, httpx.ConnectTimeout) as error:
            logger.warning(
                f'"{url} unreachable (attempt {attempt}/{MAX_ATTEMPTS}): {error}", "correlation_id": "{correlation_id}"'
            )
            if attempt < MAX_ATTEMPTS:
                time.sleep(0.5 * attempt)
        except httpx.TimeoutException:
            break
    raise HTTPException(status_code=503, detail="Dependent service unavailable")