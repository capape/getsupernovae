# GetSupernovae

## Introducción

GetSupernovae es un programa de escritorio que te avisa de las supernovas descubiertas recientemente y te dice cuáles puedes observar desde tu lugar de observación.

Con él puedes:

- Descargar la lista más reciente de supernovas y filtrarla por magnitud y fecha.
- Calcular cuándo es visible cada supernova desde tus lugares de observación.
- Buscar galaxias adecuadas para una noche de observación, según fecha, lugar, duración, altura mínima, magnitud y tamaño.
- Generar cartas celestes adaptadas al campo de visión de tu equipo.
- Exportar los resultados a un archivo PDF.

## Requisitos e instalación

Necesitas un ordenador con Python 3.10 o superior (se recomienda la 3.11) y conexión a internet para descargar la lista de supernovas. La búsqueda de galaxias funciona sin conexión con el catálogo incluido.

Si te has decargado el [ejecutable de Windows](https://github.com/capape/getsupernovae/releases), bastará con abrirlo y puedes saltar directamente a “Primeros pasos”. En caso contrario, instala el programa así:

1. Descarga o clona el repositorio `https://github.com/capape/getsupernovae` y abre una terminal dentro de la carpeta.
2. Crea un entorno virtual con `python -m venv .venv`.
3. Actívalo. En Linux y macOS: `source .venv/bin/activate`. En Windows: `.venv\Scripts\activate`.
4. Instala las dependencias con `pip install -r requirements.txt`.
5. Inicia el programa con `python getsupernovae.py`. En Linux también puedes usar `./getsupernovae.sh`.

La próxima vez que quieras usarlo, activa de nuevo el entorno virtual (paso 3) y ejecuta el paso 5.

En el primer arranque el programa crea sus archivos de configuración en tu carpeta de usuario (en Linux, `~/.config/getsupernovae/`). Incluyen un lugar de observación por defecto, Sabadell.

## Primeros pasos

Al abrir el programa verás el **Espacio de descubrimiento**, con tres zonas:

- **Filtros** (a la izquierda): ahí defines tu noche de observación y los criterios de búsqueda. Se pueden ocultar con el botón “Ocultar filtros”.
- **Resultados** (en el centro): la lista de objetos encontrados.
- **Detalles** (a la derecha): datos del objeto seleccionado, su gráfica de visibilidad y los botones de acción. El botón “Mostrar detalles” alterna entre esta vista y la lista de resultados.

En la parte superior eliges qué buscar: **Supernovas** o **Galaxias**. También están ahí los botones **Configuración** y **Modo oscuro**.

![Main window](./img/supernova-home.png)

Para tu primera búsqueda:

1. En «Configuración de observación», pulsa el selector de fecha y hora para elegir la **Fecha de observación** y la **Hora de inicio**, y después indica las **Horas de observación**. La hora de inicio usa el formato de 24 horas `HH:MM` (por ejemplo, `22:30`), con minutos en incrementos de 5.
2. Elige tu **Sitio**. Si tu lugar no aparece, añádelo como se explica más abajo.
3. Elige el **Idioma** del programa (inglés, español o catalán) si lo necesitas.
4. En “Criterios de supernovas” indica la **Magnitud máx.** y cuántos días atrás buscar (**Buscar los n días previos**).
5. Pulsa **Actualizar búsqueda**.

El selector de fecha y hora se inicia con la fecha y hora locales actuales cada vez que se abre el programa. La lista se rellena con las supernovas encontradas. Haz clic en una para ver sus datos a la derecha.

## Guía de funciones

### Buscar supernovas

1. Selecciona **Supernovas** en la parte superior.
2. Pulsa el selector de fecha y hora para elegir la fecha y la hora de inicio en formato de 24 horas `HH:MM`. Ajusta la duración de la observación en horas y elige el sitio.
3. Indica la **Magnitud máx.** (solo se mostrarán las supernovas más brillantes que ese valor) y los días previos que quieres consultar.
4. Opcionalmente, rellena **Latitud mín.** (altura mínima sobre el horizonte) y elige una **Ventana de visibilidad**.
5. Pulsa **Actualizar búsqueda**.

![Supernova results](./img/supernova-results.png)

El programa guarda los datos descargados. Si quieres obtener las últimas novedades aunque ya tengas datos recientes, pulsa **Forzar descarga**. La lista indica la fecha de la última actualización.

Cada fila de resultados muestra nombre, tipo, magnitud, fecha, hora de observación, galaxia anfitriona, constelación y coordenadas (AR y Dec). Haz clic en el título de una columna para ordenar por ella.

### Ver los detalles de una supernova

Al seleccionar una fila, el panel de la derecha muestra su tipo, magnitud, galaxia anfitriona, constelación y coordenadas. También indica si es visible durante tu observación y su altitud máxima, y dibuja su gráfica de visibilidad.

![Supernova detail](./img/supernova-detail.png)

Desde ese panel (sección **Acciones**) puedes:

- **Abrir imagen DSS**: abre en tu navegador una imagen del cielo de esa zona.
- **Generar carta celeste**: crea un mapa de estrellas alrededor de la supernova (ver más abajo).
- **Ignorar SN seleccionada**: la añade a la lista de supernovas ignoradas para que no vuelva a aparecer.
- **Editar SN ignoradas**: abre la lista de ignoradas para corregirla a mano.

### Buscar galaxias

1. Selecciona **Galaxias** en la parte superior. Los datos de fecha, hora, sitio, duración, visibilidad y altura mínima son los mismos que usas para las supernovas.
2. En “Criterios de galaxias” indica la magnitud V mínima y máxima, el eje mayor mínimo y máximo (en minutos de arco) y la **Morfología**: cualquiera, espiral, elíptica o irregular.
3. Pulsa **Buscar galaxias**.

![Galaxy home](./img/galaxy-home.png)

Por defecto se usa el catálogo OpenNGC incluido en el programa, que funciona sin conexión. Si marcas **Buscar en SIMBAD en línea**, se consulta el servicio SIMBAD en su lugar. Los resultados de ambos no se mezclan.

Los resultados incluyen magnitud, distancia, tamaño, morfología, tipo de Hubble, constelación, altitud y hora de tránsito (cuando el objeto está más alto). Puedes ordenar por distancia, tránsito, constelación, altitud o nombre.

![Galaxy results](./img/galaxy-results.png)

### Añadir o cambiar tu lugar de observación

1. Pulsa el botón con el icono de edición que hay junto al desplegable **Sitio**.
2. Escribe el nombre del sitio, su latitud y longitud en grados, y su altura en metros. La latitud debe estar entre -90 y 90, y la longitud entre -180 y 180.
3. Pulsa **Añadir** o **Guardar**. Para quitar un sitio, selecciónalo y pulsa **Eliminar**.

![Location edit](./img/location-edit.png)

### Ventanas de visibilidad

Una ventana de visibilidad limita la zona del cielo que te interesa, por ejemplo la que no tapan los edificios de tu terraza. Se define con altura mínima y máxima, y acimut mínimo y máximo, todo en grados. Para crearlas, pulsa el botón de edición junto a **Ventana de visibilidad**. Cada ventana lleva un nombre; si ya existe, el programa te pregunta si quieres sobrescribirla.

![Visibility window edit](./img/visibility-window-edit.png)

### Cartas celestes

La carta celeste es un mapa de estrellas centrado en el objeto, con el tamaño del campo de visión de tu equipo. Para generarla:

1. Elige el **Perfil de equipo** (ver la siguiente sección).
2. Selecciona un resultado y pulsa **Generar carta celeste**.
3. En la ventana de la carta puedes acercar o alejar con los botones **+** y **-**, y volver al tamaño normal con **100%**.

La carta usa estrellas del catálogo Gaia y necesita conexión a internet. Si no se encuentra ninguna estrella para ese objeto, el programa te lo indica.

![Sky Chart](./img/skychart.png)

### Configuración y perfiles de equipo

El botón **Configuración** abre una ventana con tres pestañas:

- **Equipment** (equipo): un perfil agrupa un telescopio y una cámara. Rellena el nombre del perfil, el nombre y la apertura (mm) y distancia focal (mm) del telescopio, y el nombre, el tamaño de píxel (µm) y las dimensiones del sensor (en píxeles) de la cámara. El programa calcula y muestra el campo de visión (FOV). Usa **New**, **Add / Update profile** y **Delete profile** para gestionarlos.
- **PDF**: tamaño del campo de las cartas celestes que se incluyen en el PDF, en minutos de arco (30 por defecto).
- **3rd Party APIs**: direcciones de los servicios externos que consulta el programa. Normalmente no hace falta tocarlas; el botón **Default** restaura el valor original.

Pulsa **Save** para guardar los cambios o **Cancel** para descartarlos.

![Equipment profile configuration](./img/equipment-profile-configuration.png)

### Exportar resultados

Los botones de la parte inferior de la lista de resultados permiten:

- **PDF**: genera un informe con los resultados. Si marcas **Con carta celeste**, incluye una carta celeste por cada supernova. Al terminar, el programa te ofrece abrir el archivo.
- **TXT**: exporta el texto de los resultados.
- **Gráfico de visibilidad**: muestra en una ventana la visibilidad de todas las supernovas de la lista.
- **Salir**: cierra el programa.

#### Ejemplo PDF

![Example pdf](./img/pdf-example.png)

Puedes descargar este [ejemplo de PDF generado ](./pdf-example.pdf)

#### Ejemplo gráfico de visibilidad

![Visibility graph](./img/supernova-visibility.png)

### Idioma y modo oscuro

El desplegable **Idioma** cambia el idioma del programa (inglés, español o catalán). El interruptor **Modo oscuro** cambia los colores de la interfaz, útil para usarlo de noche sin perder la visión nocturna.

## Solución de problemas

| Problema | Qué hacer |
| --- | --- |
| El programa no se abre o falla al arrancar | Comprueba que usas Python 3.10 o superior y que has activado el entorno virtual e instalado las dependencias con `pip install -r requirements.txt`. El programa necesita una pantalla, así que no funciona en un servidor sin entorno gráfico. |
| Aparece “Sin resultados” | Sube la magnitud máxima, aumenta los días previos, reduce la altura mínima o elige una ventana de visibilidad más amplia. Revisa también que la supernova no esté en tu lista de ignoradas. |
| Aparece “Busca supernovas primero” | Pulsa **Actualizar búsqueda** antes de abrir el gráfico de visibilidad, el PDF o el TXT. |
| La lista no muestra novedades recientes | Pulsa **Forzar descarga** para obtener de nuevo los datos. |
| Error de descarga o de certificado SSL | Comprueba tu conexión a internet. Si el error continúa, puede deberse al servidor de origen; inténtalo más tarde. |
| “La supernova seleccionada no tiene coordenadas” | Ese objeto no se puede mostrar en imagen DSS ni en carta celeste. Elige otro. |
| “No se encontraron fuentes de Gaia para esta supernova” | No se pudo dibujar la carta celeste de ese objeto. Prueba con otro objeto o con un perfil de equipo de campo distinto. |
| “No hay ningún navegador disponible” | Instala o configura un navegador web en tu ordenador; la imagen DSS se abre en él. |
| No encuentro mis sitios o ignoradas | Los archivos `sites.json` y `old_supernovae.txt` están en la carpeta de configuración del programa (en Linux, `~/.config/getsupernovae/`). Si faltan, el programa los vuelve a crear con valores por defecto. |

Si el problema no aparece aquí, abre una incidencia en la página del proyecto: [github.com/capape/getsupernovae](https://github.com/capape/getsupernovae).

## Preguntas frecuentes

**¿De dónde salen los datos de las supernovas?** Se descargan del sitio Rochester Astronomy (rochesterastronomy.org), que recopila los descubrimientos recientes.

**¿Puedo buscar galaxias sin internet?** Sí. El catálogo OpenNGC viene incluido con el programa. Solo necesitas conexión si activas la búsqueda en SIMBAD o si generas cartas celestes.

**¿Cómo se calcula la distancia de una galaxia?** Se usa el valor medido del catálogo cuando existe. Si no, se estima a partir del desplazamiento al rojo, con una constante de Hubble de 70 km/s/Mpc. El panel de detalles indica cuál de los dos casos es.

**¿Qué significa que una supernova sea “visible durante esta observación”?** Que, en la fecha, la hora y la duración que has indicado, el objeto está por encima de la altura mínima y dentro de tu ventana de visibilidad.

**¿Cómo dejo de ver una supernova que no me interesa?** Selecciónala y pulsa **Ignorar SN seleccionada**. Para deshacerlo, usa **Editar SN ignoradas** y borra su nombre de la lista.

**¿Puedo usar el programa en otro idioma?** Sí, desde el desplegable **Idioma**: inglés, español o catalán.

**¿Qué licencia tiene?** GetSupernovae es software libre bajo licencia GPL-3.0. Los datos del catálogo OpenNGC se distribuyen bajo CC BY-SA 4.0.
