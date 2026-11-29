<p align="center"><img src="media/logo.png" alt="SUNNYRAIN" width="360"></p>

# Cámara de Sanitizado SunnyRain

**SUNNYRAIN** es una cámara de sanitizado automatizada (proyecto escolar, CETI Colomos).
Combina radiación **UV-C** con **nebulización** de soluciones desinfectantes, controlada por un ESP32-S3 con interfaz táctil Nextion.

> 🚧 Proyecto en desarrollo.

![Interfaz Nextion](hmi/vista_previa.png)

## Métodos de sanitizado

| Método | Agente | Ciclos |
|---|---|---|
| UV-C | Lámpara Philips TUV 8W en eje con 2 servos | M1 Ropa · M2 Lentes · M3 Audífonos |
| Nebulización térmica | Sales cuaternarias (pistola Steren, resistencia 1200 W) | M4 Utensilios · M5 Billetera · M6 Cepillos |
| Nebulización en frío | Método polivalente (el alcohol solo como posibilidad teórica) | M7 |
| Limpieza de la resistencia | Agua destilada | M8 |

Tiempos y dosis de cada ciclo en [`firmware/`](firmware/README.md#ciclos).

## Estructura del repositorio

| Carpeta | Contenido |
|---|---|
| [`firmware/`](firmware/) | Firmware MicroPython del ESP32-S3 (producción y modo pruebas) |
| [`hmi/`](hmi/) | Interfaz Nextion: páginas, comandos e imágenes |
| [`hardware/sunnrain-pcb/`](hardware/sunnrain-pcb/) | Placa de actuadores SunnRain V5 (KiCad 10) y gerbers de fabricación |
| [`hardware/esp32s3-devboard/`](hardware/esp32s3-devboard/) | Tarjeta de desarrollo ESP32-S3 de diseño propio (KiCad 10) |
| `media/` | Logo |

## Estado actual

| Componente | Versión | Estado |
|---|---|---|
| Firmware | SUNNYRAIN v1.2 | 8 ciclos, llenado por sensor, spray con tiempo de contacto por ciclo, purga por cambio de líquido y tras M7, seguro de puerta hasta el toque final |
| HMI Nextion | Imágenes v4 | Falta subir el `.HMI` |
| PCB SunnRain | V5 | Dos capas, THT; fabricada en JLCPCB e instalada en el prototipo |
| Tarjeta ESP32-S3 | V1 | Diseño terminado; el prototipo usa la DevKitC-1 comercial |
| Chasis | — | Por documentar |

Presupuesto: tope de **$8,500 MXN** para el prototipo, a precio unitario; el costo real está por validar.

## Versionado

- **Commits** para el trabajo del día a día.
- **Tags / Releases** solo en hitos puntuales: placa enviada a fabricar, firmware estable probado en hardware, entrega del documento final (el PDF se adjunta al Release).
- Convención de tags: `firmware-vX.Y`, `sunnrain-vN`, `hmi-vX.Y`, `doc-vN`.
- En el repo solo vive la versión vigente de cada archivo; las anteriores quedan en el historial de Git.

## Equipo

- **Arnau Guiu Ortiz**
- **Felipe Azael Nuño Rangel**

Firmware y documentación desarrollados con apoyo de **Claude** (Anthropic).
