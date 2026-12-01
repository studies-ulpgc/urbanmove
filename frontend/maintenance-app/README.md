[← Volver al README Principal](../../README.md)

# Maintenance & Operations App (`:3002`)

Aplicación web **Single Page Application (SPA)** desarrollada en **Angular 18** (arquitectura *Standalone Components*) para el equipo técnico y de operaciones de **UrbanMove**. Permite supervisar el estado de la flota en tiempo real y gestionar el ciclo completo de adquisiciones, taller, recolocaciones e incidencias.

- **URL Local:** [http://localhost:3002](http://localhost:3002)
- **Tecnología:** Angular 18 + TypeScript + Nginx (empaquetado en Docker)

## Microservicios Conectados

| Servicio Backend | Puerto | Uso en la Interfaz |
| :--- | :---: | :--- |
| **`inventory-service`** | `8001` | Consulta del catálogo de flota, filtros por estado/zona y métricas KPI globales. |
| **`incidents-service`** | `8004` | Listado de incidencias abiertas/resueltas, reporte manual y cierre (`resolve`). |
| **`maintenance-service`** | `8005` | Apertura manual de órdenes de taller, visualización de órdenes activas y botón **Reincorporar** (`complete`). |
| **`relocation-service`** | `8006` | Gestión del flujo de traslados entre zonas (`PENDING` $\rightarrow$ `ASSIGNED` $\rightarrow$ `IN_PROGRESS` $\rightarrow$ `COMPLETED`). |
| **`acquisitions-service`** | `8007` | Registro de compras de nuevos lotes de vehículos e historial de adquisiciones. |

## Módulos Funcionales de la Interfaz
1. **Panel KPI y Flota:** Resumen ejecutivo de vehículos totales, disponibles, en uso y en taller, con tabla filtrable de inventario.
2. **Adquisiciones:** Formulario de registro de lotes (`vehicle_type`, `model`, `zone_id`, `quantity`, `unit_cost`) con alta automática en inventario.
3. **Taller y Mantenimiento:** Gestión de órdenes activas de recarga y reparación, retirada preventiva de vehículos y reincorporación inmediata a servicio.
4. **Recolocación por Zonas:** Control paso a paso de órdenes de traslado entre zonas con actualización automática de ubicación al completar.
5. **Incidencias:** Registro de averías por severidad y marcado como resueltas.

## Ejecución Local (Desarrollo fuera de Docker)
```bash
cd frontends/maintenance-app
npm install
npm start
```
