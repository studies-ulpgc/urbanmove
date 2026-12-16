[← Volver al README Principal](../../README.md)

# Profiles Service (`:8008`)

Microservicio responsable de los datos personales de los usuarios (nombre, email, teléfono y tipo de vehículo preferido). Las credenciales y los roles se gestionan aparte en `identity-service`, que comparte el mismo `user_id`.

- **Swagger UI:** [http://localhost:8008/docs](http://localhost:8008/docs)
- **Base de datos:** `profiles_db` (Tabla `user_profiles`)
- **Puerto local:** `8008`

## Estructura del Servicio
- `main.py`: Definición de endpoints REST FastAPI.
- `service.py`: Reglas de negocio (unicidad de `user_id` y email, perfiles borrados tratados como inexistentes) y publicación de `UserRegistered`.
- `repository.py`: Persistencia en PostgreSQL y borrado lógico con anonimización (`soft_delete_profile`).
- `models.py`: Entidad `UserProfile` y enumerado `VehicleType` (`SCOOTER` / `BIKE`).
- `schemas.py`: Esquemas Pydantic con validación de email, nombre (solo letras, mínimo 3 caracteres) y teléfono (9-15 dígitos, `+` opcional).
- `test_profiles.py`: Suite de pruebas unitarias.

## Endpoints REST

| Método | Ruta | Descripción | Respuesta |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Comprobación de estado del contenedor | `200 OK` |
| `POST` | `/profiles` | Crea el perfil de un usuario y publica `UserRegistered` | `201 Created` / `409` / `422` |
| `GET` | `/profiles/{user_id}` | Consulta un perfil | `200 OK` / `404` |
| `PATCH` | `/profiles/{user_id}` | Modifica nombre, teléfono o vehículo preferido | `200 OK` / `404` / `422` |
| `DELETE` | `/profiles/{user_id}` | Borrado lógico: marca `deleted_at` y anonimiza email, nombre y teléfono | `204 No Content` / `404` |

## Decisiones de Diseño
- **Borrado lógico con anonimización:** el registro se conserva para no romper las referencias de reservas y viajes históricos, pero se eliminan los datos personales (minimización de datos, RGPD).
- **Separación de identidad y perfil:** `profiles-service` no guarda contraseñas ni roles.

## Eventos Emitidos (`urbanmove-events`)
- **`UserRegistered`:**
  ```json
  {
  "user_id": "3f2b9c1e-...",
  "preferred_vehicle_type": "SCOOTER",
  "created_at": "2026-12-10T10:15:00+00:00"
  }
  ```

## Ejecución de Tests
```bash
python -m unittest discover -s services/profiles -p "test_*.py"
```
