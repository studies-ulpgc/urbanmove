[← Volver al README Principal](../../README.md)

# 01 — Arquitectura Cloud, Infraestructura AWS y Flujos Asíncronos

## Tabla de Contenidos
1. [Visión General de la Arquitectura](#1-visión-general-de-la-arquitectura)
2. [Núcleo Compartido (`shared/`) y Diseño Interno de Microservicios](#2-núcleo-compartido-shared-y-diseño-interno-de-microservicios)
3. [Topología AWS / LocalStack (SNS, SQS, DLQ, Lambda y S3)](#3-topología-aws--localstack-sns-sqs-dlq-lambda-y-s3)
4. [Flujos de Comunicación Síncronos y Asíncronos](#4-flujos-de-comunicación-síncronos-y-asíncronos)
5. [Esquemas de Infraestructura AWS (Espacio Reservado)](#5-esquemas-de-infraestructura-aws-espacio-reservado)
6. [Tabla de Trazabilidad en el Código Fuente](#6-tabla-de-trazabilidad-en-el-código-fuente)

---

## 1. Visión General de la Arquitectura

**UrbanMove** adopta una arquitectura distribuida híbrida que combina **microservicios REST independientes** para operaciones síncronas con una **arquitectura orientada a eventos (*Event-Driven Architecture*)** sobre servicios gestionados de AWS (emulados localmente mediante **LocalStack**) para desacoplar reacciones de negocio, procesamiento *serverless* y alimentación del Data Lake.

Los cuatro pilares arquitectónicos del sistema son:
1. **Aislamiento de Datos (*Database-per-Service*):** Cada microservicio posee su propia base de datos lógica en **PostgreSQL 16** (`inventory_db`, `availability_db`, `telemetry_db`, `incidents_db`, `maintenance_db`, `relocation_db`, `acquisitions_db`), inicializadas en [`infrastructure/postgres-init.sql`](../../infrastructure/postgres-init.sql). Ningún servicio accede directamente a las tablas de otro.
2. **Desacoplamiento mediante Pub/Sub (SNS $\rightarrow$ SQS):** Los productores publican eventos de dominio en un único tópico central (**`urbanmove-events`**). Cada consumidor interesado dispone de su propia cola **SQS** dedicada, permitiendo añadir nuevos suscriptores (como el Data Lake) sin modificar los servicios emisores.
3. **Procesamiento Serverless con AWS Lambda:** Las reacciones automatizadas (detección de mantenimiento preventivo/correctivo y generación de órdenes de recolocación) se ejecutan en funciones **AWS Lambda (Python 3.11)** disparadas por *Event Source Mappings* desde SQS.
4. **Resiliencia y Tolerancia a Fallos (DLQ + Idempotencia):** Todas las colas SQS disponen de políticas de reintento (`maxReceiveCount`) asociadas a una **Dead-Letter Queue (DLQ)**, y todas las Lambdas registran los `event_id` procesados para garantizar idempotencia ante entregas *at-least-once*.

---

## 2. Núcleo Compartido (`shared/`) y Diseño Interno de Microservicios

Para evitar duplicación de código manteniendo el desacoplamiento total entre contenedores (cada servicio conserva su propio `requirements.txt` y `Dockerfile`), el paquete [`shared/`](../../shared/) proporciona utilidades transversales:

| Módulo en `shared/` | Responsabilidad Técnica |
| :--- | :--- |
| **`app_factory.py`** | Fábrica estándar de aplicaciones **FastAPI** con configuración CORS, *healthcheck* (`GET /health`) y manejo uniforme de ciclo de vida. |
| **`database.py`** | Gestión de motores SQLAlchemy, sesiones transaccionales (`get_db`) y clase base declarativa `Base`. |
| **`events.py`** | Implementación de `SnsEventPublisher`, que envuelve cada evento con metadatos estándar (`event_id`, `timestamp`, `source`, `event_type`, `schema_version`, `correlation_id`, `payload`). |
| **`lambda_utils.py`** | Utilidades para funciones Lambda: parseo de mensajes anidados SNS $\rightarrow$ SQS, control de idempotencia en memoria/persistencia y cliente HTTP con propagación de `correlation_id`. |
| **`testing.py`** | *Fixtures* y utilidades de apoyo para pruebas unitarias e integración con SQLite en memoria y *fakes* de SNS/HTTP. |

### Estructura Interna Estándar de Cada Microservicio

Todos los servicios de flota siguen exactamente la misma arquitectura en capas:
- **`main.py`:** Definición de rutas HTTP FastAPI, códigos de estado y validación de entrada/salida.
- **`schemas.py`:** Esquemas **Pydantic** para validación estricta de peticiones (*requests*) y respuestas (*responses*).
- **`models.py`:** Entidades relacionales **SQLAlchemy** y enumerados de estado.
- **`repository.py`:** Encapsulación de consultas y transacciones contra PostgreSQL.
- **`service.py`:** Lógica de negocio, llamadas REST a servicios vecinos y emisión de eventos SNS.
- **`test_*.py`:** Suite de pruebas unitarias y de endpoints con `TestClient`.

---

## 3. Topología AWS / LocalStack (SNS, SQS, DLQ, Lambda y S3)

Al arrancar el contenedor `urbanmove-aws` (LocalStack), el script [`infrastructure/init-aws.sh`](../../infrastructure/init-aws.sh) aprovisiona automáticamente toda la infraestructura cloud:

### 3.1. Recursos de Mensajería y Almacenamiento

| Tipo de Recurso AWS | Nombre del Recurso | Rol en la Arquitectura | Estado |
| :--- | :--- | :--- | :---: |
| **SNS Topic** | `urbanmove-events` | Bus central de eventos de dominio publicados por los microservicios. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **SQS Queue** | `maintenance-queue` | Recibe eventos de `urbanmove-events` para disparar `maintenance-detection-lambda`. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **SQS DLQ** | `maintenance-dlq` | Almacena mensajes fallidos de `maintenance-queue` tras agotar reintentos. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **SQS Queue** | `relocation-queue` | Recibe eventos de demanda para disparar `relocation-lambda`. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **SQS DLQ** | `relocation-dlq` | Almacena mensajes fallidos de `relocation-queue` tras agotar reintentos. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **SQS Queue** | `datalake-ingestion-queue` | Suscrita a `urbanmove-events` para capturar **todos** los eventos hacia el Data Lake. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **SQS DLQ** | `datalake-dlq` | Cola de mensajes muertos para fallos en la ingesta analítica. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **S3 Bucket** | `urbanmove-datalake` | Almacenamiento crudo (*raw zone*) particionado para analítica y Data Marts. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |

### 3.2. Funciones AWS Lambda Desplegadas

| Función Lambda | Runtime | Origen de Eventos | Variables de Entorno | Estado |
| :--- | :---: | :--- | :--- | :---: |
| **`maintenance-detection-lambda`** | `python3.11` | `maintenance-queue` | `MAINTENANCE_URL=http://maintenance-service:8005` | ![Activa](https://img.shields.io/badge/Activa-brightgreen?style=flat-square) |
| **`relocation-lambda`** | `python3.11` | `relocation-queue` | `RELOCATION_URL=http://relocation-service:8006` | ![Activa](https://img.shields.io/badge/Activa-brightgreen?style=flat-square) |
| **`analytics-ingestion`** | `python3.11` | `datalake-ingestion-queue` | `DATALAKE_BUCKET=urbanmove-datalake` | *Pendiente integración* |
| **`data-mart-builder`** | `python3.11` | S3 / EventBridge | `ANALYTICS_DB_URL` | *Pendiente integración* |
| **`reservation-expiration`** | `python3.11` | EventBridge Schedule | `RESERVATIONS_URL`, `AVAILABILITY_URL` | *Pendiente integración* |

---

## 4. Flujos de Comunicación Síncronos y Asíncronos

### 4.1. Flujo Asíncrono de Mantenimiento Preventivo y Correctivo

[TRIPLE COMILLAS]mermaid
sequenceDiagram
autonumber
participant Prod as Telemetry (:8003) /<br/>Incidents (:8004)
participant SNS as SNS Topic<br/>(urbanmove-events)
participant SQS as SQS Queue<br/>(maintenance-queue)
participant LMD as Lambda<br/>(maintenance-detection)
participant MNT as Maintenance Service<br/>(:8005)
participant AVA as Availability (:8002) &<br/>Inventory (:8001)

    Prod->>SNS: Publica VehicleBatteryLow o IncidentReported<br/>(con correlation_id)
    SNS->>SQS: Fan-out del mensaje JSON
    SQS->>LMD: Invoca lambda_handler(Records)
    LMD->>LMD: Verifica idempotencia (event_id)
    LMD->>MNT: POST /maintenance-orders (RECHARGE / REPAIR)
    MNT->>AVA: PATCH /vehicles/{id}/lock & /status (MAINTENANCE)
    MNT->>SNS: Publica MaintenanceOrderCreated
    MNT-->>LMD: HTTP 201 Created
[TRIPLE COMILLAS]

### 4.2. Flujo de Tolerancia a Fallos con Dead-Letter Queue (DLQ)

Cuando un mensaje contiene un JSON malformado o el microservicio destino no responde tras los intentos configurados en la *RedrivePolicy* de SQS:
1. SQS reintenta la entrega a la función Lambda tras expirar el `VisibilityTimeout`.
2. Al alcanzarse el umbral `maxReceiveCount`, LocalStack/AWS mueve automáticamente el mensaje original a la cola **`*-dlq`** correspondiente sin bloquear el procesamiento del resto de eventos.
3. El equipo de operaciones puede inspeccionar o reinyectar los mensajes desde la DLQ una vez resuelta la incidencia.

---

## 5. Esquemas de Infraestructura AWS (Espacio Reservado)

> [!IMPORTANT]
> **Pendiente de cierre tras integración final:** Una vez incorporados los servicios de usuarios/viajes y la Lambda de ingesta al Data Lake, se añadirán aquí los diagramas definitivos en formato imagen/vectorial.

- **Esquema 1 — Arquitectura de Despliegue en AWS (`../diagrams/aws-infrastructure.png`):** *(Hueco reservado para diagrama de red, contenedores, RDS PostgreSQL, SNS, SQS/DLQ, Lambda y S3).*
- **Esquema 2 — Topología de Suscripciones y Data Lake (`../diagrams/aws-event-flows.png`):** *(Hueco reservado para diagrama detallado de enrutamiento de eventos y particionado en S3).*

---

## 6. Tabla de Trazabilidad en el Código Fuente

| Componente | Fichero en el Repositorio | Descripción |
| :--- | :--- | :--- |
| Orquestación de contenedores | [`infrastructure/docker-compose.yml`](../../infrastructure/docker-compose.yml) | Definición de servicios, redes, puertos y dependencias de arranque. |
| Provisionamiento AWS / LocalStack | [`infrastructure/init-aws.sh`](../../infrastructure/init-aws.sh) | Creación automática de SNS, SQS, DLQs, S3 y despliegue de Lambdas. |
| Inicialización PostgreSQL | [`infrastructure/postgres-init.sql`](../../infrastructure/postgres-init.sql) | Creación de las bases de datos independientes por microservicio. |
| Publicador SNS estandarizado | [`shared/events.py`](../../shared/events.py) | Construcción del sobre de eventos con `event_id` y `correlation_id`. |
| Utilidades comunes de Lambdas | [`shared/lambda_utils.py`](../../shared/lambda_utils.py) | Desempaquetado de eventos SNS/SQS e idempotencia. |

---

## Documentación Relacionada

- [← Volver al README Principal](../../README.md)
- [02 - Calidad, Testing y Pipeline CI/CD →](./02-calidad-testing-y-cicd.md)
- [03 - Data Lake y Modelado de Data Marts →](./03-data-lake-y-data-marts.md)
- [Contratos de Eventos e Idempotencia →](../event-contracts/contratos-de-eventos.md)