# Métricas de aprendizaje

Plugin de CTFd que agrega la página **Métricas** al panel de administración (`/admin/metricas`). La ven los administradores y los autores. Muestra cómo les fue a los equipos con cada desafío de la competencia, para que el autor pueda revisar y mejorar los desafíos.

Solo lee lo que CTFd ya guarda: envíos, pistas desbloqueadas, requisitos de los desafíos y fechas de la competencia. No pide datos nuevos a los estudiantes. Lo único que escribe son los umbrales de "Para revisar", en la configuración de la competencia.

## Qué muestra

- Un resumen de la competencia y los desafíos resueltos por cada equipo a lo largo de la jornada.
- **Para revisar**: los desafíos que quedan por debajo de los umbrales o que se comportaron como más difíciles que el nivel declarado.
- Tablas por desafío, por nivel, por categoría, por dimensión CIA, por habilidad y por equipo, que se pueden ordenar y descargar en CSV.
- La tabla de nivel declarado contra dificultad observada.

Los filtros permiten ver solo los desafíos del banco o todos, y elegir categoría, nivel, dimensión CIA, habilidad o un equipo.

## Cómo se calcula

| Indicador                       | Cálculo                                                                                                                                                                               |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Equipos que jugaron             | Equipos (o usuarios, en modo usuarios) con al menos un envío de una cuenta de estudiante durante la competencia. No cuentan administradores, autores ni cuentas ocultas o bloqueadas. |
| Con acceso                      | Equipos activos que resolvieron todos los requisitos previos antes del cierre, o que intentaron el desafío (por si los requisitos cambiaron durante la jornada).                      |
| Tasa de resolución              | Resolvieron ÷ equipos con acceso, y resolvieron ÷ equipos que jugaron.                                                                                                                |
| Incorrectos y pistas por equipo | Envíos incorrectos y pistas desbloqueadas ÷ equipos que lo intentaron.                                                                                                                |
| 1.ª resolución                  | Minutos desde el inicio de la competencia hasta la primera resolución.                                                                                                                |
| Dificultad observada            | Según la tasa con acceso: Fácil desde el 80 %, Medio desde el 50 %, si no Avanzado. Solo con al menos 3 equipos con acceso.                                                           |
| Avance por nivel                | Desafíos del nivel que resolvió el equipo ÷ desafíos del nivel.                                                                                                                       |

Solo cuentan los envíos y las pistas entre el inicio y el fin de la competencia. Los desafíos ocultos aparecen solo si alguien los jugó, y los requisitos que apuntan a desafíos borrados se ignoran, como hace CTFd. Los cortes son configurables desde el botón **Umbrales**. El nivel declarado sale de las etiquetas del desafío (por ejemplo `nivel: fácil`).

## Enlace por etiquetas

Las vistas agrupadas se arman con las etiquetas de cada desafío en la instancia, con el formato `clave: valor`:

| Etiqueta | Para qué sirve |
| --- | --- |
| `nivel: fácil` | Nivel declarado (también acepta `Basico`, `Intermedio`, `Avanzado` sueltos). |
| `cia: Confidencialidad` | Vista por dimensión CIA. Admite varios valores (`cia: Confidencialidad / Integridad`). |
| `habilidad: Observación` | Vista por habilidad. |
| `id: osint/viaje-sofi` | Código del desafío en el banco. Lo enlaza con el banco aunque se le cambie el nombre. |
| cualquier otra, como `origen: repositorio base` | Vista **Por etiqueta**, que agrupa por la clave que se elija. |

Los valores que solo cambian en tildes, mayúsculas, guiones o espacios se agrupan juntos (`ingeniería-social` e `Ingenieria social`).

Al importar desde el banco, el plugin del banco agrega solo `id:`, `cia:` y `habilidad:` a partir del bloque `pedagogy`. En una instancia que ya tenía los desafíos (por ejemplo, restaurada de un backup), el botón **Agregar etiquetas del banco** de esta página completa las que faltan; solo agrega, no borra ni cambia etiquetas. Si un desafío no tiene etiquetas `cia:` o `habilidad:` y está en el banco, se usan las del banco. La página muestra qué desafíos no tienen nivel, CIA o habilidad, porque esos quedan afuera de la vista agrupada correspondiente.

El tema `escuelas` solo muestra a los estudiantes la etiqueta de nivel, así que las demás no cambian lo que ven.

Las métricas describen el desempeño en la plataforma, no el aprendizaje. Para hablar de aprendizaje conviene leerlas junto con otras fuentes, como una encuesta o la observación docente.
