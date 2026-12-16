[← Volver al README Principal](../../README.md)

# Reservations Service (`:8011`)

Microservicio responsable del ciclo de vida de las reservas de vehículos: crear, confirmar, cancelar, usar al iniciar un viaje y caducar. Garantiza que un vehículo no pueda reservarse por dos usuarios a la vez, bloqueándolo en `availability-service`.

- **Swagger UI:** [http://localhost:8011/docs](http://localhost:8011/docs)
- **Base de datos:** `reservations_db` (Tabla `reservations`)
- **Puerto local:** `8011`

## Estructura del Servicio
- `main.py`: Endpoints REST y autenticación `Bearer` (JWT).
- `service.py`: Reglas de negocio, transiciones de estado, plazos de caducidad y publicación de eventos.
- `gateway.py`: Cliente HTTP hacia `availability-service` (`lock` / `release`) con reintentos controlados.
- `security.py`: Validación local del JWT emitido por `identity-service`.
- `repository.py`: Persistencia en PostgreSQL y búsqueda de reservas activas y vencidas.
- `models.py`: Entidad `Reservation` y enumerado `ReservationStatus`.
- `schemas.py`: Esquemas Pydantic de creación, uso y respuesta.
- `test_reservations.py`: Suite de pruebas unitarias.

## Ciclo de Vida de una Reserva

| Estado | Significado | Siguiente estado posible |
| :--- | :--- | :--- |
| `PENDING` | Creada; el vehículo queda bloqueado. Hay `RESERVATION_TTL_MINUTES` para confirmarla. | `CONFIRMED`, `CANCELLED`, `EXPIRED` |
| `CONFIRMED` | Confirmada. Hay `RESERVATION_PICKUP_MINUTES` para iniciar el viaje. | `USED`, `CANCELLED`, `EXPIRED` |
| `USED` | Se ha iniciado un viaje con ella (lo marca `rides-service`). No caduca. | — |
| `CANCELLED` | Cancelada por el usuario; el vehículo se libera. | — |
| `EXPIRED` | Vencida sin confirmar o sin iniciar el viaje; el vehículo se libera. | — |

**Reglas:** un usuario solo puede tener una reserva activa (`PENDING` o `CONFIRMED`) y un vehículo solo puede estar en una reserva activa.

## Endpoints REST

| Método | Ruta | Descripción | Respuesta |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Comprobación de estado del contenedor | `200 OK` |
| `POST` | `/reservations` | Reserva un vehículo (lo bloquea en Disponibilidad) y publica `VehicleReserved` | `201 Created` / `401` / `404` / `409` / `503` |
| `GET` | `/reservations/active` | Devuelve la reserva activa del usuario del token | `200 OK` / `404` |
| `GET` | `/reservations/{reservation_id}` | Consulta una reserva (propietario o `ADMIN`) | `200 OK` / `403` / `404` |
| `POST` | `/reservations/{reservation_id}/confirm` | Confirma una reserva `PENDING` y abre el plazo de recogida | `200 OK` / `409` |
| `POST` | `/reservations/{reservation_id}/cancel` | Cancela una reserva activa, libera el vehículo y publica `ReservationCancelled` | `200 OK` / `409` |
| `POST` | `/reservations/{reservation_id}/use` | Marca como `USED` una reserva `CONFIRMED` del mismo vehículo (lo llama `rides-service`) | `200 OK` / `409` |
| `POST` | `/reservations/expire-overdue` | Caduca las reservas vencidas, libera sus vehículos y publica `ReservationExpired` (lo llama `reservation-expiration-lambda` cada minuto) | `200 OK` |

## Tolerancia a Fallos
- **Reintentos controlados hacia Disponibilidad:** hasta 3 intentos con espera creciente, solo ante errores de conexión (`ConnectError`, `ConnectTimeout`). Si no responde, se devuelve `503` y **no se guarda la reserva**.
- **Caducidad segura:** si al caducar no se puede liberar el vehículo, la reserva no se marca `EXPIRED` y se reintenta en la siguiente ejecución de la Lambda. Así nunca queda una reserva caducada con el vehículo bloqueado.

## Variables de Entorno

| Variable | Descripción | Valor por defecto |
| :--- | :--- | :--- |
| `AVAILABILITY_URL` | URL de `availability-service` | `http://availability-service:8002` |
| `JWT_SECRET` | Clave para validar los tokens (la misma que `identity-service`) | Valor de desarrollo |
| `RESERVATION_TTL_MINUTES` | Minutos para confirmar una reserva | `10` |
| `RESERVATION_PICKUP_MINUTES` | Minutos para iniciar el viaje tras confirmar | `60` |

## Eventos Emitidos (`urbanmove-events`)
- **`VehicleReserved`**, **`ReservationCancelled`** y **`ReservationExpired`**:
  ```json
  {
  "reservation_id": "72b0d74b-...",
  "user_id": "3f2b9c1e-...",
  "vehicle_id": "veh-01",
  "zone_id": "ZONA-2",
  "status": "PENDING"
  }
  ```

## Ejecución de Tests
```bash
python -m unittest discover -s services/reservations -p "test_*.py"
```