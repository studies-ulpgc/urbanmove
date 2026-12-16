[← Volver al README Principal](../../README.md)

# Zones Service (`:8010`)

Catálogo de las zonas de la ciudad en las que opera el servicio. Es la referencia común de identificadores de zona (`ZONA-1`, `ZONA-2`, ...) que usan inventario, disponibilidad, traslados, viajes y las aplicaciones.

- **Swagger UI:** [http://localhost:8010/docs](http://localhost:8010/docs)
- **Base de datos:** `zones_db` (Tabla `zones`)
- **Puerto local:** `8010`

## Estructura del Servicio
- `main.py`: Endpoints REST y creación de las zonas iniciales al arrancar.
- `service.py`: Reglas de negocio (solo `ADMIN` crea y edita, zonas duplicadas) y catálogo inicial `INITIAL_ZONES`.
- `security.py`: Validación local del JWT emitido por `identity-service`.
- `repository.py`: Persistencia en PostgreSQL.
- `models.py`: Entidad `Zone`.
- `schemas.py`: Esquemas Pydantic con validación del formato `ZONA-<número>`.
- `test_zones.py`: Suite de pruebas unitarias.

## Zonas Iniciales (distritos de Las Palmas de Gran Canaria)

| Zona | Nombre |
| :--- | :--- |
| `ZONA-1` | Vegueta, Cono Sur y Tafira |
| `ZONA-2` | Centro |
| `ZONA-3` | Isleta-Puerto-Guanarteme |
| `ZONA-4` | Ciudad Alta |
| `ZONA-5` | Tamaraceite-San Lorenzo-Tenoteros |

Se crean al arrancar solo si no existen, por lo que un reinicio no duplica zonas ni sobrescribe cambios del administrador.

## Endpoints REST

| Método | Ruta | Descripción | Respuesta |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Comprobación de estado del contenedor | `200 OK` |
| `GET` | `/zones` | Lista las zonas activas (público) | `200 OK` |
| `GET` | `/zones/{zone_id}` | Consulta una zona, aunque esté desactivada (público) | `200 OK` / `404` |
| `POST` | `/zones` | Crea una zona (solo `ADMIN`) | `201 Created` / `401` / `403` / `409` / `422` |
| `PATCH` | `/zones/{zone_id}` | Cambia el nombre o activa/desactiva una zona (solo `ADMIN`) | `200 OK` / `401` / `403` / `404` |

## Decisiones de Diseño
- **Las zonas no se borran, se desactivan** (`active=false`): así no quedan viajes, reservas o vehículos apuntando a una zona inexistente.
- **Formato estricto `ZONA-<n>`** (sin ceros a la izquierda) para que no existan dos códigos distintos para la misma zona.
- **Catálogo, no validación obligatoria:** las aplicaciones usan `GET /zones` para sus desplegables. Si el servicio no responde, la app de mantenimiento vuelve a un campo de texto con validación de formato.

## Eventos Emitidos
- **Ninguno:** es un catálogo de cambios poco frecuentes que se consulta por REST.

## Ejecución de Tests
```bash
python -m unittest discover -s services/zones -p "test_*.py"
```