[← Volver al README Principal](../../README.md)

# Diagramas Arquitectónicos (Modelo C4, Secuencias y Propiedad de Datos)

Este documento recoge las vistas arquitectónicas obligatorias del sistema **UrbanMove** siguiendo el modelo **C4**, los diagramas de secuencia de los flujos críticos y la matriz de propiedad de datos.

> [!NOTE]
> **Estado de los diagramas:** Los componentes y flujos del dominio de **Flota, Operaciones e Infraestructura Base** reflejan el código desplegado y verificado. Los bloques correspondientes a **Usuarios/Viajes** y **Analítica/Data Marts** aparecen marcados con borde discontinuo a la espera de su integración final.

---

## 1. Vista de Contexto (C4 — Nivel 1)

Muestra los actores que interactúan con **UrbanMove**, las tres interfaces cliente diferenciadas y los límites del sistema distribuido.

```mermaid
flowchart TB
User(["Usuario Final<br/>(Ciclista / Patinador)"])
Ops(["Personal de Mantenimiento<br/>y Operaciones"])
Admin(["Administrador / Analista<br/>de Flota"])

    subgraph Boundary ["Límite del Sistema: UrbanMove Platform"]
        AppUser["Aplicación de Usuarios<br/>(Reservas, Viajes e Historial)<br/>[En desarrollo]"]
        AppOps["Maintenance &amp; Operations App<br/>(Angular · :3002)<br/>[Operativa 100%]"]
        AppDash["Dashboard Operativo<br/>(KPIs Globales y Salud)<br/>[En desarrollo]"]
        Core(("UrbanMove Core<br/>Microservicios + AWS Serverless<br/>+ Data Lake"))
    end

    IoT(["Sensores IoT / GPS<br/>de Vehículos (Simulado)"])
    Pay(["Pasarela de Pagos<br/>(Simulada)"])

    User -- "Consulta flota, reserva,<br/>inicia y finaliza viajes" --> AppUser
    Ops -- "Gestiona taller, incidencias,<br/>recolocaciones y compras" --> AppOps
    Admin -- "Supervisa demanda, estado<br/>de flota y salud" --> AppDash

    AppUser -. "REST API" .-> Core
    AppOps -- "REST API (:8001-:8007)" --> Core
    AppDash -. "REST API Analítica" .-> Core

    IoT -- "Telemetría batería/GPS" --> Core
    Core -. "Cobros simulados" .-> Pay

    classDef active fill:#e6f4ea,stroke:#1e8e3e,stroke-width:2px,color:#000
    classDef pending fill:#fef7e0,stroke:#f9ab00,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    class AppOps,Core active
    class AppUser,AppDash pending
```

---

## 2. Vista de Contenedores y Despliegue (C4 — Nivel 2)

Detalla los contenedores Docker de microservicios, bases de datos PostgreSQL aisladas, el bus de eventos SNS/SQS/DLQ en LocalStack/AWS, las funciones Lambda y la arquitectura del Data Lake por capas (*Raw / Trusted / Curated*).

```mermaid
flowchart TB
subgraph Clients ["Aplicaciones Cliente"]
FE_OPS["Angular: maintenance-app (:3002)"]
FE_USR["App Usuarios (Pendiente)"]
FE_DSH["Dashboard Operativo (Pendiente)"]
end

    subgraph FleetServices ["Microservicios de Flota y Operaciones (Operativos)"]
        ACQ["acquisitions-service (:8007)"]
        INV["inventory-service (:8001)"]
        AVA["availability-service (:8002)"]
        TEL["telemetry-service (:8003)"]
        INC["incidents-service (:8004)"]
        MNT["maintenance-service (:8005)"]
        REL["relocation-service (:8006)"]
    end

    subgraph OtherServices ["Microservicios de Usuarios y Analítica (Pendientes)"]
        IDP["identity &amp; profiles"]
        RES["reservations &amp; rides"]
        HIS["history-service"]
        ANA["analytics-service"]
    end

    subgraph EventBus ["AWS Mensajería y Serverless (LocalStack :4566)"]
        SNS(("SNS Topic:<br/>urbanmove-events"))
        Q_MNT["SQS: maintenance-queue<br/>+ maintenance-dlq"]
        Q_REL["SQS: relocation-queue<br/>+ relocation-dlq"]
        Q_DL["SQS: datalake-ingestion-queue<br/>+ datalake-dlq"]
        Q_EXP["EventBridge / SQS<br/>Expiración Reservas"]

        L_MNT["Lambda:<br/>maintenance-detection"]
        L_REL["Lambda:<br/>relocation"]
        L_ING["Lambda:<br/>analytics-ingestion (Pendiente)"]
        L_DM["Lambda:<br/>data-mart-builder (Pendiente)"]
        L_EXP["Lambda:<br/>reservation-expiration (Pendiente)"]
    end

    subgraph DataLayer ["Persistencia Operacional y Analítica"]
        PG[("PostgreSQL 16 (:5432)<br/>Bases de datos aisladas por servicio")]
        S3[("S3 Data Lake: urbanmove-datalake<br/>raw/ · trusted/ · curated/")]
        DM[("Data Marts Analíticos<br/>Flota · Mantenimiento · Demanda · Viajes")]
    end

    FE_OPS --> ACQ & INV & INC & MNT & REL
    FE_USR -.-> IDP & RES
    FE_DSH -.-> ANA

    ACQ --> INV
    MNT --> AVA & INV
    REL --> INV

    ACQ & INV & TEL & INC & MNT & REL --> SNS
    RES -.-> SNS

    SNS --> Q_MNT --> L_MNT --> MNT
    SNS --> Q_REL --> L_REL --> REL
    SNS --> Q_DL --> L_ING -.-> S3
    Q_EXP -.-> L_EXP -.-> RES

    S3 -.-> L_DM -.-> DM
    DM -.-> ANA

    FleetServices <--> PG
    OtherServices <-.-> PG

    classDef aws fill:#fff3e0,stroke:#ff9900,stroke-width:2px,color:#000
    classDef db fill:#e8eaf6,stroke:#3f51b5,stroke-width:2px,color:#000
    classDef s3 fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
    class SNS,Q_MNT,Q_REL,Q_DL,Q_EXP,L_MNT,L_REL,L_ING,L_DM,L_EXP aws
    class PG,DM db
    class S3 s3
```

---

## 3. Vista de Componentes (C4 — Nivel 3)

### 3.1. Componentes Internos de `maintenance-service` (`:8005`)

Servicio crítico responsable de orquestar la retirada de vehículos, bloqueo de disponibilidad y reincorporación tras recarga o reparación.

```mermaid
flowchart LR
subgraph MaintenanceContainer ["Contenedor: maintenance-service (:8005)"]
Router["main.py<br/>(FastAPI Routers &amp; Health)"]
Schemas["schemas.py<br/>(Validación Pydantic)"]
Service["service.py<br/>(Lógica de Orden y Orquestación)"]
Repo["repository.py<br/>(Consultas SQLAlchemy)"]
Models["models.py<br/>(MaintenanceOrder)"]
HttpCli["Clientes HTTP<br/>(httpx con X-Correlation-ID)"]
Pub["shared/events.py<br/>(SnsEventPublisher)"]
end

    DB[("PostgreSQL:<br/>maintenance_db")]
    AVA["availability-service (:8002)"]
    INV["inventory-service (:8001)"]
    SNS(("SNS:<br/>urbanmove-events"))

    Router --> Schemas --> Service
    Service --> Repo --> Models --> DB
    Service --> HttpCli
    HttpCli -- "POST /lock &amp; /release" --> AVA
    HttpCli -- "PATCH /status" --> INV
    Service --> Pub -- "MaintenanceOrderCreated /<br/>MaintenanceOrderCompleted" --> SNS
```

### 3.2. Componentes Internos de `inventory-service` (`:8001`)

*(Nota: Se añadirá aquí también la vista de componentes de `reservations-service` / `rides-service` tras su integración).*

```mermaid
flowchart LR
subgraph InventoryContainer ["Contenedor: inventory-service (:8001)"]
Router["main.py<br/>(FastAPI Routers &amp; Filtros)"]
Schemas["schemas.py<br/>(VehicleCreate / StatusUpdate)"]
Service["service.py<br/>(Reglas de Ciclo de Vida)"]
Repo["repository.py<br/>(Persistencia CRUD)"]
Models["models.py<br/>(Vehicle, VehicleStatus)"]
Pub["shared/events.py<br/>(SnsEventPublisher)"]
end

    DB[("PostgreSQL:<br/>inventory_db")]
    SNS(("SNS:<br/>urbanmove-events"))

    Router --> Schemas --> Service
    Service --> Repo --> Models --> DB
    Service --> Pub -- "VehicleCreated /<br/>VehicleStatusChanged" --> SNS
```

---

## 4. Diagramas de Secuencia de Flujos Críticos

### 4.1. Flujo de Retirada por Mantenimiento y Reincorporación (Operativo)

```mermaid
sequenceDiagram
autonumber
participant TEL as Telemetry Service (:8003)
participant SNS as SNS (urbanmove-events)
participant SQS as SQS (maintenance-queue)
participant LMD as Lambda (maintenance-detection)
participant MNT as Maintenance Service (:8005)
participant AVA as Availability (:8002)
participant INV as Inventory (:8001)
participant UI as Angular Ops App (:3002)

    TEL->>SNS: Publica VehicleBatteryLow (battery < 20%)
    SNS->>SQS: Entrega mensaje JSON
    SQS->>LMD: Dispara lambda_handler
    LMD->>LMD: Comprueba idempotencia (event_id)
    LMD->>MNT: POST /maintenance-orders (type=RECHARGE)
    MNT->>AVA: POST /availability/{id}/lock (reason=MAINTENANCE)
    AVA-->>MNT: HTTP 200 OK (Bloqueado)
    MNT->>INV: PATCH /vehicles/{id}/status (MAINTENANCE)
    INV-->>MNT: HTTP 200 OK
    MNT->>SNS: Publica MaintenanceOrderCreated
    MNT-->>LMD: HTTP 201 Created

    Note over UI,INV: Tras completar la recarga en taller:
    UI->>MNT: PATCH /maintenance-orders/{id}/complete
    MNT->>AVA: POST /availability/{id}/release
    MNT->>INV: PATCH /vehicles/{id}/status (AVAILABLE)
    MNT->>SNS: Publica MaintenanceOrderCompleted
    MNT-->>UI: HTTP 200 OK (Vehículo disponible)
```

### 4.2. Flujo de Recolocación por Demanda entre Zonas (Operativo)

```mermaid
sequenceDiagram
autonumber
participant ANA as Analítica / Simulador Demanda
participant SNS as SNS (urbanmove-events)
participant SQS as SQS (relocation-queue)
participant LMD as Lambda (relocation)
participant REL as Relocation Service (:8006)
participant INV as Inventory Service (:8001)
participant UI as Angular Ops App (:3002)

    ANA->>SNS: Publica DemandHotspotDetected (excess_zone -> deficit_zone)
    SNS->>SQS: Entrega mensaje JSON
    SQS->>LMD: Dispara lambda_handler
    LMD->>LMD: Verifica idempotencia (event_id)
    LMD->>REL: POST /relocation-orders (status=PENDING)
    REL->>SNS: Publica RelocationOrderCreated
    REL-->>LMD: HTTP 201 Created

    UI->>REL: PATCH /relocation-orders/{id}/status (ASSIGNED -> IN_PROGRESS -> COMPLETED)
    REL->>INV: PATCH /vehicles/{id}/zone (to_zone)
    REL->>SNS: Publica RelocationOrderCompleted
    REL-->>UI: HTTP 200 OK
```

### 4.3. Flujo de Reserva e Inicio/Fin de Viaje (Pendiente de Integración)

> [!IMPORTANT]
> **Espacio reservado:** Se incorporarán aquí los diagramas de secuencia detallados de **Reserva (`reservations-service` + `availability-service` + `reservation_expiration`)** e **Inicio/Fin de Viaje (`rides-service`)** una vez integrados en `develop`.

---

## 5. Tabla de Propiedad de Datos (*Data Ownership*)

Cada microservicio es propietario exclusivo de su esquema y tablas en PostgreSQL; ningún otro servicio realiza lecturas o escrituras directas sobre ellas:

| Microservicio Propietario | Base de Datos | Entidad / Tabla Principal | Datos que Gestiona | Estado |
| :--- | :--- | :--- | :--- | :---: |
| **`inventory-service`** | `inventory_db` | `vehicles` | Identificador, tipo (`SCOOTER`/`BIKE`), modelo, zona actual y estado administrativo. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **`availability-service`** | `availability_db` | `vehicle_availability` | Estado operativo de reserva/bloqueo (`is_locked`, motivo y referencia de bloqueo). | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **`telemetry-service`** | `telemetry_db` | `telemetry_records` | Historial de nivel de batería, coordenadas GPS y marca temporal por vehículo. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **`incidents-service`** | `incidents_db` | `incidents` | Averías, severidad (`LOW`/`MEDIUM`/`HIGH`), descripción y estado de resolución. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **`maintenance-service`** | `maintenance_db` | `maintenance_orders` | Órdenes de taller (`RECHARGE`/`REPAIR`), vehículo asociado, motivo y fechas. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **`relocation-service`** | `relocation_db` | `relocation_orders` | Traslados entre `from_zone` y `to_zone` y transición de estados logísticos. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **`acquisitions-service`** | `acquisitions_db` | `acquisitions` | Lotes comprados, proveedor/modelo, cantidad, coste unitario e inversión total. | ![Activo](https://img.shields.io/badge/Activo-brightgreen?style=flat-square) |
| **`identity` / `profiles`** | `users_db` | `users`, `user_profiles` | Credenciales, roles y preferencias de usuario. | *Pendiente* |
| **`reservations` / `rides`** | `rides_db` | `reservations`, `rides` | Reservas temporales, trayectos activos, duración y coste preliminar. | *Pendiente* |
| **`history-service`** | `history_db` | `event_history` | Registro histórico auditado de operaciones relevantes. | *Pendiente* |
| **`analytics-service`** | `analytics_db` | `dm_*` (Data Marts) | Tablas agregadas de flota, mantenimiento, demanda, reservas y viajes. | *Pendiente* |

---

## Documentación Relacionada

- [← Volver al README Principal](../../README.md)
- [Arquitectura Cloud, AWS y Flujos Asíncronos →](../architecture/01-arquitectura-y-aws.md)
- [Contratos de Eventos e Idempotencia →](../event-contracts/contratos-de-eventos.md)