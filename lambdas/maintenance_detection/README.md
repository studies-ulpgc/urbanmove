[← Volver al README Principal](../../README.md)

# Maintenance Detection Lambda

Función serverless (**AWS Lambda · Python 3.11**) encargada de reaccionar de forma asíncrona ante alertas de batería crítica o averías reportadas, generando automáticamente las órdenes correspondientes en el taller.

- **Nombre en AWS / LocalStack:** `maintenance-detection-lambda`
- **Disparador (Event Source):** Cola SQS `maintenance-queue` (suscrita al tópico SNS `urbanmove-events`)
- **Cola de Mensajes Muertos (DLQ):** `maintenance-dlq`
- **Servicio Destino:** `maintenance-service` (`http://maintenance-service:8005`)

## Estructura del Módulo
- `handler.py`: Punto de entrada `lambda_handler(event, context)`, parseo de mensajes SNS-en-SQS mediante `shared/lambda_utils.py`, control de idempotencia por `event_id` y llamada HTTP `POST /maintenance-orders`.
- `requirements.txt`: Dependencias empaquetadas junto con `shared/`.
- `test_lambda.py`: Suite de pruebas unitarias (procesamiento de eventos, filtrado y deduplicación).

## Eventos Procesados

| `event_type` Recibido | Origen | Tipo de Orden Creada (`order_type`) | Motivo Generado |
| :--- | :--- | :---: | :--- |
| **`VehicleBatteryLow`** | `telemetry-service` | `RECHARGE` | Nivel de batería por debajo del umbral crítico (`< 20%`). |
| **`IncidentReported`** | `incidents-service` | `REPAIR` | Avería o incidencia reportada sobre el vehículo. |

## Garantías de Resiliencia
1. **Idempotencia:** Antes de invocar `POST /maintenance-orders`, verifica que el `event_id` no haya sido procesado previamente, evitando órdenes duplicadas ante reintentos de SQS.
2. **Trazabilidad:** Propaga la cabecera `X-Correlation-ID` original en la petición hacia `maintenance-service`.
3. **Tolerancia a Fallos:** Los mensajes malformados o fallos persistentes agotan los reintentos de `maintenance-queue` y se derivan automáticamente a `maintenance-dlq`.

## Ejecución de Tests
```bash
python -m unittest discover -s lambdas/maintenance_detection -p "test_*.py"
```
