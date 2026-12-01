[← Volver al README Principal](../../README.md)

# Maintenance Service (`:8005`)

Microservicio encargado de gestionar las órdenes de taller (recarga de batería `RECHARGE` y reparación mecánica `REPAIR`), coordinando la retirada y reincorporación de vehículos en inventario y disponibilidad.

- **Swagger UI:** [http://localhost:8005/docs](http://localhost:8005/docs)
- **Base de datos:** `maintenance_db` (Tabla `maintenance_orders`)
- **Puerto local:** `8005`

## Estructura del Servicio
- `main.py`: Endpoints REST de gestión de órdenes de taller.
- `service.py`: Orquestación síncrona con `availability-service` e `inventory-service` + publicación de eventos SNS.
- `repository.py`: Persistencia de órdenes en PostgreSQL.
- `models.py`: Entidad `MaintenanceOrder` y enumerados `MaintenanceType` y `MaintenanceStatus`.
- `schemas.py`: Esquemas Pydantic de validación.
- `test_maintenance.py`: Suite de pruebas unitarias.

## Endpoints REST

| Método | Ruta | Descripción | Respuesta |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Comprobación de estado del contenedor | `200 OK` |
| `POST` | `/maintenance-orders` | Crea orden (`RECHARGE`/`REPAIR`), bloquea vehículo y publica `MaintenanceOrderCreated` | `201 Created` / `409` |
| `GET` | `/maintenance-orders` | Lista todas las órdenes de mantenimiento | `200 OK` |
| `PATCH` | `/maintenance-orders/{order_id}/complete` | Completa la orden, reincorpora el vehículo a `AVAILABLE` y publica `MaintenanceOrderCompleted` | `200 OK` / `404` |

## Eventos Emitidos (`urbanmove-events`)
- **`MaintenanceOrderCreated`** y **`MaintenanceOrderCompleted`**:
  ```json
  {
  "order_id": "mnt-91c24e10",
  "vehicle_id": "veh-01",
  "order_type": "RECHARGE",
  "reason": "Batería baja (14.5%)"
  }
  ```

## Ejecución de Tests
```bash
python -m unittest discover -s services/maintenance -p "test_*.py"
```