# Generador de cojines de punto cruz

Diseño, 5 de diciembre de 2026.

## Para qué es

El usuario arma escenas de producto tipo IKEA para una tienda. Quiere generar cojines bordados en punto cruz, a medida, que ya salgan con el bordado puesto y listos para renderizar. El bordado debe verse como punto cruz real, también en primer plano.

Referencia visual: `patrones/FATIMA_.png`, foto del cojín real de la tienda (rectangular, Aida color hueso, aves y ramas en azul, verde azulado, mostaza y oliva, con el bordado hasta casi el borde).

## Objetivos

- Un panel en la barra lateral de Blender, "Cojín punto cruz", con un botón que crea el cojín.
- Tamaño a medida: ancho y alto en centímetros.
- El bordado sale de una imagen de patrón que elige el usuario, donde cada píxel es una puntada.
- El resultado se ve como punto cruz real: hilos con volumen, la pata de arriba de cada cruz siempre en el mismo sentido, tela Aida con sus agujeritos alineados con las puntadas, y variación entre puntadas.
- El cojín creado sigue funcionando en cualquier archivo .blend aunque el add-on no esté instalado.

## Fuera de alcance

- Convertir fotos, logos o ilustraciones a patrón. La entrada ya es una imagen cuadriculada. Sacar el patrón de la foto del cojín real es un trabajo aparte.
- Editar el patrón dentro de Blender.
- Exportar a otros programas o motores: no se hornean mapas de textura.
- Bordados que no sean punto cruz.
- Simulación de tela: la forma del cojín sale de una fórmula.
- Animación.

## Restricciones

- Blender 5.3 en Windows, instalado por Steam. Un solo archivo .py, que se instala como add-on desde Preferencias o se ejecuta desde el editor de texto.
- Un cojín de 45 cm con puntada de 5 mm son hasta ~84 × 84 puntadas (~7.000 cruces); en cojines grandes de 130 × 130 cm pueden llegar a 250 × 250 (62.500 cruces). Las puntadas van como instancias, nunca como geometría realizada, para que el archivo no pese.
- La interfaz va en español.

## Enfoques

| | Qué es | A favor | En contra |
|---|---|---|---|
| A. Panel + modificador (elegido) | Un add-on con panel y botón que crea el cojín; por dentro es un modificador de Geometry Nodes | Cómodo para hacer muchos cojines; el cojín es autónomo | Hay que instalar el add-on una vez |
| B. Solo modificador | El mismo modificador, sin panel | Menos código | La interfaz son campos sueltos en el modificador |
| C. Mapas de textura | Un script genera color, relieve y normales; el cojín lleva un material estándar | Liviano y exportable | De cerca no se ve como hilo real |

Se eligió A porque es lo que pidió el usuario: un panel donde generar cojines.

## Cómo se construye

### Entrada

- **Patrón**: una imagen en la que cada píxel es una puntada. Los píxeles transparentes no llevan puntada. Hay una casilla para ignorar un color de fondo, para patrones exportados sin transparencia. El botón "Crear cojín" exige una imagen.
- **Tamaño**: ancho y alto del cojín en centímetros, grosor, y margen de Aida sin bordar alrededor del patrón.
- **Telas**: color de la Aida del frente y color de la funda del dorso.

### Tamaño de puntada

La puntada no se elige: sale de los otros datos. Es la más grande que cabe en el cojín dejando el margen pedido. El panel muestra el tamaño resultante en milímetros.

La puntada mínima es de 5 mm. Si con el patrón y el tamaño elegidos saliera menor, el panel lo avisa y no crea el cojín: hay que usar un patrón con menos píxeles o un cojín más grande.

### Geometría

El cojín es un objeto de malla con un modificador de Geometry Nodes que construye tres cosas:

1. **El frente**: una malla con una celda por puntada, más un anillo de celdas de margen, centrada y a la medida exacta del cojín. Lleva la tela Aida.
2. **El dorso**: la misma forma invertida, con la tela de funda. Frente y dorso se unen en el borde.
3. **Las puntadas**: una cruz de hilo por cada celda con color del patrón, instanciada sobre el frente y orientada según la normal de la superficie.

El frente y el dorso son una almohada hecha con una fórmula (panza suave, esquinas pinchadas). El borde es la unión de las dos caras, sin costura ni vivo.

Como en el cojín real, el bordado llega hasta casi el borde: el margen es Aida sin bordar, no otra tela.

### Puntadas

- Cada cruz son dos patas de hilo que se cruzan. La pata de arriba va siempre en el mismo sentido en todas las cruces.
- Las patas son hilo con volumen, no planos, y se hunden un poco en los agujeritos de la tela en los extremos.
- Cada cruz varía un poco: largo, grosor, giro y brillo, con una semilla fija para que el resultado sea repetible.
- El color de cada cruz sale de su píxel en el patrón.

### Materiales

- **Hilo**: lana fina de ~2,5 mm de calibre (mate, con pelusilla/Sheen), color desde la instancia.
- **Tela Aida**: con la trama y los agujeritos generados en el shader, alineados con la cuadrícula de puntadas.
- **Tela de funda**: con una trama fina.

Los tres materiales se crean una vez por archivo y los comparten todos los cojines. El color de cada tela va como atributo de la malla, para que cada cojín tenga el suyo.

### Panel

Campos: ancho, alto, grosor, margen, imagen del patrón, color de Aida, color de funda, casilla y color de fondo a ignorar. Botón "Crear cojín".

### Salida

Un objeto "Cojín punto cruz" en el cursor 3D, de pie y mirando al frente, con el modificador ya configurado. Desde el modificador se pueden cambiar todos los valores en vivo, sin el add-on. El grupo de nodos se crea una vez por archivo y lo comparten todos los cojines; cada cojín solo guarda sus valores de entrada.

La imagen del patrón se empaqueta dentro del .blend al crear el cojín, para que el cojín sea autónomo. Si el PNG cambia en disco, hay que recargar la imagen o crear el cojín de nuevo.

## Decisiones que tomé yo

- El tamaño de puntada se deduce, no se elige.
- El frente entero es Aida, como en el cojín real; la tela de funda queda para el dorso. Son dos colores distintos.
- Margen por defecto: 1,5 cm de Aida sin bordar.
- El patrón entra como imagen; los colores del hilo son los de la imagen, sin mapear a una carta de colores de hilo real.
- El cojín se crea de pie, con el frente hacia la vista frontal de Blender.
- Sin costura ni vivo en el borde en esta versión.
- Valores por defecto: 45 × 45 cm, 12 cm de grosor, Aida color hueso.

## Para quien lo construya

- La API de Blender 5.3 difiere de versiones anteriores: hay que comprobar en la instalación del usuario los nombres de nodos y la forma de asignar valores al modificador. Comprobado hasta ahora: el nodo Random Value ya no tiene tipo color, y los colores por instancia se ven igual en Cycles y en EEVEE.
- El árbol de nodos se construye por script.
- La tela Aida y la tela de funda son procedurales: no hay archivos de textura externos.
- El modificador recibe las puntadas del patrón (ancho y alto en píxeles) como entradas, y el add-on las rellena al crear el cojín. Si el usuario cambia la imagen desde el modificador, tiene que actualizar esas dos entradas.
- Hace falta un patrón de prueba generado por script para verificar, hasta que haya un patrón real en cuadrícula.

## Verificación

- Una comprobación automática sin interfaz: con un patrón de prueba, crear el cojín y verificar que el número de instancias de puntada es igual al número de píxeles con color, y que el cojín mide lo pedido.
- Un render de prueba en primer plano con Cycles, comparado con la foto del cojín real, para revisar a ojo que las cruces, la dirección de las patas, los agujeritos de la Aida y la forma de la almohada se ven bien.
- Una prueba de carga con un patrón de 250 × 250 sobre un cojín de 130 × 130 cm para confirmar que el archivo sigue liviano.
