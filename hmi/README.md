# HMI — Pantalla Nextion

Interfaz táctil de SUNNYRAIN en una **Nextion NX4832K035** (320×480, RGB565).

![Pantallas](vista_previa.png)

## Archivos

| Ruta | Contenido |
|---|---|
| `sunnyrain.HMI` | Proyecto editable del Nextion Editor — **pendiente de subir** |
| `imagenes/` | Las 19 imágenes de la interfaz (v4, 23-nov-2026), ya cuantizadas a RGB565 y numeradas en el orden de ID del editor. El nombre SUNNYRAIN va dibujado en la imagen 0, así que `lblLogo` de page0 queda vacío. |
| `vista_previa.png` | Vista previa de todas las páginas |

Los `.tft` compilados no se suben; se adjuntan al Release cuando hay versión.
Git no muestra diferencias dentro del `.HMI`: al hacer commit, describir qué páginas o componentes cambiaron.

## Páginas

| Página | Función | Componentes que usa el firmware |
|---|---|---|
| page0 | Splash | Al tocar manda `W` |
| page1 | Menú | `btnMat1..6` → `M1..M6`, `btnQ1` → `M7` (nebulización en frío), `btnLimpieza` → `M8`. `lblPruebas` y `lblAviso` fijos |
| page2 | Ciclo en curso | `lblMaterial`, `lblMetodo`, `lblTiempo`, botón cancelar → `CANCEL`, picture opcional `pMat` |
| page3 | Final | Al tocar manda `W`. `lblFin` cambia según el motivo: «Proceso cancelado», «Detenido por error» o «Llenado fallido» |
| page4 | Validación / progreso | `tTitulo`, `tDetalle`, `tContador`, `jProgreso`, `tChkPuerta`, `tChkAgua`, `tChkSales`, `tChkQuim`, `tChkCalor`, `btnCancel4` → `CANCEL`. Al tocar el fondo manda `W` (etapa VERIFICAR: «Revisa tanque comun — Toca para continuar»; la leyenda la escribe el firmware en `tDetalle`) |

## Importar imágenes en el editor

1. **Picture > Add**: importar la carpeta `imagenes/` completa (orden alfabético) para que los IDs queden:
   `0` p0_splash · `1` p1_menu · `2` p1_menu_press · `3` p2_ciclo · `4` p2_ciclo_press · `5` p3_fin · `6` p4_valid · `7` p4_prog_fondo · `8` p4_prog_lleno · `9..16` iconos M1..M8 · `17` botón cancelar presionado · `18` fondo page4 con botón.
2. Páginas: `sta = image`, `pic` = fondo (page0=0, page1=1, page2=3, page3=5, page4=6).
3. Textos (`t`, `lbl*`): `sta = crop image`, `picc` = fondo de su página. Botones del menú `picc=1`, `picc2=2`; botón de page2 `picc=3`, `picc2=4`.
4. page4 `jProgreso`: `sta = image`, `bpic = 7`, `ppic = 8`. `btnCancel4`: x=10 y=436 w=300 h=38, `picc=18`, `picc2=17`.
5. Opcional page2: picture `pMat` en x=124 y=372 (72×72); el ESP32 manda `pMat.pic = 8 + N`.

## Comunicación con el ESP32-S3

- UART1 (TX GPIO17 → RX Nextion, RX GPIO18 ← TX Nextion), fija a 9600 baud.
- La Nextion manda los comandos con `prints "<CMD>",0`.
- El firmware manda `thsp=0` (el reposo lo controla el ESP32) y `sleep=1` para dormirla.

## Pendientes

- page4 → Touch Release Event (de la página): `prints "W",0`. Sin esto, las etapas VERIFICAR y AVISO_BOTE del firmware no reciben el toque (VERIFICAR solo sale con Cancelar y AVISO_BOTE se queda esperando).
- `txt_maxl` suficiente: `tDetalle` ≥ 42, `tTitulo` ≥ 22, `lblFin` ≥ 20.
- Subir el `.HMI`.
- Actualizar el menú si se adopta la glicerina como líquido de la cámara.

## Historial

Ver [`CHANGELOG.md`](CHANGELOG.md).
