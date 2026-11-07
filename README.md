# Parasol — Cámara de Sanitizado

Cámara de sanitizado automatizada desarrollada por **Parasol Corporation** (proyecto escolar, CETI Colomos).
Combina radiación **UV-C** con **nebulización** de soluciones desinfectantes, controlada por un ESP32-S3 con interfaz táctil Nextion.

> 🚧 Proyecto en desarrollo.

![Interfaz Nextion](hmi/imagenes/previews/todas.png)

## Métodos de sanitizado

| Método | Agente | Notas |
|---|---|---|
| UV-C | Radiación ultravioleta tipo C | — |
| Nebulización térmica | Sales cuaternarias | — |
| Nebulización en frío | Polivalente | El alcohol se considera solo como posibilidad teórica |

Detalle en [`docs/metodos.md`](docs/metodos.md).

## Estructura del repositorio

| Carpeta | Contenido |
|---|---|
| [`docs/`](docs/) | Documentación técnica, presupuesto y entregables (documento final) |
| [`firmware/`](firmware/) | Firmware MicroPython del ESP32-S3 (máquina de estados) |
| [`hmi/`](hmi/) | Proyecto de la pantalla Nextion y guía de páginas |
| [`hardware/sunnrain-pcb/`](hardware/sunnrain-pcb/) | Placa de control de actuadores "SunnRain" (KiCad) |
| [`hardware/chasis/`](hardware/chasis/) | Layout y diseño mecánico del chasis |
| [`media/`](media/) | Fotos y diagramas usados en la documentación |

## Estado actual

| Componente | Versión | Estado |
|---|---|---|
| Firmware | v8.8 | Máquina de estados con 8 ciclos (M1-M8), modo pruebas, purga y limpieza obligatoria |
| HMI Nextion | Imágenes v3 | Falta subir el `.HMI`; menú por actualizar si se adopta la glicerina |
| PCB SunnRain | V5 | Diseño a dos caras, THT, para fabricar en JLCPCB |
| Chasis | — | Por documentar |

## Versionado

- **Commits** para el trabajo del día a día.
- **Tags / Releases** solo en hitos puntuales: placa enviada a fabricar, firmware estable probado en hardware, entrega del documento.
- Convención de tags: `firmware-vX.Y`, `sunnrain-vN`, `hmi-vX.Y`, `doc-vN`.
- Cada carpeta tiene su `CHANGELOG.md` con lo que cambió entre versiones.

## Equipo

- Arnau
- Felipe Azael Nuño Rangel
