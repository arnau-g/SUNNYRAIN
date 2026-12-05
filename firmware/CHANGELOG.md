# Changelog — Firmware

Cambios por versión del firmware.

## SUNNYRAIN v1.2
- Tiempo de contacto por ciclo: después del spray directo la cámara queda cerrada, con todo apagado, hasta completar la duración total. M4-M6: 7 s de spray / 60 s; M7: 20 s de NEBU_F / 600 s; M8 sin contacto (10 s). UV sin cambios.
- `MATERIALES` agrega la duración total y un interruptor de contacto por ciclo; `CONTACTO_ACTIVO = False` hace que todos los líquidos terminen al acabar el spray.
- Fase «Actuando» en la OLED; page2 sigue con la cuenta regresiva del total; CANCEL durante el contacto pasa al guardado y a page3 «Proceso cancelado».
- Registro del líquido del tanque común en flash (`/sunnyrain_comun.txt`). Purga con agua antes de un ciclo si el común tenía sales o cloro distinto al del ciclo. El atajo de «común ya lleno» solo se toma con el mismo líquido; si hay otro, se avisa en la consola (desagüe del común PENDIENTE).
- La purga queda pendiente al encender la bomba de cloro (antes, al terminar el llenado): un M7 cancelado o fallido a media carga también se purga.
- La resistencia de la pistola se marca como usada al apagarse la pistola y no al final del ciclo, para que el precalentamiento sea correcto después de un contacto largo.
- `SUNNYRAIN_pruebas.py`: M4-M7 con 30 s en total.
- Pines reasignados (los canales CHn siguen igual): BOM1/2/3 → GPIO12/13/14, DREN → 11, pistola K1 → 10, UV K2 → 9 (igual), servo derecho A → 46, servo izquierdo B → 3, SECURITY → 8, LED1/2/3 → 16/15/7, NEBU_F → 6, NIV_TC → 39 (los cuatro sensores 39-42 juntos), OLED SCL/SDA → 4/5.
- Purga manual: page4 «Cambio de liquido en el tanque comun».
- Eje UV: ángulos validados en banco (01/12), guardado/cerrado −35°, base 0°, abierto/listo 73° (antes −50°/60° y 35°/−80°).
- Ciclos UV: primero el foco llega a la posición de listo y después se prende la lámpara; la cuenta regresiva y el calentamiento empiezan con la UV encendida (fase «Abriendo foco» en la OLED mientras se mueve).
- Tiempos ajustados en banco: spray de sales 7 s (la cámara queda llena de niebla) con 60 s en total para M4-M6; M8 10 s; purga por NEBU_F 2 s (PENDIENTE); precalentamiento largo de la pistola 31 s (medido 28-31 s en frío). En pruebas, M4-M7 duran 30 s en total. Los tiempos de contacto quedan PENDIENTES de validar con la ficha técnica del producto.
- Sensor del tanque común «super sensible»: sin filtro de rebote y con interrupción (IRQ) en el flanco de lleno; cualquier pulso, por corto que sea, cuenta como lleno y corta la bomba. El pulso se rearma justo antes de cada llenado.
- Scripts de banco fuera del repo (prueba de servos, sensores de nivel con el LED RGB y NEBU_F); la tarjeta aparte de NEBU_F quedó funcionando (ver `hardware/sunnrain-pcb/README.md`).
- Llenado del común **por tiempo**: la bomba trabaja `TIEMPO_LLENADO_MS` = 3.5 s (medido) y se apaga. El sensor del común es un seguro opcional (`SENSOR_COMUN_ACTIVO`, hoy `False` porque el sensor está dañado): con `True` corta la bomba si marca lleno antes y, si ya marcaba lleno sin bombear, VERIFICAR pide «Revisa tanque comun — Toca para continuar» (toque antes de 1 min sigue sin bombear; después, «Llenado fallido»; Cancelar hace el guardado). El HMI debe mandar `prints "W",0` al tocar page4.
- La OLED ya no promete resultados: la pantalla final dice «Ciclo terminado» (antes «Desinfeccion exitosa!») y la fase UV encendida «En proceso» (antes «Desinfectando»).
- Spray de sales (M4-M6) se queda en 7 s (validado en banco el 01/12: con 10 s sobraba). Precalentamiento largo de la pistola 29 s (medido 01/12; antes 31 s). Drenado 7 s (antes 20 s): el servo abre la manguera y la cierra, y suelta el pulso en ambas posiciones (con pulso continuo se quemó el MG90S estrangulando la manguera).
- Drenaje: cerrado −90° (500 µs, aprieta la manguera) y abierto 0° (1.5 ms, drena); se mueve en rampa, 1° cada 25 ms (~2.3 s de −90° a 0°), para no golpear la manguera. `ServoSimple` acepta `paso_ms` (0 = directo, como la puerta).
- Sensores de los botes invertidos: **1 = hay**, 0 = vacío (con el bote lleno el pin da 1). Un cable suelto lee 0 por el pull-down y se toma como vacío. El común sigue en 1 = lleno.
- Sensores de los botes como auxiliares visuales: ya no pausan ni bloquean (se quita la pausa «Bote vacío» y el bloqueo global por defecto; el menú avisa «Bote vacio»). Conteo por bote con el común (`/sunnyrain_botes.txt`): cada 2 usos, al final del ciclo, AVISO_BOTE pide revisarlo con un toque.
- `TERMINAL = False` en `SUNNYRAIN.py`: el firmware no escribe nada en la consola (solo habla con la Nextion por UART1). En pruebas queda en `True`.
- Depuración: se quitan el modo `FLOTADORES_FORZAR_OK` (banco sin líquido) y la etapa BLOQUEO por botes vacíos (pausa y bloqueo global), que ya no se usaban. Comportamiento idéntico verificado en simulador antes y después.
- Drenado: los 7 s cuentan después de que la rampa termina de abrir (guardado, purga y secuencia segura).
- Ajustes de banco (02-dic): M7 con NEBU_F 12 s (antes 20 s). Precalentamiento corto de la pistola 12 s (antes 15 s): sigue tibia a los 5 min y con 15 s, en usos seguidos, el spray tambaleaba. Tabla de la pistola: primer uso o ≥ 30 min sin uso → 29 s (fría); 5-30 min → 12 s (tibia); < 5 min → 0 s (caliente). La lámpara UV conserva su propio corte de 10 min.
- Seguro de puerta (SG90): libre 10° (1.61 ms), bloqueada 90° = 2.5 ms (validado; con 2 ms solo giraba ~45°) y suelta el pulso 500 ms después de llegar, para no gastar corriente.
- Tiempos finales (02-dic): UV M2 1 min, M3 2 min, M1 3 min (antes 240, 420 y 900 s) y calentamiento de la lámpara 30 s solo con la lámpara fría (antes 60 s); spray de sales M5 (cuero) 3 s, M4 5 s, M6 7 s; M7 con NEBU_F 10 s (antes 12 s). M4-M6 siguen con 60 s en total y M7 con 600 s.
- Se quitan `MODO_PRUEBAS` y `SUNNYRAIN_pruebas.py`: un solo firmware con los tiempos definitivos. Drenado 12 s ya abierto (antes 7 s), en el guardado, la purga y la secuencia segura. La validación en banco se hace con un script de testeo fuera del repo.
- Eje UV: la lámpara prende 0.5 s después de que el foco llega a listo y el guardado UV termina 0.5 s después de que el foco regresa a guardado (`TIEMPO_ASENTAR_EJE_MS`; antes 10 s fijos).
- Eje UV ajustado en banco (02-dic): guardado −39° y abierto/listo 69° (antes −35° y 73°; se probó −25°/75°).
- Llenado del común 3.2 s (se midió 3.5 s; se deja margen). Si el dren abrió en el proceso (guardado de líquido, purga o secuencia segura), la OLED final dice «Vacia el drenaje»: abajo queda líquido y le quita presión al drenado.
- Pistola medida en banco (04-dic, relé ON hasta que escupe): primer uso del día 26.33 s, 37 min sin uso 18.69 s, 4-7 min 6.33 / 6.89 / 7.31 / 9.25 s y recién usada 5.52 / 1.07 s. Tabla: fría (primer uso desde que se prende) 25 s + 1.2 s, enfriada (≥ 30 min sin uso, máquina prendida) 18 s + 1.2 s, tibia (5-30 min) 6.75 s + 1.5 s y caliente (< 5 min) 0.5 s + 1.5 s (antes 3 / 5 / 7 s por material). La pistola suelta líquido al calentarse y al apagarse: con más spray se desbordaba. M8 sigue con 10 s.
- Arranque: si la flash dice que la pistola se usó hace menos de 30 min antes de apagar la máquina, arranca como tibia (antes siempre fría): con la pistola aún caliente, el precalentamiento frío la hacía escupir antes del spray.
- Drenaje abierto en el splash para sacar lo que gotea de las bombas; se cierra al pasar al menú y la validación espera a que cierre.
- Eje UV: en guardado suelta el pulso 0.5 s después de llegar (antes lo mantenía siempre y zumbaba); en activado lo mantiene. Al moverse otra vez lo recupera.
- Precalentamiento tibio 16 s (antes 12 s): medido en banco, 10 s menos que en frío; la caja mantiene caliente la pistola.
- Tiempos de prueba como finales: M4-M7 duran 30 s en total, spray + contacto (antes M4-M6 60 s y M7 600 s). Precalentamiento en frío 26 s (antes 29 s: echaba niebla 3 s antes). LEDs solo en el splash (puerta abierta); apagados al arrancar, en el menú, en los avisos y en el proceso.
- Pistola recién usada (< 5 min): precalienta 5 s (antes 0 s). Aun caliente tarda ~5 s en empezar a echar niebla; con 0 s, el spray de un ciclo de sales seguido no salía. Tabla: 29 s fría / 12 s tibia / 5 s caliente.
- Sensores de nivel: indicadores visuales que pueden fallar; no forman parte de los objetivos. El sensor del común (láminas de cobre) se degradó con los residuos de sales y químico y con la corrosión, y su lectura se volvió inestable: queda desactivado (`SENSOR_COMUN_ACTIVO = False`) y su reemplazo (flotador mecánico o acero inoxidable) es una mejora pendiente.

## SUNNYRAIN v1.1
- Sensores mecánicos de nivel en J8: botes de 300 ml NIV_T1/T2/T3 (GPIO40/41/42; abierto = hay, cerrado = vacío) y tanque común NIV_TC (GPIO12; cerrado = lleno). Solo detectan si hay o no hay líquido.
- Llenado por sensor: la bomba trabaja hasta que el tanque común marca «lleno». Se quitan la carga en mililitros, el caudal y el cebado.
- Llenado fallido: si el común no se llena en 15 s, bomba apagada, guardado seguro y page3 «Llenado fallido» (tercer contador en flash).
- Pausa por bote vacío a media carga o en la purga, con el seguro cerrado; al rellenar reanuda la misma etapa. Sin rellenar en 60 s, se cancela.
- Spray directo: sales 35 s, cloro (M7, NEBU_F en frío) 20 s, limpieza M8 30 s, sin tiempo de contacto ni espera de niebla. Guardado: 10 s + 20 s de drenaje.
- Purga automática con agua después de cada M7. La purga antes de sales o M8 queda de respaldo. Los usos se cuentan al empezar el spray.
- Seguro de puerta: se cierra al elegir un ciclo y solo se abre en el splash después del toque en page3, también al cancelar, por error, por llenado fallido o tras un corte de luz (`lblFin` cambia de texto). Se quita la etapa AVISO_CANCEL.
- Nextion fija a 9600 baud (se quita la opción de 115200) y se quitan opciones sin uso.
- `SUNNYRAIN_pruebas.py`: `MODO_PRUEBAS` solo acorta los ciclos UV; `FLOTADORES_FORZAR_OK = True` simula los sensores.

## SUNNYRAIN v1.0
- Nombre del proyecto: SUNNYRAIN. Archivos `SUNNYRAIN.py` y `SUNNYRAIN_pruebas.py`.
- OLED: splash "SUNNYRAIN / Sanitizado", menú, cabeceras y pie con el nombre nuevo. Consola: "=== Camara de Sanitizado SUNNYRAIN v1.0 ===".
- Archivos de flash `/sunnyrain_*.txt`; `migrar_flash()` renombra una sola vez los de la versión anterior (no se pierden contadores, usos, purga pendiente ni el aviso de ciclo interrumpido).
- Mismo comportamiento que la v8.8: no cambian pines, tiempos, ciclos M1-M8, máquina de estados ni comandos de la Nextion.

## v8.8
- `MODO_PRUEBAS`: mismo firmware con tiempos cortos (versión de pruebas).
- M7 usa el nebulizador en frío NEBU_F (GPIO15): 2 min de inyección + 8 min de contacto + drenaje.
- Reposo desde splash, menú o fin; contadores de ciclos guardados en flash.
- Cancelar regresa al menú. Paro de emergencia = RESET del ESP32.
- Contador de usos: cada 3 ciclos M4-M7 se exige Limpieza manual (M8).
- Purga obligatoria en frío después de un M7 antes de un ciclo de sales.

## v8.7
- LED1-3 encendidos en espera y apagados durante el proceso.
- Modo de reposo (Nextion, OLED y LEDs apagados).
- Se agrega el pin NEBU_F (GPIO15).

## v8.6
- Botón Cancelar en page4 (`btnCancel4`).
- Guardado seguro ante errores y cortes de luz.
- Precalentamiento solo si la pistola de verdad trabajó.

## v8.5
- M7 pasa a "Nebulización en frío"; nuevo M8 "Limpieza manual".

## v8.4
- Pantallas OLED renovadas (reloj de arena animado), loop sin basura en memoria.

## v8.3
- Pines del esquemático SunnRain V5.

## v8.2
- Tiempos calculados (dosis UV, mililitros de carga); servos de drenaje y puerta.

## v8.1
- Relés Songle SRD-05VDC con polaridad configurable.

## v8.0
- Base: máquina de estados sin bloqueos, page4 como pivote, flotadores con antirrebote.
