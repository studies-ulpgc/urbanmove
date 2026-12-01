[← Volver al README Principal](../../README.md)

# Relocation Service (`:8006`)

Microservicio encargado de planificar y supervisar los traslados logísticos de vehículos entre zonas urbanas para equilibrar la oferta y la demanda.

- **Swagger UI:** [http://localhost:8006/docs](http://localhost:8006/docs)
- **Base de datos:** `relocation_db` (Tabla `relocation_orders`)
- **Puerto local:** `8006`

## Estructura del Servicio
- `main.py`: Endpoints REST para creación y transición de estados de órdenes de traslado.
- `service.py`: Máquina de estados (`PENDING` $\rightarrow$ `ASSIGNED` $\rightarrow$ `IN_PROGRESS` $\rightarrow$ `COMPLETED`) y actualización de zona en inventario.
- `repository.py`: Persistencia en PostgreSQL.
- `models.py`: Entidad `RelocationOrder` y enumerado `RelocationStatus`.
- `schemas.py`: Esquemas Pydantic de creación y actualización de estado.
- `test_relocation.py`: Suite de pruebas unitarias.

## Endpoints REST

| Método | Ruta | Descripción | Respuesta |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Comprobación de estado del contenedor | `200 OK` |
| `POST` | `/relocation-orders` | Crea una orden de traslado entre `from_zone` y `to_zone` y publica `RelocationOrderCreated` | `201 Created` |
| `GET` | `/relocation-orders` | Lista todas las órdenes de recolocación | `200 OK` |
| `PATCH` | `/relocation-orders/{relocation_id}/status` | Actualiza el estado (`ASSIGNED`, `IN_PROGRESS`, `COMPLETED`) y publica `RelocationOrderCompleted` al finalizar | `200 OK` / `404` |

## Eventos Emitidos (`urbanmove-events`)
- **`RelocationOrderCreated`** y **`RelocationOrderCompleted`**:
  ```json
  {
  "relocation_id": "rel-d33f0614",
  "vehicle_id": "veh-75482f1d",
  "from_zone": "ZONA-2",
  "to_zone": "ZONA-1"
  }
  ```

## Ejecución de Tests
```bash
python -m unittest discover -s services/relocation -p "test_*.py"
```