[← Volver al README Principal](../../README.md)

# Identity Service (`:8009`)

Microservicio de autenticación y autorización: registro de cuentas, inicio de sesión, emisión de tokens JWT y gestión de roles (`USER`, `MAINTENANCE`, `ADMIN`).

- **Swagger UI:** [http://localhost:8009/docs](http://localhost:8009/docs)
- **Base de datos:** `identity_db` (Tabla `credentials`)
- **Puerto local:** `8009`

## Estructura del Servicio
- `main.py`: Endpoints REST, autenticación `Bearer` (`HTTPBearer`) y creación del administrador inicial al arrancar.
- `service.py`: Registro, login, consulta de la cuenta propia, alta de personal y borrado de cuentas.
- `security.py`: Hash de contraseñas (PBKDF2-SHA256 con sal por usuario) y emisión/validación de JWT (HS256).
- `repository.py`: Persistencia de credenciales en PostgreSQL.
- `models.py`: Entidad `Credential` y enumerado `Role`.
- `schemas.py`: Esquemas Pydantic de registro, login, alta de personal y respuesta.
- `test_identity.py`: Suite de pruebas unitarias.

## Endpoints REST

| Método | Ruta | Descripción | Respuesta |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Comprobación de estado del contenedor | `200 OK` |
| `POST` | `/auth/register` | Crea una cuenta con rol `USER` | `201 Created` / `409` / `422` |
| `POST` | `/auth/login` | Valida credenciales y devuelve un `access_token` JWT | `200 OK` / `401` |
| `GET` | `/auth/me` | Devuelve la cuenta del token | `200 OK` / `401` |
| `POST` | `/auth/staff` | Crea cuentas `MAINTENANCE` o `ADMIN` (solo `ADMIN`) | `201 Created` / `401` / `403` / `409` |
| `DELETE` | `/auth/users/{user_id}` | Borra la propia cuenta o cualquiera si se es `ADMIN` | `204 No Content` / `403` / `404` |

## Seguridad y Tokens
- **JWT stateless:** el token incluye `sub` (`user_id`), `role` y `exp`. El resto de servicios (`reservations`, `rides`, `zones`) lo validan localmente con el mismo `JWT_SECRET`, sin consultar a este servicio ni guardar sesiones.
- **Contraseñas:** nunca se guardan en claro; se almacena el hash PBKDF2 y una sal aleatoria por usuario. La comparación usa `hmac.compare_digest`.
- **Mensaje de error único:** un email inexistente y una contraseña incorrecta devuelven el mismo `401 Invalid credentials`.
- **Administrador inicial:** si se definen `ADMIN_EMAIL` y `ADMIN_PASSWORD`, se crea al arrancar (solo si no existe).

## Variables de Entorno

| Variable | Descripción | Valor por defecto |
| :--- | :--- | :--- |
| `JWT_SECRET` | Clave de firma de los tokens (compartida con los servicios que los validan) | Valor de desarrollo |
| `TOKEN_EXPIRATION_HOURS` | Duración del token | `8` |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Credenciales del administrador inicial | — |

## Eventos Emitidos
- **Ninguno:** el alta de usuario se notifica desde `profiles-service` (`UserRegistered`).

## Ejecución de Tests
```bash
python -m unittest discover -s services/identity -p "test_*.py"
```