# Changelog — Firmware

Cambios por versión del firmware.

## SUNNYRAIN v1.2
- Tiempo de contacto por ciclo: después del spray la cámara queda cerrada y con todo apagado hasta completar la duración total (fase «Actuando» en la OLED). M4/M5 35 s de spray / 600 s, M6 35 s / 720 s, M7 20 s de NEBU_F / 600 s, M8 sin contacto (30 s). UV sin cambios. Cancelar durante el contacto lleva al guardado y a page3 «Proceso cancelado».
- `MATERIALES` agrega la duración total y el interruptor de contacto por ciclo; `CONTACTO_ACTIVO = False` vuelve al spray directo. En pruebas, 30 s de contacto después del spray (M4-M7).
- Líquido del tanque común en flash (`/sunnyrain_comun.txt`): purga con agua antes de un ciclo si el común tenía otro líquido; el atajo «común ya lleno» solo aplica con el mismo líquido.
- La purga queda pendiente al encender la bomba de cloro (un M7 cancelado o fallido a media carga también se purga).
- La resistencia se marca como usada al apagar la pistola, para que el precalentamiento salga bien después de un contacto largo.
- Pines reasignados (los canales CHn siguen igual): BOM1/2/3 GPIO12/13/14, DREN GPIO11, pistola K1 GPIO10, UV K2 GPIO9, servo derecho A GPIO46, servo izquierdo B GPIO3, SECURITY GPIO8, LED1/2/3 GPIO16/15/7, NEBU_F GPIO6, NIV_TC GPIO5.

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
