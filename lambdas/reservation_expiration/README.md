[← Volver al README Principal](../../README.md)

# Reservation Expiration Lambda

Función serverless (**AWS Lambda · Python 3.11**) que se ejecuta periódicamente para caducar las reservas vencidas y reintentar la liberación de vehículos pendientes.

- **Nombre en AWS / LocalStack:** `reservation-expiration-lambda`
- **Disparador:** regla de EventBridge `reservation-expiration-schedule` (`rate(1 minute)`)
- **Servicios destino:** `reservations-service` (`http://reservations-service:8011`) y `rides-service` (`http://rides-service:8012`)

## Estructura del Módulo
- `handler.py`: punto de entrada `lambda_handler(event, context)`. Llama a los dos endpoints usando el cliente HTTP compartido de `shared/lambda_utils.py`.
- `test_reservation_expiration_lambda.py`: pruebas unitarias con un cliente HTTP falso.

## Acciones en cada ejecución

| Llamada | Servicio | Efecto |
| :--- | :--- | :--- |
| `POST /reservations/expire-overdue` | Reservas | Marca como `EXPIRED` las reservas `PENDING` sin confirmar a tiempo y las `CONFIRMED` sin viaje iniciado, libera sus vehículos y publica `ReservationExpired`. |
| `POST /rides/retry-releases` | Viajes | Reintenta liberar en Disponibilidad los vehículos de viajes finalizados mientras Disponibilidad no respondía. |

## Garantías de Resiliencia
1. **Llamadas independientes:** si un servicio no responde, se registra un aviso y se continúa con el otro.
2. **Reintento natural:** no reintenta dentro de la misma ejecución; la siguiente ejecución (un minuto después) vuelve a intentarlo.
3. **Idempotencia:** ejecutar la Lambda varias veces es seguro; si no hay nada vencido o pendiente, los servicios no hacen cambios.
4. **Trazabilidad:** cada ejecución genera un `X-Correlation-ID` con prefijo `expiration-` que se envía a ambos servicios.

## Ejecución de Tests
```bash
cd lambdas/reservation_expiration
python -m unittest discover -p "test_*.py"
```