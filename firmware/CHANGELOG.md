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
- Eje UV: ángulos validados en banco, guardado/cerrado −50°, base 0°, abierto/listo 60° (antes 35° / −80°). Guardado en −50° (en banco cerraba en −60°) como margen de seguridad.
- Ciclos UV: primero el foco llega a la posición de listo y después se prende la lámpara; la cuenta regresiva y el calentamiento empiezan con la UV encendida (fase «Abriendo foco» en la OLED mientras se mueve).
- Tiempos ajustados en banco: spray de sales 7 s (la cámara queda llena de niebla) con 60 s en total para M4-M6; M8 10 s; purga por NEBU_F 2 s (PENDIENTE); precalentamiento largo de la pistola 31 s (medido 28-31 s en frío). En pruebas, M4-M7 duran 30 s en total. Los tiempos de contacto quedan PENDIENTES de validar con la ficha técnica del producto.
- Sensor del tanque común «super sensible»: sin filtro de rebote y con interrupción (IRQ) en el flanco de lleno; cualquier pulso, por corto que sea, cuenta como lleno y corta la bomba. El pulso se rearma justo antes de cada llenado.
- Scripts de banco fuera del repo (prueba de servos, sensores de nivel con el LED RGB y NEBU_F); la tarjeta aparte de NEBU_F quedó funcionando (ver `hardware/sunnrain-pcb/README.md`).
- VERIFICAR, seguro del llenado por tiempo: si el tanque común no marca «lleno» en `TIEMPO_LLENADO_MS` (pendiente de medir, 6 s) + `MARGEN_LLENADO_MS` (1.5 s), o ya marcaba «lleno» antes de bombear (sensor trabado), la bomba se apaga y page4 pide «Revisa tanque comun». Espera sin límite: un toque antes de 1 min sigue sin bombear (la persona lo llenó o lo vio lleno); un toque después de 1 min termina en «Llenado fallido» (guardado seguro). Cancelar hace el guardado. Decide la persona, no el sensor. Reemplaza al «Llenado fallido» directo de 15 s. **Requiere en el HMI:** page4 → Touch Release Event `prints "W",0`.
- La OLED ya no promete resultados: la pantalla final dice «Ciclo terminado» (antes «Desinfeccion exitosa!») y la fase UV encendida «En proceso» (antes «Desinfectando»).
- Spray de sales (M4-M6) 10 s (antes 7 s). Drenado 5 s (antes 20 s): el servo abre la manguera y la cierra, y suelta el pulso en ambas posiciones (con pulso continuo se quemó el MG90S estrangulando la manguera).
- Sensores de nivel validados en banco: `FLOTADORES_FORZAR_OK = False` también en `SUNNYRAIN_pruebas.py`.
- Seguro de puerta (SG90): libre 10° (1.61 ms), bloqueada 90° = 2.5 ms (validado; con 2 ms solo giraba ~45°) y suelta el pulso 500 ms después de llegar, para no gastar corriente.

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
