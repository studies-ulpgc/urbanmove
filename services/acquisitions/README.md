[← Volver al README Principal](../../README.md)

# Acquisitions Service (`:8007`)

Microservicio encargado de gestionar las compras de lotes de nuevos vehículos a proveedores y automatizar su alta masiva en el inventario operativo.

- **Swagger UI:** [http://localhost:8007/docs](http://localhost:8007/docs)
- **Base de datos:** `acquisitions_db` (Tabla `acquisitions`)
- **Puerto local:** `8007`

## Estructura del Servicio
- `main.py`: Endpoints REST para registro y consulta de compras.
- `service.py`: Alta automática de las `quantity` unidades en `inventory-service` (`POST :8001/vehicles`) y publicación de `VehiclePurchased`.
- `repository.py`: Persistencia de órdenes de compra en PostgreSQL.
- `models.py`: Entidad `Acquisition`.
- `schemas.py`: Esquemas Pydantic de validación de lotes.
- `test_acquisitions.py`: Suite de pruebas unitarias.

## Endpoints REST

| Método | Ruta | Descripción | Respuesta |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Comprobación de estado del contenedor | `200 OK` |
| `POST` | `/acquisitions` | Registra compra de lote, da de alta vehículos en `inventory-service` y publica `VehiclePurchased` | `201 Created` |
| `GET` | `/acquisitions` | Lista el historial de lotes adquiridos | `200 OK` |

## Eventos Emitidos (`urbanmove-events`)
- **`VehiclePurchased`**:
  ```json
  {
  "acquisition_id": "acq-49f10b22",
  "vehicle_type": "SCOOTER",
  "model": "Xiaomi Pro 2",
  "zone_id": "ZONA-1",
  "quantity": 2,
  "unit_cost": 350.0,
  "vehicle_ids": ["veh-75482f1d", "veh-91a03c4e"]
  }
  ```

## Ejecución de Tests
```bash
python -m unittest discover -s services/acquisitions -p "test_*.py"
```