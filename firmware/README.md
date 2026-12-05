# Firmware

Firmware del controlador de SUNNYRAIN en **MicroPython** para **ESP32-S3-DevKitC-1 (N8R8)**.
Solo existe la versión en MicroPython (no hay versión en C).

- Versión actual: **SUNNYRAIN v1.2**
- Periféricos: pantalla táctil **Nextion NX4832K035** (UART, fija a **9600 baud**) y OLED **SH1106 1.3"** (I2C).
- Pines tomados del esquemático **SunnRain V5** ([`../hardware/sunnrain-pcb/`](../hardware/sunnrain-pcb/)).

## Archivos

| Archivo | Uso |
|---|---|
| `SUNNYRAIN.py` | Firmware de producción. Se copia a la flash como `main.py` |

Un solo firmware con los tiempos definitivos (ya no hay modo pruebas). La validación en banco se hace con un script de testeo que usa la consola de Thonny en lugar de la Nextion; no se sube al repo.

Dependencia: `sh1106.py` (driver de [robert-hh](https://github.com/robert-hh/SH1106)) debe estar en la flash del ESP32.

## Cómo cargar

1. Grabar MicroPython para ESP32-S3 (variante SPIRAM/octal para N8R8).
2. Con Thonny, copiar `sh1106.py` a la flash.
3. Copiar `SUNNYRAIN.py` a la flash como **`main.py`** para que arranque solo.

## Asignación de pines (SunnRain V5)

Cada salida pasa por un optoacoplador **4N25** (canal CHn) hacia MOSFET IRLZ44N, relé o servo.

| GPIO | Señal | Canal | Función |
|---|---|---|---|
| 12 | BOM1 | CH1 | Bomba de agua (5 V) |
| 13 | BOM2 | CH2 | Bomba de sales (5 V) |
| 14 | BOM3 | CH3 | Bomba de cloro diluido (5 V) |
| 11 | DREN | CH4 | Servo MG90S de drenaje (estrangula la manguera: cerrado −90°, abierto 0°) |
| 10 | NEBULA | CH5 | Relé K1 → pistola nebulizadora Steren (1200 W) |
| 9 | LUV | CH6 | Relé K2 → balastra de la lámpara UV-C |
| 46 | SERD/R | CH7 | Servo MG996R A del eje UV (derecho) |
| 3 | SERI/L | CH8 | Servo MG996R B del eje UV (izquierdo, espejo) |
| 8 | SECURITY | CH9 | Servo SG90 del seguro de puerta |
| 16 / 15 / 7 | LED1-3 | CH10-12 | Iluminación 12 V |
| 6 | NEBU_F | CH13 | 4N25 nuevo → nebulizador en frío |
| 17 / 18 | NEX_TX / NEX_RX | — | UART1 a la Nextion |
| 4 / 5 | OL_SCL / OL_SDA | — | I2C0 a la OLED (J4) |
| 40 / 41 / 42 | NIV_T1-3 | — | Sensores de los botes de agua / sales / cloro (J8) |
| 39 | NIV_TC | — | Sensor del tanque común (J8) |

Los cuatro sensores de nivel (39-42) quedan juntos en el header J3 de la DevKitC-1.

Libres: 1, 2, 21, 38, 47, 48. No usar: 0 (BOOT), 45 (strapping), 19/20 (USB), 43/44 (consola), 35-37 (PSRAM).

Los servos del eje usan GPIO46 y GPIO3, que son de strapping. Para el arranque normal no importan (basta GPIO0 en alto); el 46 solo debe estar en bajo al flashear MicroPython en modo descarga, y el LED del 4N25 a GND lo deja bajo (no le pongan pull-up). El firmware no manda pulso a los servos hasta la primera orden.

### Sensores de nivel (J8)

Sensores con pull-down externo de 1 kΩ. Solo detectan si hay o no hay líquido; los cuatro usan la misma lógica. Son **indicadores visuales** y pueden fallar: no detienen ningún ciclo ni forman parte de los objetivos del proyecto.

| Sensor | GPIO | 1 | 0 |
|---|---|---|---|
| Botes de 300 ml NIV_T1/T2/T3 | 40 / 41 / 42 | Hay líquido | Vacío |
| Tanque común NIV_TC | 39 | Lleno | Vacío |

Se evaluó usarlos para controlar el llenado y se encontraron errores y limitaciones mecánicas: la lógica de los botes estaba invertida en la configuración original (se corrigió a 1 = hay), y el sensor del común (dos láminas de cobre) leyó bien al principio, pero los residuos de sales y químico y la corrosión del cobre volvieron inestable su lectura. Por eso el común se llena por tiempo y su sensor está desactivado (`SENSOR_COMUN_ACTIVO = False`). Con `True` usa una interrupción (IRQ) sin filtro de rebote en el flanco de lleno.

## Ciclos

| Comando | Material | Método | Spray | Contacto | Duración total | Bote |
|---|---|---|---|---|---|---|
| M1 | Tela / Ropa | UV | — | — | 3 min | — |
| M2 | Lentes / Gafas | UV | — | — | 1 min | — |
| M3 | Audífonos | UV | — | — | 2 min | — |
| M4 | Cerámica / Utensilios | Sales | 1.2-1.5 s (pistola) | Sí | 30 s | sales |
| M5 | Billetera / Cuero | Sales | 1.2-1.5 s (pistola) | Sí | 30 s | sales |
| M6 | Cepillos / Plástico | Sales | 1.2-1.5 s (pistola) | Sí | 30 s | sales |
| M7 | Nebulización en frío | Cloro diluido | 10 s (NEBU_F) | Sí | 30 s | cloro |
| M8 | Limpieza de la resistencia | Agua | 10 s (pistola) | No | 10 s | agua |

**Los tiempos de contacto dependen de la ficha técnica del producto que se use** (concentración, superficie y nivel: sanitizar o desinfectar). El firmware solo los hace configurables en `MATERIALES`; los valores de la tabla son de demostración y están PENDIENTES de validar con la etiqueta del producto. El spray de sales es de 1.2 a 1.5 s después del precalentamiento (medido en banco); la pistola suelta líquido al calentarse y al apagarse, y con más spray se desbordaba. La niebla se asienta dentro de la misma fase «Actuando». Los ciclos UV suman 30 s de calentamiento con la lámpara fría (≥ 10 min apagada): 1.5, 2.5 y 3.5 min.

**Sensores y tiempos:** los sensores de nivel de los botes son auxiliares visuales (no pausan). El tanque común es el pivote: se llena por tiempo (3.2 s), cuenta los usos de cada bote y su sensor queda como seguro opcional. Como no hay sensor de vacío en el común y el drenaje puede perder un poco de líquido, por ahora el común se llena en cada ciclo; reutilizarlo cuando el líquido es el mismo queda para una versión posterior. Los tiempos del prototipo son cortos con fines demostrativos.

- **Spray y tiempo de contacto:** cada ciclo de líquido aplica el spray directo. Si el ciclo tiene contacto, la cámara se queda cerrada, con todos los actuadores apagados, hasta completar la duración total (fase «Actuando» en la OLED; page2 sigue con la cuenta regresiva del total). Si no tiene contacto, termina al acabar el spray. No hay espera de niebla: después viene el guardado (10 s con todo apagado y 12 s de drenaje: el servo abre la manguera a 0° y la cierra a −90°, soltando el pulso). `SUNNYRAIN.py` no escribe nada en la consola (`TERMINAL = False`); solo habla con la Nextion por UART1..
- **Interruptores:** el contacto de cada ciclo se activa con el último campo de `MATERIALES` (única fuente de los tiempos). Con `CONTACTO_ACTIVO = False` todos los líquidos terminan al acabar el spray. CANCEL durante el contacto pasa al guardado y a page3 «Proceso cancelado».
- **UV:** primero el eje lleva el foco a la posición de listo (69°), espera 0.5 s ya en posición (`TIEMPO_ASENTAR_EJE_MS`) y entonces prende la lámpara; la cuenta regresiva empieza con la UV encendida. Al terminar se apaga la UV, el eje regresa a guardado (−39°) y el guardado termina 0.5 s después de que llega. Ángulos del eje: guardado −39°, base 0°, abierto 69° (ajustados en banco el 02/12). Se suma el calentamiento de la lámpara (30 s) solo con la lámpara fría. Tiempos UV finales: 1, 2 y 3 min (el tubo se validó funcionando con 1 min); la dosis estimada con Philips TUV 8W queda como referencia (medir con radiómetro o tarjetas UV-C).

## Funcionamiento

```
SPLASH → MENU [→ PURGA si cambia el líquido] → VALIDANDO → DOSIFICANDO → PRECALENTANDO
       → CICLO (spray → Actuando) → GUARDANDO [→ PURGA si fue M7]
       → FINALIZADO (page3, espera el toque) → SPLASH (abre el seguro)
```

- **Llenado por tiempo con seguro del común:** la bomba trabaja `TIEMPO_LLENADO_MS` = 3.2 s (se midió 3.5 s; se deja margen) y se apaga. El sensor del común es un seguro opcional (`SENSOR_COMUN_ACTIVO`, hoy `False` porque las láminas de cobre se degradaron; mejora pendiente): con `True` corta la bomba si marca lleno antes y, si ya marcaba lleno sin bombear, VERIFICAR pide «Revisa tanque comun — Toca para continuar» (toque antes de 1 min sigue sin bombear; después, «Llenado fallido»; Cancelar hace el guardado). El HMI debe mandar `prints "W",0` al tocar page4.
- **Sensores de los botes = auxiliares visuales:** ya no pausan ni bloquean. Se ven en los checks de page4 y el menú avisa «Bote vacio: …». Si un bote se vacía, el aviso cada 2 usos y los checks visuales ayudan a detectarlo.
- **Conteo de botes (`/sunnyrain_botes.txt`):** cada llenado del común suma un uso al bote cuya bomba trabajó (también si pasó por VERIFICAR; la purga cuenta en el de agua). Cada 2 usos (`USOS_REVISAR_BOTE`), al final del ciclo y antes de page3, page4 pide «Revisa bote: … — Toca para continuar»; el toque pone la cuenta en 0. No bloquea ciclos.
- **Purga automática después de cada M7:** carga agua 3.2 s, la nebuliza con NEBU_F 2 s (PENDIENTE validar) y drena, antes de page3. La purga antes de un ciclo de sales o del M8 queda como respaldo si quedó pendiente.
- **Líquido del tanque común:** `/sunnyrain_comun.txt` registra el último líquido que entró al común (agua, sales o cloro). Antes de un ciclo de líquido se purga con agua si el común tenía sales o cloro distinto al del ciclo (si antes hubo agua, no se purga). Con el sensor del común activo, el atajo de «común ya lleno» solo se toma si el líquido es el mismo. Al encender la bomba de cloro la purga queda pendiente en ese momento, así que un M7 cancelado a media carga también se purga.
- **Seguro de puerta:** se cierra al elegir un ciclo y **solo se abre en el splash**, después del toque en page3. Cancelar, un error, un llenado fallido o un corte de luz también terminan en page3 (`lblFin` cambia de texto: «Proceso cancelado», «Detenido por error», «Llenado fallido») y esperan el toque. El SG90 va a 90° con 2.5 ms (bloqueada) y a 10° con 1.61 ms (libre) y suelta el pulso 500 ms después de llegar.
- **Mantenimiento:** cada ciclo M4-M7 suma un uso al empezar el spray. Con 3 usos se pide la Limpieza manual (M8) y se bloquean M4-M7 hasta hacerla.
- **Corte de luz:** `/sunnyrain_activo.txt` marca un ciclo en curso; al arrancar, si existe, se asegura la cámara y se termina en page3.
- **Memoria flash:** contadores (completados, cancelados y llenados fallidos), usos, purga pendiente, líquido del tanque común y tiempo sin uso se guardan en `/sunnyrain_*.txt`.
- **Reposo:** tras 60 s sin uso se apagan Nextion, OLED y LEDs. Si la pantalla se duerme en page3, al despertar regresa a page3.
- **Paro de emergencia:** botón RESET del ESP32 (los 4N25 quedan apagados).

## Trabajo futuro

- **Desagüe del tanque común (PENDIENTE):** el común (~100 ml) se drena en cada ciclo y se llena por tiempo; el firmware registra el último líquido y purga con agua al cambiar de líquido. Reutilizarlo cuando el líquido es el mismo necesita un sensor de vacío.
- **Sensor del tanque común (mejora pendiente):** cambiar las láminas de cobre por un flotador mecánico o electrodos de acero inoxidable, validarlo y reactivar el seguro (`SENSOR_COMUN_ACTIVO = True`).
- **Tiempos de contacto:** validar con la ficha técnica del producto (sales cuaternarias y cloro). En M5 (cuero) las sales cuaternarias no están validadas para superficies porosas.
- **DREN (GPIO11):** pasa a ser una válvula de estrangulamiento con servo sobre la manguera; confirmar si vacía la cámara, el tanque común o ambos (hoy la pantalla dice «Drenando cámara»).
- Vaciar el drenaje: abajo queda líquido y le quita presión al drenado, así que si el dren abrió en el proceso la OLED final dice «Vacia el drenaje» (en lugar de «Ciclo terminado» o del motivo).
- Eje UV: en guardado suelta el pulso 0.5 s después de llegar, como la puerta y el dren (sosteniendo zumbaba y gastaba corriente); en activado lo mantiene mientras está la UV y lo recupera al moverse otra vez.
- LEDs: solo en el splash, cuando se abre la puerta; apagados al arrancar, en el menú, en los avisos y durante el proceso.
- Pistola (M4-M6): precalentamiento según lo medido en banco el 04-dic (relé ON hasta que empieza a escupir: primer uso del día 26.33 s, 37 min sin uso 18.69 s, 4-7 min 6.33 / 6.89 / 7.31 / 9.25 s y recién usada 5.52 / 1.07 s), un poco menos por seguridad, y después el spray: fría (primer uso desde que se prende) 25 s + 1.2 s, enfriada (≥ 30 min sin uso, máquina prendida) 18 s + 1.2 s, tibia (5-30 min) 6.75 s + 1.5 s y caliente (< 5 min) 0.5 s + 1.5 s. Lo que suelta al apagarse queda en el asentamiento. M8 sigue con 10 s. El tiempo sin uso se mide con el reloj de la ESP mientras está prendida (también en reposo). Como no hay reloj con batería, no sabe cuánto estuvo apagada: si la flash dice que la pistola se había usado hace menos de 30 min al apagarse, arranca como tibia; si no, como fría.
- Drenaje abierto en el splash: saca lo que gotea de las bombas; se cierra al pasar al menú y la validación espera a que termine de cerrar.
- Validar en banco: purga por NEBU_F (2 s) y M7 completo (NEBU_F aún sin probar con líquido).
- Verificar en la Nextion que los textos de `lblFin` quepan.

## Historial

Ver [`CHANGELOG.md`](CHANGELOG.md).
