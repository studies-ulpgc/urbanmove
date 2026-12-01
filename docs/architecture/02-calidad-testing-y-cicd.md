[← Volver al README Principal](../../README.md)

# 02 — Calidad de Software, Testing y Pipeline CI/CD

## Tabla de Contenidos
1. [Estrategia Global de Calidad y Pruebas](#1-estrategia-global-de-calidad-y-pruebas)
2. [Inventario de Suites de Pruebas Implementadas](#2-inventario-de-suites-de-pruebas-implementadas)
3. [Análisis Estático y Formato con Ruff](#3-análisis-estático-y-formato-con-ruff)
4. [Verificación de Resiliencia y Dead-Letter Queues (DLQ)](#4-verificación-de-resiliencia-y-dead-letter-queues-dlq)
5. [Pipeline de Integración Continua (GitHub Actions)](#5-pipeline-de-integración-continua-github-actions)

---

## 1. Estrategia Global de Calidad y Pruebas

Para garantizar que la evolución independiente de cada microservicio no introduzca regresiones en los contratos REST ni en los flujos orientados a eventos, **UrbanMove** aplica una estrategia de verificación en tres niveles:

1. **Pruebas Unitarias y de API en Aislamiento (`unittest` + FastAPI `TestClient`):** Cada microservicio ejecuta sus pruebas sobre bases de datos **SQLite en memoria** (`StaticPool`), sustituyendo las llamadas a AWS SNS y servicios externos mediante dobles de prueba (*fakes* / `unittest.mock`), lo que permite validar reglas de negocio, códigos HTTP (`200`, `201`, `404`, `409`, `422`) y emisión de eventos en milisegundos.
2. **Pruebas de Funciones Serverless (`lambdas/*/test_*.py`):** Verifican el desempaquetado de registros SNS-en-SQS, el filtrado por `event_type`, la idempotencia ante eventos duplicados (`event_id` repetido) y las llamadas HTTP salientes hacia los microservicios destino.
3. **Pruebas de Integración End-to-End en LocalStack:** Validación real sobre contenedores Docker con PostgreSQL 16 y LocalStack (`SNS` $\rightarrow$ `SQS` $\rightarrow$ `Lambda` $\rightarrow$ `FastAPI`), incluyendo pruebas de fallo controlado hacia colas de mensajes muertos (`DLQ`).

---

## 2. Inventario de Suites de Pruebas Implementadas

Todas las pruebas se ejecutan de forma automatizada mediante [`test.bat`](../../test.bat) en entorno local y en cada *push* dentro de GitHub Actions:

| Módulo / Servicio | Fichero de Tests | Ámbito de Verificación Principal |
| :--- | :--- | :--- |
| **`shared`** | [`shared/test_shared.py`](../../shared/test_shared.py) | Construcción de sobres de eventos (`SnsEventPublisher`), propagación de `correlation_id`, fábrica FastAPI y utilidades Lambda. |
| **`inventory-service`** | [`services/inventory/test_inventory.py`](../../services/inventory/test_inventory.py) | Alta de vehículos, consulta por filtros, actualización de estado/zona y publicación de `VehicleCreated` / `VehicleStatusChanged`. |
| **`availability-service`** | [`services/availability/test_availability.py`](../../services/availability/test_availability.py) | Consulta de disponibilidad, bloqueo exclusivo (`lock`), control de conflicto (`409 Conflict` ante doble bloqueo) y liberación (`release`). |
| **`telemetry-service`** | [`services/telemetry/test_telemetry.py`](../../services/telemetry/test_telemetry.py) | Registro de lecturas IoT, umbral de batería crítica (`< 20%`) y publicación automática de `VehicleBatteryLow`. |
| **`incidents-service`** | [`services/incidents/test_incidents.py`](../../services/incidents/test_incidents.py) | Apertura de incidencias por severidad (`LOW`, `MEDIUM`, `HIGH`), resolución (`resolve`) y publicación de `IncidentReported` / `IncidentResolved`. |
| **`maintenance-service`** | [`services/maintenance/test_maintenance.py`](../../services/maintenance/test_maintenance.py) | Creación de órdenes `RECHARGE` y `REPAIR`, bloqueo coordinado con `availability`/`inventory` y reincorporación al completar orden. |
| **`relocation-service`** | [`services/relocation/test_relocation.py`](../../services/relocation/test_relocation.py) | Creación de órdenes de traslado entre zonas, máquina de estados (`PENDING` $\rightarrow$ `ASSIGNED` $\rightarrow$ `IN_PROGRESS` $\rightarrow$ `COMPLETED`). |
| **`acquisitions-service`** | [`services/acquisitions/test_acquisitions.py`](../../services/acquisitions/test_acquisitions.py) | Registro de lotes de compra, creación múltiple de vehículos en `inventory-service` y publicación de `VehiclePurchased`. |
| **`maintenance-detection-lambda`** | [`lambdas/maintenance_detection/test_lambda.py`](../../lambdas/maintenance_detection/test_lambda.py) | Procesamiento de `VehicleBatteryLow` e `IncidentReported`, deduplicación por `event_id` y creación de órdenes en `maintenance-service`. |
| **`relocation-lambda`** | [`lambdas/relocation/test_lambda.py`](../../lambdas/relocation/test_lambda.py) | Procesamiento de `DemandHotspotDetected`, validación de zonas origen/destino e invocación a `relocation-service`. |

---

## 3. Análisis Estático y Formato con Ruff

El proyecto utiliza **Ruff** como linter ultrarrápido de Python para asegurar homogeneidad de estilo entre todos los miembros del equipo:
- **Reglas activas:** Detección de errores sintácticos y variables sin usar (`E`, `F`), ordenación estandarizada de bloques de importación (`I001` — *isort*) y modernización de sintaxis Python 3.11+ (`UP`).
- **Ejecución local automática:** El script [`test.bat`](../../test.bat) ejecuta `.venv\Scripts\ruff.exe check --fix shared/ services/ lambdas/` antes de lanzar las pruebas unitarias.

---

## 4. Verificación de Resiliencia y Dead-Letter Queues (DLQ)

Se ha verificado el comportamiento ante fallos mediante pruebas controladas en LocalStack:

1. **Deduplicación / Idempotencia en Lambdas:** Al reenviar un mensaje con un `event_id` ya procesado (`evt-test-300`), la Lambda detecta la repetición, registra la omisión en CloudWatch Logs (`/aws/lambda/...`) y evita crear órdenes duplicadas en PostgreSQL.
2. **Enrutamiento a DLQ ante Mensajes Corruptos:** Al inyectar un *payload* malformado en `maintenance-queue`, la función falla de forma controlada, agota los reintentos configurados en la política de SQS y el mensaje queda retenido en **`maintenance-dlq`**, preservando la disponibilidad del consumidor para los mensajes válidos posteriores.

---

## 5. Pipeline de Integración Continua (GitHub Actions)

El flujo definido en [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) automatiza la validación de cada cambio integrado en `main` y `develop`:

```mermaid
flowchart LR
Trigger["Push / PR<br/>(main, develop)"] --> Job1["Job 1: lint-and-test<br/>(Ubuntu + Python 3.11)"]
Job1 --> Ruff["ruff check<br/>shared/ services/ lambdas/"]
Ruff --> Tests["unittest discover<br/>(shared + 7 services + 2 lambdas)"]
Tests --> Zip["Empaquetado .zip<br/>de artefactos Lambda (dist/)"]
Zip --> Job2["Job 2: build-docker<br/>(Docker Buildx)"]
Job2 --> Images["Construcción de las 7 imágenes<br/>Docker de microservicios"]
```

---

## Documentación Relacionada

- [← Volver al README Principal](../../README.md)
- [← 01 - Arquitectura Cloud, AWS y Flujos Asíncronos](./01-arquitectura-y-aws.md)
- [03 - Data Lake y Modelado de Data Marts →](./03-data-lake-y-data-marts.md)