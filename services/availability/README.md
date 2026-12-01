[← Volver al README Principal](../../README.md)

# Availability Service (`:8002`)

Microservicio transaccional responsable de gestionar la disponibilidad operativa en tiempo real y el bloqueo exclusivo de vehículos para evitar reservas o retiradas simultáneas.

- **Swagger UI:** [http://localhost:8002/docs](http://localhost:8002/docs)
- **Base de datos:** `availability_db` (Tabla `vehicle_availability`)
- **Puerto local:** `8002`

## Estructura del Servicio
- `main.py`: Definición de endpoints REST FastAPI.
- `service.py`: Control de concurrencia y validación de bloqueos (`409 Conflict`).
- `repository.py`: Persistencia de estado de disponibilidad en PostgreSQL (`shared/database.py`).
- `models.py`: Entidad `VehicleAvailability` y enumerado de estado de bloqueo.
- `schemas.py`: Esquemas Pydantic de consulta, bloqueo (`LockRequest`) y liberación.
- `test_availability.py`: Suite de pruebas unitarias y de concurrencia.

## Endpoints REST

| Método | Ruta | Descripción | Respuesta |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Comprobación de estado del contenedor | `200 OK` |
| `GET` | `/availability` | Consulta vehículos disponibles (filtros: `zone_id`, `vehicle_type`) | `200 OK` |
| `POST` | `/availability/{vehicle_id}/lock` | Bloquea exclusivamente un vehículo (`reason`: `RESERVATION` / `MAINTENANCE`) | `200 OK` / `404` / `409 Conflict` |
| `POST` | `/availability/{vehicle_id}/release` | Libera el bloqueo activo sobre un vehículo | `200 OK` / `404` |

## Eventos Emitidos
- **Ninguno:** Opera exclusivamente mediante comunicación REST síncrona transaccional con otros servicios (`maintenance-service`, `reservations-service`).

## Ejecución de Tests
```bash
python -m unittest discover -s services/availability -p "test_*.py"
```