[← Volver al README Principal](../../README.md)

# Incidents Service (`:8004`)

Microservicio encargado del registro, clasificación por severidad y seguimiento hasta la resolución de averías o daños reportados sobre los vehículos.

- **Swagger UI:** [http://localhost:8004/docs](http://localhost:8004/docs)
- **Base de datos:** `incidents_db` (Tabla `incidents`)
- **Puerto local:** `8004`

## Estructura del Servicio
- `main.py`: Endpoints REST para apertura, listado y resolución de incidencias.
- `service.py`: Lógica de negocio y emisión de eventos en SNS (`shared/events.py`).
- `repository.py`: Persistencia en PostgreSQL.
- `models.py`: Entidad `Incident` y enumerados `IncidentSeverity` y `IncidentStatus`.
- `schemas.py`: Esquemas Pydantic de creación y respuesta.
- `test_incidents.py`: Suite de pruebas unitarias.

## Endpoints REST

| Método | Ruta | Descripción | Respuesta |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Comprobación de estado del contenedor | `200 OK` |
| `POST` | `/incidents` | Reporta una nueva incidencia y publica `IncidentReported` | `201 Created` |
| `GET` | `/incidents` | Lista todas las incidencias registradas | `200 OK` |
| `PATCH` | `/incidents/{incident_id}/resolve` | Marca la incidencia como `RESOLVED` y publica `IncidentResolved` | `200 OK` / `404` |

## Eventos Emitidos (`urbanmove-events`)
- **`IncidentReported`** (dispara `maintenance-detection-lambda` para crear orden `REPAIR`) y **`IncidentResolved`**:
  ```json
  {
  "incident_id": "inc-a4a8b30c",
  "vehicle_id": "veh-01",
  "severity": "HIGH",
  "description": "Freno delantero suelto"
  }
  ```

## Ejecución de Tests
```bash
python -m unittest discover -s services/incidents -p "test_*.py"
```