# Deporteca

Deporteca es un buscador de servicios deportivos en España: clubes, asociaciones, gimnasios, piscinas y centros deportivos. El público busca por deporte, ubicación, sexo, categoría de edad o tipo de competición y ve los resultados en un mapa y en un listado. Las entidades se registran para aparecer en el buscador, y la administración revisa y aprueba cada alta.

## Componentes

| Carpeta | Qué es | Tecnología |
|---|---|---|
| `deporteca_frontend/` | Aplicación web: buscador público y «Mi espacio» para los gestores de lugares | React 18 (Vite), Tailwind CSS, Leaflet |
| `deporteca_project/` | API, base de datos y panel de administración (`/admin/`) | Django 5.2, Django REST Framework, django-filter, PostgreSQL |
| `docs/` | Esta documentación | Zensical |

## Estado del proyecto

El proyecto está en desarrollo y todavía no tiene despliegue en producción. Funciona en local con el backend en `http://127.0.0.1:8000` y el frontend en `http://localhost:3000`.

Ya están hechos el buscador con mapa, las cuentas de gestores, el alta en 3 pasos, los artículos y el ranking. Lo que falta para abrir el piloto (dominio, correo real, textos legales, contenido…) y las decisiones que se pueden cambiar están en [Traspaso](traspaso.md). Los detalles técnicos pendientes, en [Problemas conocidos](problemas-conocidos.md).

El plan, con sus fases y fechas, está en los [milestones de GitHub](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/milestones).

## Por dónde empezar

- **Quiero ver todo lo que hace la web** → [Qué puede hacer Deporteca](funcionalidades.md)
- **Quiero aprobar lugares, marcar cuotas o publicar artículos** → [Manual de administración](manual-administracion.md)
- **Quiero saber qué queda por decidir y por hacer** → [Traspaso](traspaso.md)
- **Quiero arrancar el proyecto en mi máquina** → [Puesta en marcha](puesta-en-marcha.md)
- **Quiero entender cómo funciona** → [Arquitectura](arquitectura.md)
- **Quiero saber qué datos se guardan** → [Modelo de datos](modelo-de-datos.md)
- **Quiero entender cómo se da de alta una entidad** → [Ciclo de vida de una entidad](ciclo-de-vida-entidad.md)
- **Quiero llamar a la API** → [API](api.md)
