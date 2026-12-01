[← Volver al README Principal](../../README.md)

# Contratos REST de Microservicios (Dominio de Flota)

Todos los microservicios exponen documentación interactiva OpenAPI / Swagger en `http://localhost:<PUERTO>/docs` y un endpoint estándar de salud `GET /health`.

## Resumen de Endpoints por Servicio

| Servicio | Puerto | Método y Ruta | Descripción | Códigos HTTP |
| :--- | :---: | :--- | :--- | :---: |
| **`inventory-service`** | `8001` | `POST /vehicles` | Registra un nuevo vehículo en la flota. | `201`, `422` |
| | | `GET /vehicles` | Lista vehículos (filtros opcionales: `status`, `zone_id`, `vehicle_type`). | `200` |
| | | `GET /vehicles/{id}` | Consulta el detalle de un vehículo. | `200`, `404` |
| | | `PATCH /vehicles/{id}/status` | Actualiza el estado (`AVAILABLE`, `IN_USE`, `MAINTENANCE`, `RELOCATING`). | `200`, `404` |
| | | `PATCH /vehicles/{id}/zone` | Actualiza la zona geográfica asignada al vehículo. | `200`, `404` |
| **`availability-service`** | `8002` | `GET /availability` | Consulta vehículos disponibles por zona/tipo. | `200` |
| | | `POST /availability/{vehicle_id}/lock` | Bloquea exclusivamente un vehículo para reserva o mantenimiento. | `200`, `404`, `409` |
| | | `POST /availability/{vehicle_id}/release` | Libera el bloqueo de un vehículo. | `200`, `404` |
| **`telemetry-service`** | `8003` | `POST /telemetry` | Recibe lectura IoT (`battery_level`, `lat`, `lon`). Si `battery_level < 20`, publica `VehicleBatteryLow`. | `201`, `422` |
| | | `GET /telemetry/{vehicle_id}` | Obtiene el historial de telemetría de un vehículo. | `200` |
| **`incidents-service`** | `8004` | `POST /incidents` | Reporta una incidencia y publica `IncidentReported`. | `201`, `422` |
| | | `GET /incidents` | Lista todas las incidencias registradas. | `200` |
| | | `PATCH /incidents/{id}/resolve` | Marca una incidencia como `RESOLVED` y publica `IncidentResolved`. | `200`, `404` |
| **`maintenance-service`** | `8005` | `POST /maintenance-orders` | Abre orden (`RECHARGE`/`REPAIR`), bloquea vehículo y publica `MaintenanceOrderCreated`. | `201`, `409` |
| | | `GET /maintenance-orders` | Lista todas las órdenes de taller. | `200` |
| | | `PATCH /maintenance-orders/{id}/complete` | Cierra orden, reincorpora vehículo a `AVAILABLE` y publica `MaintenanceOrderCompleted`. | `200`, `404` |
| **`relocation-service`** | `8006` | `POST /relocation-orders` | Crea orden de traslado entre `from_zone` y `to_zone`. | `201`, `422` |
| | | `GET /relocation-orders` | Lista órdenes de recolocación. | `200` |
| | | `PATCH /relocation-orders/{id}/status` | Avanza el ciclo de vida (`ASSIGNED` $\rightarrow$ `IN_PROGRESS` $\rightarrow$ `COMPLETED`). | `200`, `404` |
| **`acquisitions-service`** | `8007` | `POST /acquisitions` | Registra compra de lote, da de alta unidades en `inventory` y publica `VehiclePurchased`. | `201`, `422` |
| | | `GET /acquisitions` | Lista el historial de adquisiciones realizadas. | `200` |

---

## Documentación Relacionada

- [← Volver al README Principal](../../README.md)
- [Contratos de Eventos e Idempotencia →](../event-contracts/contratos-de-eventos.md)
- [Decisiones Arquitectónicas (ADRs) →](../adrs/README.md)