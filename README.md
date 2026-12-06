# LeakedCheck · Prototipo

Prototipo funcional de **LeakedCheck**, sistema centralizado de monitorización de credenciales comprometidas para pymes.
Proyecto de la asignatura *Planificación y Gestión de Proyectos Informáticos* (curso 2026-27, Grupo 16, `PRJ-2026-16`).

La aplicación vigila los correos de los dominios de una pyme, los consulta a diario en *Have I Been Pwned* y avisa al administrador cuando alguno aparece en una filtración de datos.

## Tecnologías

- Python 3.12 + Flask
- PostgreSQL 16
- Docker + Docker Compose

## Puesta en marcha rápida

```bash
cp .env.example .env        # en Windows (cmd): copy .env.example .env
docker compose up --build
```

Después, abrir <http://localhost:5000>.

## Desarrollo por incrementos

| Incremento | Contenido | Requisitos |
|---|---|---|
| 1 | Base Docker, acceso del administrador, dominios y correos, consulta a HIBP y registro de exposiciones | RF-01 a RF-04 |
| 2 | Alertas por correo electrónico | RF-05 |
| 3 | Panel con historial y estado de las incidencias | RF-06 |

El tutorial completo de despliegue se encuentra en el repositorio del grupo (`pgpi-2627-grupo16`).
