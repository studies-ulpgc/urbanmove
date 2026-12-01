[← Volver al README Principal](../../README.md)

# Inventory Service (`:8001`)

Microservicio encargado del registro maestro y control del ciclo de vida administrativo de bicicletas y patinetes eléctricos.

- **Swagger UI:** [http://localhost:8001/docs](http://localhost:8001/docs)
- **Base de datos:** `inventory_db` (Tabla `vehicles`)
- **Puerto local:** `8001`

## Estructura del Servicio
- `main.py`: Definición de endpoints REST FastAPI y propagación de `X-Correlation-ID`.
- `service.py`: Lógica de dominio y publicación de eventos mediante `shared/events.py`.
- `repository.py`: Operaciones de persistencia en PostgreSQL (`shared/database.py`).
- `models.py`: Entidad `Vehicle` y enumerados `VehicleStatus` y `VehicleType`.
- `schemas.py`: Esquemas Pydantic de validación de entrada/salida.
- `test_inventory.py`: Suite de pruebas unitarias y de API.

## Endpoints REST

| Método | Ruta | Descripción | Respuesta |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Comprobación de estado del contenedor | `200 OK` |
| `POST` | `/vehicles` | Registra un vehículo nuevo y publica `VehicleCreated` | `201 Created` |
| `GET` | `/vehicles` | Lista vehículos (filtros opcionales: `zone_id`, `status`, `vehicle_type`) | `200 OK` |
| `GET` | `/vehicles/{vehicle_id}` | Obtiene el detalle de un vehículo | `200 OK` / `404` |
| `PATCH` | `/vehicles/{vehicle_id}/status` | Actualiza el estado (`AVAILABLE`, `IN_USE`, `MAINTENANCE`, `RELOCATING`) y publica `VehicleStatusChanged` | `200 OK` / `404` |
| `PATCH` | `/vehicles/{vehicle_id}/zone` | Actualiza la zona asignada al vehículo | `200 OK` / `404` |

## Eventos Emitidos (`urbanmove-events`)
- **`VehicleCreated`** y **`VehicleStatusChanged`** (envueltos con `shared/events.py`):
  ```json
  {
  "vehicle_id": "veh-12345678",
  "vehicle_type": "SCOOTER",
  "model": "Xiaomi Pro 2",
  "zone_id": "ZONA-1",
  "status": "AVAILABLE"
  }
  ```

## Ejecución de Tests
```bash
python -m unittest discover -s services/inventory -p "test_*.py"
```