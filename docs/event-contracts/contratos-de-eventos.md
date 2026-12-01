[← Volver al README Principal](../../README.md)

# Contratos de Eventos, Trazabilidad e Idempotencia

## Tabla de Contenidos
1. [Envoltorio Estándar de Eventos (`shared/events.py`)](#1-envoltorio-estándar-de-eventos-sharedeventspy)
2. [Catálogo de Eventos del Dominio de Flota](#2-catálogo-de-eventos-del-dominio-de-flota)
3. [Trazabilidad Distribuida (`correlation_id`)](#3-trazabilidad-distribuida-correlation_id)
4. [Garantía de Idempotencia en Consumidores](#4-garantía-de-idempotencia-en-consumidores)

---

## 1. Envoltorio Estándar de Eventos (`shared/events.py`)

Todos los microservicios emisores utilizan la clase `SnsEventPublisher` definida en [`shared/events.py`](../../shared/events.py). De este modo, cualquier consumidor (Lambdas operativas o ingesta del Data Lake) recibe un contrato uniforme:

```json
{
"event_id": "550e8400-e29b-41d4-a716-446655440000",
"timestamp": "2026-11-21T04:01:38.684322+00:00",
"source": "telemetry-service",
"event_type": "VehicleBatteryLow",
"schema_version": "1.0",
"correlation_id": "corr-98a7bc12",
"payload": {
"vehicle_id": "veh-01",
"battery_level": 14.5,
"zone_id": "ZONA-1"
}
}
```

| Campo | Tipo | Descripción |
| :--- | :---: | :--- |
| **`event_id`** | `UUID (str)` | Identificador único e inmutable del evento. Usado como clave de deduplicación/idempotencia. |
| **`timestamp`** | `ISO-8601 (UTC)` | Marca temporal exacta de emisión en UTC. |
| **`source`** | `str` | Nombre del microservicio productor (`inventory-service`, `telemetry-service`, etc.). |
| **`event_type`** | `str` | Tipo semántico del evento de dominio. |
| **`schema_version`** | `str` | Versión del contrato (`"1.0"`). |
| **`correlation_id`** | `str` | Identificador propagado a través de toda la cadena de llamadas HTTP y eventos derivados. |
| **`payload`** | `object` | Carga útil específica del evento según el modelo de negocio del productor. |

---

## 2. Catálogo de Eventos del Dominio de Flota

| `event_type` | Productor (`source`) | Consumidor(es) Actual(es) | Campos Principales del `payload` |
| :--- | :--- | :--- | :--- |
| **`VehiclePurchased`** | `acquisitions-service` | `datalake-ingestion-queue` | `acquisition_id`, `vehicle_type`, `model`, `zone_id`, `quantity`, `unit_cost`, `vehicle_ids` |
| **`VehicleCreated`** | `inventory-service` | `datalake-ingestion-queue` | `vehicle_id`, `vehicle_type`, `model`, `zone_id`, `status` |
| **`VehicleStatusChanged`** | `inventory-service` | `datalake-ingestion-queue` | `vehicle_id`, `old_status`, `new_status`, `zone_id` |
| **`VehicleBatteryLow`** | `telemetry-service` | `maintenance-queue`, `datalake-ingestion-queue` | `vehicle_id`, `battery_level`, `zone_id` |
| **`IncidentReported`** | `incidents-service` | `maintenance-queue`, `datalake-ingestion-queue` | `incident_id`, `vehicle_id`, `severity`, `description` |
| **`IncidentResolved`** | `incidents-service` | `datalake-ingestion-queue` | `incident_id`, `vehicle_id`, `resolved_at` |
| **`MaintenanceOrderCreated`** | `maintenance-service` | `datalake-ingestion-queue` | `order_id`, `vehicle_id`, `order_type`, `reason` |
| **`MaintenanceOrderCompleted`** | `maintenance-service` | `datalake-ingestion-queue` | `order_id`, `vehicle_id`, `completed_at` |
| **`RelocationOrderCreated`** | `relocation-service` | `datalake-ingestion-queue` | `relocation_id`, `vehicle_id`, `from_zone`, `to_zone` |
| **`RelocationOrderCompleted`** | `relocation-service` | `datalake-ingestion-queue` | `relocation_id`, `vehicle_id`, `from_zone`, `to_zone`, `completed_at` |
| **`DemandHotspotDetected`** | Analítica / Simulación | `relocation-queue`, `datalake-ingestion-queue` | `vehicle_id`, `excess_zone`, `deficit_zone` |

> **Nota:** `availability-service` es el único servicio del dominio de flota que no publica eventos en SNS, ya que opera exclusivamente como servicio de bloqueo síncrono transaccional por REST.

---

## 3. Trazabilidad Distribuida (`correlation_id`)

1. Si una petición HTTP entra con cabecera `X-Correlation-ID`, el microservicio la conserva; en caso contrario, genera un nuevo UUID.
2. Al publicar en SNS, dicho valor se incluye en el campo `correlation_id` del sobre JSON.
3. Cuando una función Lambda procesa el mensaje y realiza llamadas HTTP hacia otro servicio (`POST /maintenance-orders` o `POST /relocation-orders`), reenvía `X-Correlation-ID` en las cabeceras, permitiendo reconstruir todo el recorrido de una operación en los logs.

---

## 4. Garantía de Idempotencia en Consumidores

Dado que Amazon SQS garantiza entrega *at-least-once* (un mismo mensaje puede entregarse más de una vez), las funciones Lambda implementan deduplicación mediante `shared/lambda_utils.py`:
- Antes de ejecutar la acción sobre el microservicio destino, la Lambda comprueba si `event_id` ya figura en el conjunto de eventos procesados.
- Si ya fue procesado, descarta el duplicado sin volver a crear órdenes ni modificar el estado del vehículo.

---

## Documentación Relacionada

- [← Volver al README Principal](../../README.md)
- [Arquitectura Cloud, AWS y Flujos Asíncronos →](../architecture/01-arquitectura-y-aws.md)
- [Contratos REST de Microservicios →](../api-contracts/contratos-api-flota.md)