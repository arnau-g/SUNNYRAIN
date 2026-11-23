# SunnRain — Placa de control de actuadores

Placa de actuadores de SUNNYRAIN diseñada en **KiCad**.

- Versión actual: **V5**
- Dos caras, componentes **THT**.
- Fabricación: **JLCPCB**.
- El ESP32-S3 va en una **base comercial con borneras**, separada de esta placa.

## Estructura

```
sunnrain-pcb/
├── *.kicad_pro / *.kicad_sch / *.kicad_pcb
└── fab/          ← gerbers, BOM y archivos de fabricación
```

## Bloques del esquemático

<!-- TODO: etapas de potencia, relevadores/drivers, alimentación, conectores -->

## Conectores y borneras

| Conector | Señal | Va hacia |
|---|---|---|
| <!-- TODO --> | | |

## Fabricación

1. Generar gerbers y drill desde KiCad con los ajustes de JLCPCB.
2. Comprimir en `fab/` y revisar en el visor de gerbers.
3. Al mandar a fabricar: crear el tag `sunnrain-vN` y adjuntar el `.zip` de gerbers al Release.

## Historial

Ver [`CHANGELOG.md`](CHANGELOG.md).
