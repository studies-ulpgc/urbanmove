<div align="center">

<img src="docs/diagrams/ulpgc.png" alt="Escudo ULPGC" width="180" />

### UNIVERSIDAD DE LAS PALMAS DE GRAN CANARIA
**Grado en Ingeniería Informática — Asignatura: Computación en la Nube**  
*Curso Académico 2026/2027*

---

<h1>UrbanMove</h1>

<p>
  <strong>Plataforma distribuida de micromovilidad urbana orientada a eventos para la gestión integral de flota, reservas, viajes en tiempo real y analítica de datos sobre arquitectura Cloud / AWS.</strong>
</p>

<p>
  Desarrollado por:
  <a href="https://github.com/studies-ulpgc"><strong>Dácil Santana Ortega</strong></a>,
  <a href="https://github.com/AliciaM05"><strong>Alicia María Rodríguez Trujillo</strong></a> y
  <a href="https://github.com/kilian2113"><strong>Kilian Santana Delgado</strong></a>
</p>

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white)
![Angular](https://img.shields.io/badge/Angular-18+-DD0031?style=flat-square&logo=angular&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![AWS / LocalStack](https://img.shields.io/badge/AWS_%2F_LocalStack-SNS_%7C_SQS_%7C_Lambda_%7C_S3-FF9900?style=flat-square&logo=amazonaws&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/CI-GitHub_Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white)
![Ruff](https://img.shields.io/badge/Linter-Ruff-D7FF64?style=flat-square&logo=ruff&logoColor=white)

---

</div>

## Índice de Contenidos

1. [Resumen y Objetivos del Proyecto](#1-resumen-y-objetivos-del-proyecto)
2. [Estado de Implementación por Dominios](#2-estado-de-implementación-por-dominios)
3. [Arquitectura General y Esquemas AWS](#3-arquitectura-general-y-esquemas-aws)
4. [Catálogo de Microservicios, Lambdas y Frontends](#4-catálogo-de-microservicios-lambdas-y-frontends)
5. [Requisitos, Configuración y Ejecución](#5-requisitos-configuración-y-ejecución)
6. [Recorrido Funcional y Verificación End-to-End](#6-recorrido-funcional-y-verificación-end-to-end)
7. [Estructura del Repositorio](#7-estructura-del-repositorio)
8. [Batería de Pruebas, Linting y CI/CD](#8-batería-de-pruebas-linting-y-cicd)
9. [Documentación Técnica Detallada](#9-documentación-técnica-detallada)
10. [Equipo y Declaración de Uso de IA](#10-equipo-y-declaración-de-uso-de-ia)

---

## 1. Resumen y Objetivos del Proyecto

**UrbanMove** es una plataforma distribuida de gestión de vehículos de movilidad personal (patinetes y bicicletas eléctricas) diseñada bajo principios de **arquitectura de microservicios**, **comunicación orientada a eventos (*Event-Driven Architecture*)** y **despliegue en la nube (AWS)**.

El sistema desacopla las operaciones críticas de la flota, la experiencia de alquiler de los usuarios y la explotación analítica mediante mensajería asíncrona (**SNS + SQS + Dead-Letter Queues**), funciones serverless (**AWS Lambda**) y almacenamiento analítico (**S3 Data Lake + Data Marts**), todo ello reproducible localmente mediante **Docker Compose** y **LocalStack**.

| Objetivo Arquitectónico | Implementación en UrbanMove |
| :--- | :--- |
| **Desacoplamiento y Escalabilidad** | Microservicios independientes con **FastAPI** y patrón *Database-per-Service* sobre **PostgreSQL**. |
| **Comunicación Orientada a Eventos** | Publicación estandarizada (`shared/events.py`) hacia el tópico **SNS `urbanmove-events`** con trazabilidad mediante `correlation_id`. |
| **Procesamiento Serverless y Resiliencia** | Consumidores **AWS Lambda** disparados por colas **SQS** con idempotencia por `event_id` y **Dead-Letter Queues (DLQ)** ante fallos. |
| **Control de Concurrencia** | Bloqueo optimista/pesimista en `availability-service` (`409 Conflict`) para evitar doble reserva o retirada simultánea de vehículos. |
| **Data Lake y Analítica** | Ingesta automática de eventos hacia **S3 (`urbanmove-datalake`)** y modelado dimensional en **Data Marts**. |
| **Calidad e Integración Continua** | Suite automatizada de tests unitarios y de integración (`unittest`), análisis estático con **Ruff** y pipeline en **GitHub Actions**. |

---

## 2. Estado de Implementación por Dominios

El desarrollo del sistema está dividido en **tres grandes dominios funcionales**:

| Dominio Funcional | Responsable | Componentes Incluidos | Estado Actual |
| :--- | :--- | :--- | :---: |
| **1. Flota, Operaciones, Mantenimiento e Infraestructura Base** | [**Dácil Santana Ortega**](https://github.com/studies-ulpgc) | 7 microservicios (`inventory`, `availability`, `telemetry`, `incidents`, `maintenance`, `relocation`, `acquisitions`), 2 Lambdas (`maintenance_detection`, `relocation`), Frontend Angular (`maintenance-app`), núcleo `shared/`, infraestructura Docker/LocalStack y CI/CD. | ![Completado](https://img.shields.io/badge/Completado-100%25-brightgreen?style=flat-square) |
| **2. Usuarios, Reservas, Viajes y Pagos** | [**Alicia María Rodríguez Trujillo**](https://github.com/AliciaM05) | Microservicios de usuarios, reservas y trayectos, Lambda `reservation_expiration` y aplicación cliente de usuario. | ![En desarrollo](https://img.shields.io/badge/En_desarrollo-Rama_funcional-yellow?style=flat-square) |
| **3. Data Lake, Analítica y Data Marts** | [**Kilian Santana Delgado**](https://github.com/kilian2113) & Equipo | Lambdas `analytics_ingestion` y `data_mart_builder`, servicio `analytics`, almacenamiento en S3 (`urbanmove-datalake`), Data Marts y dashboard analítico. | ![En desarrollo](https://img.shields.io/badge/En_desarrollo-Integración_pendiente-yellow?style=flat-square) |

---

## 3. Arquitectura General y Esquemas AWS

### 3.1. Diagrama de Arquitectura del Sistema

```mermaid
---
config:
  flowchart:
    curve: basis
    rankSpacing: 70
    nodeSpacing: 35
---
flowchart TB
    subgraph FE ["CAPA DE PRESENTACIÓN (FRONTENDS)"]
        direction LR
        FE_OPS["Angular: maintenance-app<br/>(Operaciones y Flota · :3002)"]
        FE_USR["Frontend Usuarios<br/>(Pendiente integración)"]
        FE_ANA["Frontend Analítica<br/>(Pendiente integración)"]
    end

    subgraph MS_FLEET ["DOMINIO FLOTA Y OPERACIONES (COMPLETADO)"]
        direction LR
        ACQ["acquisitions-service (:8007)"]
        INV["inventory-service (:8001)"]
        AVA["availability-service (:8002)"]
        TEL["telemetry-service (:8003)"]
        INC["incidents-service (:8004)"]
        MNT["maintenance-service (:8005)"]
        REL["relocation-service (:8006)"]
    end

    subgraph MS_OTHERS ["DOMINIOS USUARIOS Y ANALÍTICA (EN DESARROLLO)"]
        direction LR
        USR["users / reservations / rides<br/>(Pendiente merge)"]
        ANA["analytics-service<br/>(Pendiente merge)"]
    end

    subgraph AWS ["INFRAESTRUCTURA CLOUD / LOCALSTACK (:4566)"]
        direction TB
        SNS(("SNS Topic<br/>urbanmove-events"))
        SQS_MNT["SQS: maintenance-queue<br/>(+ maintenance-dlq)"]
        SQS_REL["SQS: relocation-queue<br/>(+ relocation-dlq)"]
        SQS_DL["SQS: datalake-ingestion-queue<br/>(+ datalake-dlq)"]
        L_MNT["Lambda:<br/>maintenance-detection-lambda"]
        L_REL["Lambda:<br/>relocation-lambda"]
        L_DL["Lambda:<br/>analytics-ingestion (Pendiente)"]
        S3[("S3 Bucket:<br/>urbanmove-datalake")]
    end

    DB[("PostgreSQL 16 (:5432)<br/>Bases de datos aisladas por servicio")]

    FE_OPS --> ACQ & INV & INC & MNT & REL
    ACQ -- "REST POST /vehicles" --> INV
    MNT -- "REST lock / release" --> AVA
    MNT -- "REST status" --> INV

    ACQ & INV & TEL & INC & MNT & REL -- "Publican eventos JSON" --> SNS
    USR -. "Eventos futuros" .-> SNS

    SNS --> SQS_MNT --> L_MNT -- "POST /maintenance-orders" --> MNT
    SNS --> SQS_REL --> L_REL -- "POST /relocation-orders" --> REL
    SNS --> SQS_DL --> L_DL -. "Ingesta Raw" .-> S3

    MS_FLEET <--> DB
    MS_OTHERS <-.-> DB
```

### 3.2. Esquemas de Infraestructura AWS (Despliegue y Flujos)

> [!NOTE]
> **Espacio reservado para diagramas de arquitectura AWS:** Una vez integrados los dominios de usuarios/viajes y Data Lake, se incorporarán aquí los diagramas finales de despliegue en AWS y flujos de mensajería.

| Esquema | Descripción | Estado |
| :--- | :--- | :---: |
| **Diagrama de Infraestructura Cloud (AWS)** | Topología de contenedores, RDS PostgreSQL, SNS, SQS + DLQ, Funciones Lambda y S3 Data Lake (`docs/assets/aws-infrastructure.png`). | *Pendiente de integración final* |
| **Diagrama de Flujos Event-Driven** | Secuencia detallada de eventos entre productores, colas SQS y consumidores serverless (`docs/assets/aws-event-flows.png`). | *Pendiente de integración final* |

---

## 4. Catálogo de Microservicios, Lambdas y Frontends

### 4.1. Microservicios Implementados (Dominio de Flota y Operaciones)

| Servicio | Puerto | Base de Datos | Eventos que Publica | Documentación |
| :--- | :---: | :--- | :--- | :---: |
| **`inventory-service`** | `8001` | `inventory_db` | `VehicleCreated`, `VehicleStatusChanged` | [Ver README](./services/inventory/README.md) |
| **`availability-service`** | `8002` | `availability_db` | *(Solo REST síncrono: bloqueo y liberación)* | [Ver README](./services/availability/README.md) |
| **`telemetry-service`** | `8003` | `telemetry_db` | `VehicleBatteryLow` | [Ver README](./services/telemetry/README.md) |
| **`incidents-service`** | `8004` | `incidents_db` | `IncidentReported`, `IncidentResolved` | [Ver README](./services/incidents/README.md) |
| **`maintenance-service`** | `8005` | `maintenance_db` | `MaintenanceOrderCreated`, `MaintenanceOrderCompleted` | [Ver README](./services/maintenance/README.md) |
| **`relocation-service`** | `8006` | `relocation_db` | `RelocationOrderCreated`, `RelocationOrderCompleted` | [Ver README](./services/relocation/README.md) |
| **`acquisitions-service`** | `8007` | `acquisitions_db` | `VehiclePurchased` | [Ver README](./services/acquisitions/README.md) |

### 4.2. Microservicios Implementados (Dominio de Usuarios, Reservas y Viajes)

| Servicio | Puerto | Base de Datos | Eventos que Publica | Documentación |
| :--- | :---: | :--- | :--- | :---: |
| **`profiles-service`** | `8008` | `profiles_db` | `UserRegistered` | [Ver README](./services/profiles/README.md) |
| **`identity-service`** | `8009` | `identity_db` | *(Solo REST: autenticación y emisión de JWT)* | [Ver README](./services/identity/README.md) |
| **`zones-service`** | `8010` | `zones_db` | *(Solo REST: catálogo de zonas)* | [Ver README](./services/zones/README.md) |
| **`reservations-service`** | `8011` | `reservations_db` | `VehicleReserved`, `ReservationCancelled`, `ReservationExpired` | [Ver README](./services/reservations/README.md) |
| **`rides-service`** | `8012` | `rides_db` | `RideStarted`, `RideFinished` | [Ver README](./services/rides/README.md) |

### 4.3. Microservicios Pendientes de Integración (Otros Dominios)

| Servicio | Dominio | Responsable | Estado |
| :--- | :--- | :--- | :---: |
| **`analytics-service`** | Analítica y Consulta de Data Marts | Kilian Santana Delgado | *En desarrollo* |

### 4.4. Funciones Serverless (AWS Lambda)

| Función Lambda | Cola SQS Disparadora | DLQ Asociada | Acción que Ejecuta | Estado |
| :--- | :--- | :--- | :--- | :---: |
| **`maintenance-detection-lambda`** | `maintenance-queue` | `maintenance-dlq` | Escucha `VehicleBatteryLow` e `IncidentReported` y crea automáticamente órdenes `RECHARGE` o `REPAIR` en `maintenance-service`. | ![Activa](https://img.shields.io/badge/Activa-100%25-brightgreen?style=flat-square) |
| **`relocation-lambda`** | `relocation-queue` | `relocation-dlq` | Escucha `DemandHotspotDetected` y crea órdenes de traslado entre zonas en `relocation-service`. | ![Activa](https://img.shields.io/badge/Activa-100%25-brightgreen?style=flat-square) |
| **`analytics-ingestion`** | `datalake-ingestion-queue` | `datalake-dlq` | Almacena todos los eventos de `urbanmove-events` en el bucket S3 `urbanmove-datalake`. | *En desarrollo* |
| **`data-mart-builder`** | Trigger programado / S3 | — | Transforma datos crudos del Data Lake hacia los Data Marts analíticos. | *En desarrollo* |
| **`reservation-expiration-lambda`** | EventBridge `rate(1 minute)` | — | Llama a `expire-overdue` (Reservas) y `retry-releases` (Viajes): caduca las reservas vencidas y libera los vehículos pendientes. | ![Activa](https://img.shields.io/badge/Activa-100%25-brightgreen?style=flat-square) |

### 4.5. Aplicaciones Frontend

| Aplicación | Tecnología | Puerto | Funcionalidad Principal | Estado |
| :--- | :--- | :---: | :--- | :---: |
| **`maintenance-app`** | Angular 18 (Standalone) | `3002` | Panel operativo: KPIs de flota, inventario, registro de compras, taller (retirar/reincorporar), flujo de recolocación y resolución de incidencias. | ![Activa](https://img.shields.io/badge/Activa-100%25-brightgreen?style=flat-square) |
| **App Usuarios / Analítica** | Angular / Web | — | Portal de alquiler de usuarios y cuadros de mando analíticos. | *Pendiente* |

---

## 5. Requisitos, Configuración y Ejecución

### 5.1. Requisitos del Entorno

| Herramienta | Versión Recomendada | Uso |
| :--- | :---: | :--- |
| **Docker & Docker Compose** | `24.0+` | Orquestación de PostgreSQL, LocalStack, microservicios y frontend |
| **Python** | `3.11+` | Ejecución de tests locales, scripts y linting con Ruff |
| **Node.js & npm** *(opcional)* | `20+` | Desarrollo local del frontend Angular fuera de Docker |

### 5.2. Arranque Rápido (`start.bat` o Docker Compose)

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/studies-ulpgc/urbanmove.git
   cd urbanmove
   ```

2. **Levantar toda la infraestructura y servicios operativos:**
    - **En Windows (script automatizado):** ejecuta [`start.bat`](./start.bat) con doble clic o desde terminal (`.\start.bat`).
    - **En cualquier sistema operativo (Docker Compose):**
      ```bash
      docker compose -f infrastructure/docker-compose.yml up -d --build
      ```
   > **Nota:** Al iniciar `urbanmove-aws` (LocalStack), el script [`infrastructure/init-aws.sh`](./infrastructure/init-aws.sh) aprovisiona automáticamente el tópico SNS `urbanmove-events`, todas las colas SQS + DLQs, el bucket S3 `urbanmove-datalake` y despliega las funciones Lambda en Python 3.11 (tarda ~25-30 segundos en quedar listo).

3. **Verificar el estado de los contenedores y Lambdas:**
   ```bash
   docker compose -f infrastructure/docker-compose.yml ps
   docker exec urbanmove-aws awslocal lambda list-functions
   ```

4. **Acceder a las interfaces disponibles:**
    - **Frontend Operaciones y Mantenimiento (Angular):** [http://localhost:3002](http://localhost:3002)
    - **Documentación interactiva Swagger UI de cada microservicio:** `http://localhost:8001/docs` … `http://localhost:8007/docs`

---

## 6. Recorrido Funcional y Verificación End-to-End

El dominio de flota y operaciones permite verificar de extremo a extremo tanto la comunicación REST síncrona como los flujos asíncronos orientados a eventos:

### Flujo 1: Adquisición de Lote $\rightarrow$ Alta Automática en Inventario
Al registrar una compra en `acquisitions-service` (`POST :8007/acquisitions`), se crean automáticamente los vehículos en `inventory-service` (`:8001`) y se publica el evento `VehiclePurchased`.

### Flujo 2: Telemetría / Incidencia $\rightarrow$ SNS $\rightarrow$ SQS $\rightarrow$ Lambda $\rightarrow$ Taller
1. Al enviar una lectura con batería baja (`battery_level < 20`) a `telemetry-service` (`POST :8003/telemetry`) o reportar una avería en `incidents-service` (`POST :8004/incidents`), se publica un evento en `urbanmove-events`.
2. **LocalStack** enruta el mensaje a `maintenance-queue` y dispara `maintenance-detection-lambda`.
3. La Lambda crea la orden en `maintenance-service` (`:8005`), bloquea el vehículo en `availability-service` (`:8002`) y lo marca en mantenimiento en `inventory-service` (`:8001`).
4. Desde el panel Angular (`http://localhost:3002`), el operario pulsa **Reincorporar** (`PATCH :8005/maintenance-orders/{id}/complete`), devolviendo el vehículo a estado `AVAILABLE`.

### Flujo 3: Evento de Demanda $\rightarrow$ Lambda Recolocación $\rightarrow$ Traslado entre Zonas
Publicando un evento `DemandHotspotDetected` en `urbanmove-events`, `relocation-lambda` genera automáticamente una orden `PENDING` en `relocation-service` (`:8006`), que el operario gestiona desde la UI pasando por `ASSIGNED` $\rightarrow$ `IN_PROGRESS` $\rightarrow$ `COMPLETED`.

---
 
## 7. Estructura del Repositorio

<pre><b>urbanmove/</b>
├── <a href="./.github/workflows/ci.yml">.github/workflows/ci.yml</a>           # Pipeline CI/CD (Ruff, Unittest, Lambdas Zip y Docker Build)
├── <a href="./docs/">docs/</a>                              # Documentación técnica transversal y esquemas
│   ├── <a href="./docs/architecture/">architecture/</a>                  # Arquitectura Cloud/AWS, CI/CD y Data Lake
│   ├── <a href="./docs/event-contracts/">event-contracts/</a>               # Especificación de eventos, trazabilidad e idempotencia
│   ├── <a href="./docs/api-contracts/">api-contracts/</a>                 # Contratos REST de los microservicios
│   ├── <a href="./docs/adrs/">adrs/</a>                          # Architecture Decision Records (ADRs)
│   └── <a href="./docs/diagrams/">diagrams/</a>                      # Esquemas AWS, flujos y recursos gráficos
├── <a href="./event-contract/">event-contract/</a>                    # Contratos y esquemas JSON de eventos del sistema
├── <a href="./infrastructure/">infrastructure/</a>
│   ├── <a href="./infrastructure/docker-compose.yml">docker-compose.yml</a>             # Orquestación de PostgreSQL, LocalStack, servicios y Angular
│   ├── <a href="./infrastructure/init-aws.sh">init-aws.sh</a>                    # Provisionamiento automático de SNS, SQS, DLQs, S3 y Lambdas
│   └── <a href="./infrastructure/postgres-init.sql">postgres-init.sql</a>              # Creación de bases de datos aisladas por microservicio
├── <a href="./shared/">shared/</a>                            # Núcleo compartido (app_factory, database, events, lambda_utils, testing)
├── <a href="./services/">services/</a>
│   ├── <a href="./services/inventory/">inventory/</a>                     # Gestión de inventario de flota (:8001)
│   ├── <a href="./services/availability/">availability/</a>                  # Bloqueo y disponibilidad en tiempo real (:8002)
│   ├── <a href="./services/telemetry/">telemetry/</a>                     # Ingesta de telemetría IoT y alertas de batería (:8003)
│   ├── <a href="./services/incidents/">incidents/</a>                     # Gestión y resolución de incidencias (:8004)
│   ├── <a href="./services/maintenance/">maintenance/</a>                   # Órdenes de taller, recarga y reparación (:8005)
│   ├── <a href="./services/relocation/">relocation/</a>                    # Órdenes de redistribución de flota por zonas (:8006)
│   └── <a href="./services/acquisitions/">acquisitions/</a>                  # Compras de lotes y alta de vehículos (:8007)
├── <a href="./lambdas/">lambdas/</a>
│   ├── <a href="./lambdas/maintenance_detection/">maintenance_detection/</a>         # Lambda consumidora de batería baja e incidencias
│   ├── <a href="./lambdas/relocation/">relocation/</a>                    # Lambda consumidora de demanda por zonas
│   ├── analytics_ingestion/           # [Pendiente] Lambda de ingesta al Data Lake S3
│   ├── data_mart_builder/             # [Pendiente] Lambda ETL hacia Data Marts
│   └── reservation_expiration/        # [Pendiente] Lambda de expiración de reservas
├── <a href="./frontends/">frontends/</a>
│   └── <a href="./frontends/maintenance-app/">maintenance-app/</a>               # Aplicación Angular de operaciones y mantenimiento (:3002)
├── <a href="./start.bat">start.bat</a>                          # Script Windows de arranque completo del entorno Docker
└── <a href="./test.bat">test.bat</a>                           # Script Windows para ejecutar Ruff y toda la suite de tests
</pre>

---

## 8. Batería de Pruebas, Linting y CI/CD

### 8.1. Ejecución Local de Pruebas y Linter (`test.bat`)

El proyecto incluye el script automatizado [`test.bat`](./test.bat) (que crea/usa `.venv`, instala dependencias, aplica `ruff check --fix` y ejecuta todas las baterías `unittest` de `shared/`, `services/*` y `lambdas/*`):

```bash
# En Windows (ejecuta Ruff + toda la batería de tests)
.\test.bat

# Comandos individuales equivalentes (Linux/macOS/Windows)
ruff check shared/ services/ lambdas/
python -m unittest discover -s shared -p "test_*.py"
```

### 8.2. Pipeline de Integración Continua (GitHub Actions)

Cada *push* o *Pull Request* sobre `main` y `develop` dispara automáticamente el flujo [`.github/workflows/ci.yml`](./.github/workflows/ci.yml) compuesto por dos *jobs*:
1. **`lint-and-test`:** Instala dependencias en Python 3.11, valida calidad de código con `ruff check`, ejecuta los tests unitarios de `shared/`, todos los `services/` y todas las `lambdas/`, y genera los artefactos `.zip` desplegables de cada Lambda.
2. **`build-docker`:** Verifica que los 7 `Dockerfile` de los microservicios construyen sin errores.

---

## 9. Documentación Técnica Detallada

Para profundizar en el diseño interno, contratos de API y eventos, decisiones arquitectónicas y analítica, consulta los documentos técnicos en [`docs/`](./docs/):

| # | Documento Técnico | Carpeta | Contenidos Principales | Estado |
| :---: | :--- | :--- | :--- | :---: |
| **01** | [**Arquitectura Cloud, AWS y Flujos Asíncronos**](./docs/architecture/01-arquitectura-y-aws.md) | `docs/architecture/` | Topología de microservicios, configuración de SNS/SQS/DLQs, despliegue en LocalStack y espacio para esquemas AWS. | ![Disponible](https://img.shields.io/badge/Disponible-brightgreen?style=flat-square) |
| **02** | [**Calidad, Testing y Pipeline CI/CD**](./docs/architecture/02-calidad-testing-y-cicd.md) | `docs/architecture/` | Estrategia de pruebas unitarias/integración, reglas de Ruff, pruebas de DLQ y flujo en GitHub Actions. | ![Disponible](https://img.shields.io/badge/Disponible-brightgreen?style=flat-square) |
| **03** | [**Data Lake y Modelado de Data Marts**](./docs/architecture/03-data-lake-y-data-marts.md) | `docs/architecture/` | Estructura de ingesta en S3 (`urbanmove-datalake`), modelo en estrella de flota/mantenimiento y hueco para viajes. | *En progreso* |
| **04** | [**Contratos de Eventos e Idempotencia**](./docs/event-contracts/contratos-de-eventos.md) | `docs/event-contracts/` | Envoltorio estándar (`shared/events.py`), catálogo de eventos de flota, `correlation_id` y deduplicación en Lambdas. | ![Disponible](https://img.shields.io/badge/Disponible-brightgreen?style=flat-square) |
| **05** | [**Contratos REST de Microservicios**](./docs/api-contracts/contratos-api-flota.md) | `docs/api-contracts/` | Especificación unificada de endpoints HTTP, códigos de estado y reglas de concurrencia de los 7 servicios de flota. | ![Disponible](https://img.shields.io/badge/Disponible-brightgreen?style=flat-square) |
| **06** | [**Decisiones Arquitectónicas (ADRs)**](./docs/adrs/README.md) | `docs/adrs/` | Registro de decisiones clave (*Database-per-Service*, SNS/SQS vs REST, idempotencia y micro-frontends). | ![Disponible](https://img.shields.io/badge/Disponible-brightgreen?style=flat-square) |

---

## 10. Equipo y Declaración de Uso de IA

### 10.1. Autores

<div align="center">

| Integrante | Dominio y Contribución Principal | Perfil GitHub |
| :--- | :--- | :---: |
| **Dácil Santana Ortega** | Dominio de Flota y Operaciones (7 microservicios FastAPI, 2 Lambdas, Frontend Angular), núcleo `shared/`, infraestructura Docker/LocalStack y CI/CD | [![GitHub](https://img.shields.io/badge/GitHub-studies--ulpgc-100000?style=for-the-badge&logo=github&logoColor=white)](https://github.com/studies-ulpgc) |
| **Alicia María Rodríguez Trujillo** | Dominio de Usuarios, Reservas y Viajes (microservicios, Lambda de expiración e interfaz de usuario) | [![GitHub](https://img.shields.io/badge/GitHub-AliciaM05-100000?style=for-the-badge&logo=github&logoColor=white)](https://github.com/AliciaM05) |
| **Kilian Santana Delgado** | Dominio de Data Lake, Ingesta Analítica, Data Marts y Reporting | [![GitHub](https://img.shields.io/badge/GitHub-kilian2113-100000?style=for-the-badge&logo=github&logoColor=white)](https://github.com/kilian2113) |

</div>

### 10.2. Declaración de Uso de Inteligencia Artificial Generativa

Durante el desarrollo del proyecto se han empleado herramientas de IA generativa como apoyo técnico para la generación de estructura repetitiva (*boilerplate* de servicios FastAPI, configuraciones de Docker/LocalStack y plantillas de tests con `unittest`), revisión de reglas de linting con Ruff y estructuración de la documentación técnica. Todo el código y la arquitectura fueron diseñados, integrados y verificados manualmente por el equipo.

---

*Proyecto desarrollado en la **Universidad de Las Palmas de Gran Canaria (ULPGC)** — Grado en Ingeniería Informática.*
