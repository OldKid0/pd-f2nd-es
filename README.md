# Project DIVA F 2nd — Traducción al Español (BLES02029 / PS3 / RPCS3)

Traducción al español neutro/latino de **Hatsune Miku: Project DIVA F 2nd** (Europa, BLES02029, APP_VER 01.01), incluyendo juego base y los 17 DLCs activos de NPEB02013.

<img width="1669" height="938" alt="image" src="https://github.com/user-attachments/assets/bb36219a-a6c8-4f0e-ab18-046d7c714bd4" />
<img width="1661" height="937" alt="Captura de pantalla 2026-12-26 160351" src="https://github.com/user-attachments/assets/9ae493a7-ee69-415d-8bc6-244831a6429c" />
<img width="1667" height="928" alt="Captura de pantalla 2026-12-26 160441" src="https://github.com/user-attachments/assets/51a93fbc-c692-4a04-88de-66d3b9819332" />
<img width="1662" height="930" alt="Captura de pantalla 2026-12-26 160224" src="https://github.com/user-attachments/assets/30e4b830-9194-4fb4-a461-c4081a1487f8" />
<img width="1920" height="1080" alt="image" src="https://github.com/user-attachments/assets/ed40da59-7bbb-493f-a8d5-c1d1f21ab200" />

## Descargas

En la pestaña [Releases](../../releases/tag/v1.0.0):

- `base_patch_v4.zip` (~195 KB) — **parche base recomendado**: genera `data_v4.psarc` a partir de tu `data.psarc` original de BLES02029. Incluye `APLICAR.bat` (requiere Python 3).
- `dlc_es_v1.zip` (~49 KB) — 17 DLCs traducidos (`dlcXXX_str_array_en.str`).

SHA-256 de `data_v4.psarc` resultante:
`18cdec7617ed9066a4862b0e032d280b701d66508dc0a446ccbf509559b7b763`

## Instalación rápida (RPCS3)
1. Cerrar RPCS3.
2. Respaldar `...\PS3_GAME\USRDIR\rom\data.psarc` como `data.psarc.bak`.
3. Copiar `data_v4.psarc` como `data.psarc`.
4. Para DLCs: respaldar y copiar cada `dlcXXX_str_array_en.str` en `dev_hdd0\game\NPEB02013\USRDIR\dlc\dlcXXX\rom\data\`.
5. Abrir RPCS3 y probar.

Ver guías detalladas en `docs/`.

## Contenido
- Menús, opciones, pausa, tutoriales y mensajes del juego base.
- Letras de las 49 canciones base.
- Kagerou Daze (`pv_721`) con 48 líneas traducidas + 12 ranuras extra.
- 17 DLCs: Odds & Ends, Aikotoba, Sekiranun Graffiti, Look This Way Baby, Change Me, Yellow, Solitude's End, To the End of Infinity, Just Be Friends, Rosary Pale, Rolling Girl, Though My Song Has No Form, magnet, Marginal, When First Love Ends, Electric Angel, Promise.

## Estructura
- `scripts/` — reconstrucción de STR, PSARC y DLCs
- `patches/` — JSON de traducción del juego base y DLCs (`dlcXXX_es.json`)
- `docs/` — guías de instalación y formatos binarios
- `screenshots/` — capturas

## Notas
- No se incluyen créditos ni `.edat` modificados.
- Romaji y créditos `[En]...` se conservan intactos.

## Créditos

- **Traducción, integración y pruebas:** OldKid
- **Asistencia de IA para traducción, revisión y scripting:** Gemini, OpenCode y DeepSeek (como herramientas de apoyo)
- **Herramientas base:** UnPSARC_v2.7 y scripts propios
- **Juego original:** SEGA / Crypton Future Media
