[← Volver al README Principal](../../README.md)

# User App (`:3001`)

Aplicación web **Single Page Application (SPA)** desarrollada en **Angular** (*Standalone Components* y *signals*) para los clientes de **UrbanMove**. Permite registrarse, iniciar sesión, buscar bicicletas y patinetes, reservarlos y realizar viajes.

- **URL Local:** [http://localhost:3001](http://localhost:3001)
- **Tecnología:** Angular + TypeScript + Nginx (empaquetado en Docker)

## Microservicios Conectados

| Servicio Backend | Puerto | Uso en la Interfaz |
| :--- | :---: | :--- |
| **`availability-service`** | `8002` | Listado de vehículos disponibles con filtros por zona y tipo. |
| **`profiles-service`** | `8008` | Creación del perfil al registrarse y nombre del usuario en la cabecera. |
| **`identity-service`** | `8009` | Registro de cuenta, inicio de sesión (JWT) y datos de la sesión (`/auth/me`). |
| **`zones-service`** | `8010` | Desplegables de zona para filtrar vehículos y elegir el destino del viaje. |
| **`reservations-service`** | `8011` | Reserva activa del usuario, reservar, confirmar y cancelar. |
| **`rides-service`** | `8012` | Viaje en curso, iniciar (con o sin reserva) y finalizar con duración y coste. |

## Módulos Funcionales de la Interfaz
1. **Registro e inicio de sesión:** el registro crea la cuenta en Identidad, inicia sesión y crea el perfil en Perfiles. El token se guarda en el navegador para mantener la sesión al recargar.
2. **Resumen:** vehículos disponibles, estado de la reserva y del viaje.
3. **Vehículos disponibles:** búsqueda por zona y tipo; botones *Reservar* y *Viajar ya* (desactivados si ya hay una reserva o un viaje en curso).
4. **Mi reserva:** estado, hora límite y acciones *Confirmar*, *Iniciar viaje* y *Cancelar*.
5. **Mi viaje:** viaje en curso, selección de la zona de destino, *Finalizar* y resumen del último viaje (duración y coste).
6. **Mi historial:** pendiente de integración con `history-service`.

## Tolerancia a Fallos en la Interfaz
- Los errores de los servicios (`409`, `422`, `503`...) se muestran en un aviso con el mensaje devuelto por el backend.
- Si `zones-service` no responde, los desplegables de zona se sustituyen por campos de texto.
- Si un registro falla al crear el perfil, se descarta la sesión para no dejar al usuario a medias.

## Ejecución Local (Desarrollo fuera de Docker)
```bash
cd frontend/user-app
npm install
npm start
```
