# Registro de verificaciones

API REST de demostración para registrar controles y resultados de pruebas por versión. Permite comparar el tiempo de respuesta y la proporción de resultados válidos entre escenarios. Los ejemplos usan datos ficticios. El servicio de demostración escucha en el equipo local.

## Arquitectura

El cliente usa Swagger UI o HTTP. Los routers validan la sesión y delegan en los servicios. Los esquemas Pydantic validan solicitudes y documentan las respuestas. Los servicios persisten cambios mediante sesiones SQLModel provistas por solicitud. Docker Compose conecta la API con PostgreSQL mediante la red interna y conserva los datos en el volumen records.

| Capa | Responsabilidad |
| --- | --- |
| app/routers | HTTP, códigos de estado y autenticación |
| app/schemas | Validación de entrada y representación de salida y de tablas |
| app/services | Lectura, guardado, actualización y borrado |
| app/core | Configuración, sesión por solicitud y tokens |
| checkpoints/modulo1.py | GET y POST con datos en memoria, validación inicial del esquema y Swagger |
| tests/test_api.py | Pruebas HTTP de integración y persistencia con SQLite temporal |

## Guía de inicio rápido

Requisitos: Python 3.12 y Docker Compose v2. Cloná este repositorio, entrá en la carpeta y ejecutá los comandos siguientes. El generador usa las variables de .env.example, crea .env y muestra una contraseña de demostración única. Guardala localmente para probar el login. El generador protege el archivo existente contra sobreescritura.

~~~sh
python -m venv .venv
# En Windows: .venv\Scripts\Activate.ps1
# En macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python scripts/setup_env.py
docker compose up --build -d
~~~

Abrí Swagger UI en http://127.0.0.1:18742/docs. En «Authorize» ingresá el usuario evaluador y la contraseña generada. Para el primer checkpoint, podés levantar una versión independiente sin base con el siguiente comando.

~~~sh
python -m uvicorn checkpoints.modulo1:app --port 18743
~~~

## Rutas y evidencia de seguridad

- GET /health devuelve el estado básico de la API.
- POST /token emite un JWT de corta duración al validar las credenciales.
- GET, POST, PUT y DELETE en /items/ y /runs/ consultan y mantienen los registros. Las rutas exigen un JWT válido. GET en las colecciones admite offset y limit.
- La entrada inválida devuelve 422, un registro inexistente devuelve 404 y borrar un control que tiene ejecuciones devuelve 409.
- La importación por huella devuelve 200 con el registro original al repetir la misma entrada. Una huella ya asociada a otros valores devuelve 409.

La prueba local con Docker Compose devolvió lo siguiente al llamar GET /items/ sin token.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/json

{"detail":"Credenciales ausentes, inválidas o vencidas"}
~~~

## Pruebas

~~~sh
python -m pytest -q
~~~

La suite incluye validación y OpenAPI del primer checkpoint, el contrato 401, contraseña incorrecta, token vencido, operaciones CRUD, rechazo de un registro inválido y recuperación de una ejecución al recrear la aplicación.

Salida observada con Python 3.12.14 y pytest 8.4.1.

~~~text
........                                                                 [100%]
8 passed, 12 warnings in 3.28s
~~~

Las advertencias informan deprecaciones en dependencias del cliente de pruebas y de SQLModel. La validación adicional con Docker Compose creó registros, repitió una importación sin duplicarlos, recreó ambos contenedores y confirmó que PostgreSQL devolvía los mismos registros.

## Registrar resultados locales

Creá un control con POST /items/ y guardá su ID. Para registrar un informe de un piloto compatible, ejecutá python scripts/registrar_resultados.py RUTA_AL_JSON --item-id ID. El programa solicita la contraseña y envía los agregados al servicio local. Una nueva ejecución del importador con el mismo archivo y el mismo control devuelve los registros existentes. GET /runs/ permite comparar el p95 y la tasa de respuestas válidas por escenario y versión.

## Referencias

- [Dependencias de sesión con SQLModel](https://sqlmodel.tiangolo.com/tutorial/fastapi/session-with-dependency/)
- [Flujo con JWT en FastAPI](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
