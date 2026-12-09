# Etiquetas

Plugin de CTFd para que todos los desafíos usen las mismas etiquetas. Las [Métricas](../metricas/README.md) agrupan por etiqueta: dos desafíos con la misma etiqueta suman sus estadísticas, vengan del banco, del script de carga con ctfcli o se hayan creado a mano.

## Qué agrega

- **Autocompletado en la edición de cada desafío** (pestaña Etiquetas):
  - sugiere primero la lista estándar y después las etiquetas que ya se usan en la instancia, con cuántos desafíos tiene cada una;
  - si se escribe una variante de una etiqueta existente (otra mayúscula, sin tilde, con guion), avisa y al apretar Enter carga la existente;
  - avisa si falta la clave, porque conviene el formato `clave: valor`.
- **Página Etiquetas** (`/admin/etiquetas`), para administradores y autores:
  - asignar una etiqueta a varios desafíos a la vez, por ejemplo los que se cargaron con el script de Python, con un filtro para ver solo los que no tienen tema, nivel, CIA o habilidad;
  - ver las etiquetas en uso con sus variantes, **unificar** las variantes en una sola y **quitar** una etiqueta de todos los desafíos;
  - editar la lista estándar. La inicial es la taxonomía de la tesis: `nivel`, `tema`, `cia`, `habilidad` y `origen`.

No guarda nada aparte de las etiquetas de CTFd y la lista estándar, que va en la configuración. No depende de los archivos del banco.
