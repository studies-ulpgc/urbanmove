[← Volver al README Principal](../../README.md)

# Telemetry Service (`:8003`)

Microservicio encargado de la ingesta de métricas IoT enviadas por los vehículos (nivel de batería, coordenadas GPS y velocidad) y la detección temprana de batería crítica.

- **Swagger UI:** [http://localhost:8003/docs](http://localhost:8003/docs)
- **Base de datos:** `telemetry_db` (Tabla `telemetry_records`)
- **Puerto local:** `8003`

## Estructura del Servicio
- `main.py`: Endpoints de ingesta y consulta de telemetría.
- `service.py`: Evaluación de umbral crítico (`battery_level < 20%`) y emisión de alerta en SNS.
- `repository.py`: Almacenamiento histórico de lecturas en PostgreSQL.
- `models.py`: Entidad `TelemetryRecord`.
- `schemas.py`: Esquemas Pydantic de validación de tramas IoT.
- `test_telemetry.py`: Suite de pruebas unitarias.

## Endpoints REST

| Método | Ruta | Descripción | Respuesta |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Comprobación de estado del contenedor | `200 OK` |
| `POST` | `/telemetry` | Registra una lectura IoT; si `battery_level < 20`, publica `VehicleBatteryLow` | `201 Created` |
| `GET` | `/telemetry/{vehicle_id}` | Consulta el historial de lecturas de un vehículo | `200 OK` |

## Eventos Emitidos (`urbanmove-events`)
- **`VehicleBatteryLow`** (consumido por `maintenance-detection-lambda` y Data Lake):
  ```json
  {
  "vehicle_id": "veh-01",
  "battery_level": 14.5,
  "zone_id": "ZONA-1"
  }
  ```

## Ejecución de Tests
```bash
python -m unittest discover -s services/telemetry -p "test_*.py"
```