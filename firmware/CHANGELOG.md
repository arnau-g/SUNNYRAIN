# Changelog — Firmware

Resumen. El detalle de cada versión está en el encabezado de `SUNNYRAIN.py`.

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
