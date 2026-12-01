[← Volver al README Principal](../../README.md)

# Relocation Lambda

Función serverless (**AWS Lambda · Python 3.11**) encargada de automatizar la creación de órdenes de redistribución logística de vehículos cuando se detecta desequilibrio de oferta y demanda entre zonas urbanas.

- **Nombre en AWS / LocalStack:** `relocation-lambda`
- **Disparador (Event Source):** Cola SQS `relocation-queue` (suscrita al tópico SNS `urbanmove-events`)
- **Cola de Mensajes Muertos (DLQ):** `relocation-dlq`
- **Servicio Destino:** `relocation-service` (`http://relocation-service:8006`)

## Estructura del Módulo
- `handler.py`: Punto de entrada `lambda_handler(event, context)`, extracción del sobre SNS-en-SQS mediante `shared/lambda_utils.py`, verificación de idempotencia por `event_id` y llamada HTTP `POST /relocation-orders`.
- `requirements.txt`: Dependencias empaquetadas junto con `shared/`.
- `test_lambda.py`: Suite de pruebas unitarias (validación de zonas, idempotencia y llamadas HTTP).

## Eventos Procesados

| `event_type` Recibido | Campos Clave del `payload` | Acción Ejecutada |
| :--- | :--- | :--- |
| **`DemandHotspotDetected`** | `vehicle_id`, `excess_zone`, `deficit_zone` | Crea una orden `PENDING` en `relocation-service` (`from_zone = excess_zone`, `to_zone = deficit_zone`). |

## Garantías de Resiliencia
1. **Idempotencia:** Descarta eventos repetidos comprobando `event_id` antes de generar traslados duplicados.
2. **Trazabilidad:** Reenvía `X-Correlation-ID` hacia `relocation-service` para mantener la traza completa de la operación.
3. **Tolerancia a Fallos:** Derivación automática a `relocation-dlq` si el evento es inválido o el servicio destino no responde tras agotar reintentos.

## Ejecución de Tests
```bash
python -m unittest discover -s lambdas/relocation -p "test_*.py"
```