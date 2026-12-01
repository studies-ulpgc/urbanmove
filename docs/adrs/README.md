[← Volver al README Principal](../../README.md)

# Registro de Decisiones Arquitectónicas (ADRs)

Este documento recoge las principales decisiones técnicas adoptadas en el diseño e implementación de **UrbanMove**, junto con su contexto, alternativas evaluadas y consecuencias.

---

## ADR-001: Patrón Database-per-Service sobre PostgreSQL
- **Contexto:** Varios microservicios gestionan entidades relacionadas con los vehículos (inventario, bloqueos de disponibilidad, lecturas IoT, incidencias y órdenes de taller).
- **Decisión:** Asignar una base de datos independiente por cada microservicio (`inventory_db`, `availability_db`, etc.) en [`infrastructure/postgres-init.sql`](../../infrastructure/postgres-init.sql), prohibiendo consultas SQL cruzadas entre servicios.
- **Consecuencias:** Garantiza despliegue independiente y aislamiento ante fallos de esquema; la sincronización de estado se realiza exclusivamente mediante APIs REST explícitas o eventos SNS.

## ADR-002: Comunicación Asíncrona con SNS + SQS + DLQ frente a Llamadas REST Encadenadas
- **Contexto:** Eventos como `VehicleBatteryLow` o `IncidentReported` deben desencadenar órdenes de mantenimiento y, simultáneamente, alimentar el Data Lake sin acoplar ni ralentizar al servicio emisor.
- **Decisión:** Utilizar un tópico **SNS (`urbanmove-events`)** con patrón *fan-out* hacia colas **SQS** independientes (`maintenance-queue`, `relocation-queue`, `datalake-ingestion-queue`), protegidas cada una con su propia **Dead-Letter Queue (DLQ)**.
- **Consecuencias:** Si un consumidor cae o recibe un mensaje corrupto, el productor no se ve afectado y el mensaje queda retenido de forma segura en la DLQ para su posterior inspección.

## ADR-003: Idempotencia Explícita en Funciones AWS Lambda
- **Contexto:** Amazon SQS ofrece entrega *at-least-once*, lo que puede provocar ejecuciones duplicadas de una misma función Lambda ante reintentos de red.
- **Decisión:** Incluir un `event_id` (UUID v4) obligatorio en [`shared/events.py`](../../shared/events.py) y validar su unicidad en [`shared/lambda_utils.py`](../../shared/lambda_utils.py) antes de invocar los endpoints de creación de órdenes.
- **Consecuencias:** Elimina la creación de órdenes duplicadas de mantenimiento o recolocación ante reentregas de SQS.

## ADR-004: Aislamiento de Dependencias por Microservicio (`requirements.txt` propio)
- **Contexto:** El proyecto comparte utilidades comunes en `shared/`, pero cada microservicio se empaqueta en su propio contenedor Docker.
- **Decisión:** Mantener un `requirements.txt` independiente dentro de cada carpeta de servicio y Lambda en lugar de un único archivo global acoplado.
- **Consecuencias:** Permite que cada servicio evolucione sus dependencias sin romper los contenedores de otros dominios del equipo.

---

## Documentación Relacionada

- [← Volver al README Principal](../../README.md)
- [Arquitectura Cloud, AWS y Flujos Asíncronos →](../architecture/01-arquitectura-y-aws.md)