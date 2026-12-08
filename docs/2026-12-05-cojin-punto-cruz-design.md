# Generador de cojines de punto cruz
Diseño, 5 de diciembre de 2026 (actualizado con físicas de tela, lana y costura de borde).

## Para qué es
El usuario arma escenas de producto tipo IKEA para una tienda. Quiere generar cojines bordados en punto cruz, a medida, que ya salgan con el bordado puesto, costura perimetral y listos para simular física (caer y deformarse sobre sofás o pisos) y renderizar. El bordado debe verse como punto cruz real en lana, también en primer plano.

Referencia visual: `patrones/FATIMA_.png`, foto del cojín real de la tienda (rectangular, Aida color hueso, aves y ramas en azul, verde azulado, mostaza y oliva, con el bordado hasta casi el borde).

## Objetivos
- Un panel en la barra lateral de Blender, "Cojín punto cruz", con un botón que crea el cojín.
- Tamaño a medida: ancho y alto en centímetros.
- El bordado sale de una imagen de patrón que elige el usuario, donde cada píxel es una puntada.
- El resultado se ve como punto cruz real en lana: hebras con volumen y pelusilla, la pata de arriba de cada cruz siempre en el mismo sentido, tela Aida con sus agujeritos alineados con las puntadas, costura/ribete en el borde y variación natural entre puntadas.
- Comportamiento físico real: el cojín puede soltarse y deformarse contra sofás u otros objetos mediante simulación de tela con presión interna, sin que las puntadas se desalineen ni se despeguen.
- El cojín creado sigue funcionando en cualquier archivo `.blend` aunque el add-on no esté instalado.

## Fuera de alcance
- Convertir fotos, logos o ilustraciones a patrón. La entrada ya es una imagen cuadriculada.
- Editar el patrón dentro de Blender.
- Exportar a otros programas o motores: no se hornean mapas de textura.
- Bordados que no sean punto cruz.

## Restricciones
- Blender 5.3 en Windows, instalado por Steam. Un solo archivo `.py` (`cojin_punto_cruz.py`), que se instala como add-on desde Preferencias o se ejecuta desde el editor de texto.
- Escala física real: la celda de puntada (distancia de centro a centro entre los orificios donde cruzan las lanas) tiene un **mínimo de 5 mm**. El calibre de cada hebra de lana es de **~2,5 mm** (lana fina de 4 hebras) a **3,5 mm** (lana gruesa).
- Un cojín de 45 cm con puntada de 5 mm admite hasta ~84 × 84 puntadas (~7.000 cruces); en cojines grandes de 130 × 130 cm pueden llegar a 250 × 250 (62.500 cruces). Las puntadas van como instancias, nunca como geometría realizada, para que el archivo no pese.
- La interfaz va en español.

## Arquitectura: pila de 3 modificadores
Para combinar simulación física fluida con miles de puntadas instanciadas y portabilidad sin add-on, cada cojín se construye con una pila de tres modificadores nativos en serie:

| Orden | Modificador | Tipo | Qué hace |
|---|---|---|---|
| **1** | `Cojín Base` | Geometry Nodes | Construye la funda cerrada (frente de Aida + dorso de funda) con forma inicial inflada, bordes pellizcados de costura y atributos UV/tela anclados a la malla. |
| **2** | `Física Tela` | Cloth (Tela) | Simula la funda base con **Presión interna (*Pressure*)** y colisiones. Al darle *Play* (`Espacio`), el cojín cae, se aplasta y forma arrugas reales sin simular cada hilo por separado. Se puede activar/desactivar desde el panel. |
| **3** | `Cojín Bordado` | Geometry Nodes | Lee la funda ya deformada por la física, instancia las puntadas alineadas tanto a la normal como a la tangente de cada celda, y genera el cordón/ribete de costura siguiendo el borde deformado. |

## Cómo se construye

### Entrada
- **Patrón:** imagen donde cada píxel es una puntada. Los píxeles transparentes no llevan puntada. Incluye casilla para ignorar un color de fondo (para patrones sin transparencia). El botón "Crear cojín" exige una imagen.
- **Tamaño:** ancho y alto del cojín en centímetros, grosor, margen de Aida sin bordar alrededor del patrón, y grosor del cordón de costura perimetral (en milímetros; `0` para costura plana sin cordón).
- **Telas:** color de la Aida del frente y color de la funda del dorso.
- **Física:** casilla para activar/desactivar la física de tela al crear el cojín.

### Tamaño de puntada
La puntada no se elige: se calcula automáticamente como la más grande que cabe en el cojín dejando el margen pedido. El panel muestra el tamaño resultante en milímetros.
La puntada mínima es de **5 mm**. Si con el patrón y el tamaño elegidos saliera menor, el panel lo avisa y deshabilita la creación: hay que usar un patrón con menos píxeles o un cojín más grande.

### Geometría y costura del borde
1. **Frente:** malla cuadriculada con una celda por puntada más un anillo de celdas de margen, centrada y a la medida exacta del cojín. Almacena las coordenadas de cuadrícula (`uv_puntada`) antes de deformar para que el bordado y los agujeros de la Aida permanezcan fijos aunque el cojín caiga o se doble.
2. **Dorso:** misma forma invertida con la tela de funda.
3. **Costura del borde:** frente y dorso se sueldan formando una malla cerrada (indispensable para que la presión interna de *Cloth* funcione correctamente) con un leve pellizco perimetral y mayor rigidez de costura. En el tercer modificador, se extrae el lazo de aristas del perímetro deformado y se barre un cordón fino de costura con el material de la funda.

### Puntadas (lana)
- Cada cruz son dos patas de lana con perfil ovalado achatado (calibre ~2,5 mm sobre celda de 5 mm). La pata superior siempre cruza en el mismo sentido y describe un arco suave por encima de la inferior, hundiéndose en los agujeritos en los extremos.
- Cada cruz alinea su eje Z con la normal de la cara deformada y su eje X con la tangente de la cuadrícula de la tela, evitando que las cruces roten respecto a los agujeros cuando el cojín cae de lado.
- Variación sutil por puntada (escala, giro e intensidad de color) con semilla fija.

### Materiales (procedurales)
- **Hilo (lana):** acabado mate con alta rugosidad y pelusilla superficial (*Sheen*), color leído desde la instancia.
- **Tela Aida:** trama tejida y agujeritos generados en el shader a partir de `uv_puntada`, alineados 1:1 con las puntadas.
- **Tela de funda:** trama fina y acabado textil mate para el dorso y el cordón de costura.

## Salida
Un objeto `"Cojín punto cruz"` en el cursor 3D, de pie y mirando hacia `-Y`, con los 3 modificadores configurados y la imagen del patrón empaquetada dentro del `.blend`. Si se coloca sobre un sofá o suelo con modificador *Collision* y se reproduce la línea de tiempo, el cojín cae y se amolda manteniendo intacto el bordado.