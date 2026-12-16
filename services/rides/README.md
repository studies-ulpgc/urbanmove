[← Volver al README Principal](../../README.md)

# Rides Service (`:8012`)

Microservicio responsable de los viajes: iniciarlos (con o sin reserva previa), finalizarlos y calcular su duración y coste. Coordina el bloqueo y la liberación del vehículo con `availability-service` y el uso de la reserva con `reservations-service`.

- **Swagger UI:** [http://localhost:8012/docs](http://localhost:8012/docs)
- **Base de datos:** `rides_db` (Tabla `rides`)
- **Puerto local:** `8012`

## Estructura del Servicio
- `main.py`: Endpoints REST y autenticación `Bearer` (JWT).
- `service.py`: Reglas de negocio, cálculo de coste, degradación funcional y publicación de eventos.
- `gateway.py`: Clientes HTTP hacia `availability-service` y `reservations-service` con reintentos controlados.
- `security.py`: Validación local del JWT emitido por `identity-service`.
- `repository.py`: Persistencia en PostgreSQL y búsqueda de viajes con vehículo pendiente de liberar.
- `models.py`: Entidad `Ride` y enumerado `RideStatus` (`IN_PROGRESS` / `FINISHED`).
- `schemas.py`: Esquemas Pydantic de inicio, fin y respuesta.
- `test_rides.py`: Suite de pruebas unitarias.

## Reglas de Negocio
- **Un viaje en curso por usuario.**
- **Con reserva:** solo desde una reserva `CONFIRMED` del mismo vehículo, que pasa a `USED`.
- **Sin reserva:** se bloquea el vehículo directamente en Disponibilidad. No se permite si el usuario tiene una reserva activa (debe usarla o cancelarla).
- **Coste:** `RIDE_UNLOCK_FEE + RIDE_PRICE_PER_MINUTE × minutos iniciados`. Con los valores por defecto, 1,00 € de desbloqueo más 0,15 € por minuto.
- Al finalizar, el vehículo queda disponible en la **zona de destino**.

## Endpoints REST

| Método | Ruta | Descripción | Respuesta |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Comprobación de estado del contenedor | `200 OK` |
| `POST` | `/rides` | Inicia un viaje (`vehicle_id` y, opcionalmente, `reservation_id`) y publica `RideStarted` | `201 Created` / `401` / `403` / `404` / `409` / `503` |
| `GET` | `/rides/{ride_id}` | Consulta un viaje (propietario o `ADMIN`) | `200 OK` / `403` / `404` |
| `POST` | `/rides/{ride_id}/finish` | Finaliza el viaje en `destination_zone_id`, calcula duración y coste y publica `RideFinished` | `200 OK` / `409` |
| `POST` | `/rides/retry-releases` | Reintenta liberar los vehículos de viajes finalizados mientras Disponibilidad no respondía (lo llama `reservation-expiration-lambda` cada minuto) | `200 OK` |

## Tolerancia a Fallos
- **Reintentos controlados:** hasta 3 intentos con espera creciente hacia Disponibilidad y Reservas, solo ante errores de conexión.
- **Finalizar siempre es posible:** si Disponibilidad no responde al finalizar, el viaje se cierra igualmente con `vehicle_released=false` y la liberación se reintenta después con `/rides/retry-releases`.
- **Inicio sin reserva con Reservas caído:** si no se puede comprobar si el usuario tiene una reserva activa, se registra un aviso y el viaje continúa.

## Variables de Entorno

| Variable | Descripción | Valor por defecto |
| :--- | :--- | :--- |
| `AVAILABILITY_URL` | URL de `availability-service` | `http://availability-service:8002` |
| `RESERVATIONS_URL` | URL de `reservations-service` | `http://reservations-service:8011` |
| `JWT_SECRET` | Clave para validar los tokens (la misma que `identity-service`) | Valor de desarrollo |
| `RIDE_UNLOCK_FEE` | Tarifa fija de desbloqueo (€) | `1.0` |
| `RIDE_PRICE_PER_MINUTE` | Precio por minuto iniciado (€) | `0.15` |

## Eventos Emitidos (`urbanmove-events`)
- **`RideStarted`** y **`RideFinished`**:
  ```json
  {
  "ride_id": "7cab042a-...",
  "user_id": "3f2b9c1e-...",
  "vehicle_id": "veh-01",
  "reservation_id": "72b0d74b-...",
  "origin_zone_id": "ZONA-2",
  "destination_zone_id": "ZONA-3",
  "duration_minutes": 9.5,
  "cost": 2.5,
  "status": "FINISHED"
  }
  ```
  En `RideStarted`, `destination_zone_id`, `duration_minutes` y `cost` van a `null`.

## Ejecución de Tests
```bash
python -m unittest discover -s services/rides -p "test_*.py"
```