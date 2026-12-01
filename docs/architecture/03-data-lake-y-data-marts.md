[← Volver al README Principal](../../README.md)

# 03 — Data Lake y Modelado de Data Marts

> [!NOTE]
> **Estado del módulo:** La infraestructura base de captura de eventos (`datalake-ingestion-queue`, `datalake-dlq` y bucket S3 `urbanmove-datalake`) ya está provisionada y operativa en [`infrastructure/init-aws.sh`](../../infrastructure/init-aws.sh). El desarrollo de las Lambdas de ingesta/transformación y las tablas finales de los Data Marts se completará tras la integración del dominio de analítica.

## Tabla de Contenidos
1. [Infraestructura de Ingesta ya Provisionada](#1-infraestructura-de-ingesta-ya-provisionada)
2. [Arquitectura del Data Lake (S3)](#2-arquitectura-del-data-lake-s3)
3. [Diseño Previsto de Data Marts (Dominio Flota y Operaciones)](#3-diseño-previsto-de-data-marts-dominio-flota-y-operaciones)
4. [Analítica de Usuarios y Viajes (Pendiente de Integración)](#4-analítica-de-usuarios-y-viajes-pendiente-de-integración)

---

## 1. Infraestructura de Ingesta ya Provisionada

Para evitar que ningún evento del sistema se pierda antes de activar los procesos ETL, la infraestructura base ya incluye:
- **Suscripción SNS $\rightarrow$ SQS:** Todos los eventos publicados en `urbanmove-events` por los servicios de flota (`VehiclePurchased`, `VehicleCreated`, `VehicleStatusChanged`, `VehicleBatteryLow`, `IncidentReported`, `IncidentResolved`, `MaintenanceOrderCreated`, `MaintenanceOrderCompleted`, `RelocationOrderCreated`, `RelocationOrderCompleted`) se replican automáticamente en la cola **`datalake-ingestion-queue`**.
- **Tolerancia a fallos:** Cola **`datalake-dlq`** vinculada para retener eventos no procesados.
- **Almacenamiento destino:** Bucket S3 **`urbanmove-datalake`** listo para recibir los ficheros particionados.

---

## 2. Arquitectura del Data Lake (S3)

*(Se completará tras integrar la Lambda `analytics-ingestion`)*

| Capa en S3 (`urbanmove-datalake`) | Ruta / Particionado Previsto | Formato | Estado |
| :--- | :--- | :---: | :---: |
| **Raw Zone (Eventos Crudos)** | `raw/events/event_type=.../year=YYYY/month=MM/day=DD/` | JSON / NDJSON | *Pendiente de Lambda `analytics-ingestion`* |
| **Curated Zone (Datos Limpios)** | `curated/...` | Parquet / JSON | *Pendiente de integración* |

---

## 3. Diseño Previsto de Data Marts (Dominio Flota y Operaciones)

Una vez operativa la ingesta en S3, el Data Mart de **Flota y Mantenimiento** permitirá responder a los indicadores operativos del dominio mediante un modelo dimensional:

| Tabla (Hechos / Dimensión) | Tipo | Métricas / Atributos Clave | Estado |
| :--- | :---: | :--- | :---: |
| **`fact_maintenance_events`** | Hechos | Número de órdenes (`RECHARGE` vs `REPAIR`), tiempo medio de resolución en taller, incidencias por severidad. | *Pendiente de implementación* |
| **`fact_fleet_acquisitions`** | Hechos | Cantidad de vehículos adquiridos, inversión total (`quantity * unit_cost`), coste medio por tipo. | *Pendiente de implementación* |
| **`fact_relocations`** | Hechos | Volumen de traslados entre zonas origen/destino, tiempo hasta `COMPLETED`. | *Pendiente de implementación* |
| **`dim_vehicle` / `dim_zone` / `dim_time`** | Dimensión | Tipo (`SCOOTER`/`BIKE`), modelo, zona urbana y granularidad temporal. | *Pendiente de implementación* |

---

## 4. Analítica de Usuarios y Viajes (Pendiente de Integración)

*(Espacio reservado para los Data Marts de facturación, demanda horaria y uso de trayectos una vez integrados los servicios de usuarios, reservas y viajes).*

---

## Documentación Relacionada

- [← Volver al README Principal](../../README.md)
- [← 02 - Calidad, Testing y Pipeline CI/CD](./02-calidad-testing-y-cicd.md)
- [Contratos de Eventos e Idempotencia →](../event-contracts/contratos-de-eventos.md)