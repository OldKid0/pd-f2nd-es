# Project DIVA F 2nd â€” TraducciÃ³n al EspaÃ±ol (BLES02029 / PS3 / RPCS3)

TraducciÃ³n al espaÃ±ol neutro/latino de **Hatsune Miku: Project DIVA F 2nd** (Europa, BLES02029, APP_VER 01.01), incluyendo juego base y los 17 DLCs activos de NPEB02013.

## Descargas
Revisa la pestaÃ±a [Releases](../../releases):
- data_v4.psarc â€” juego base traducido (o instrucciones para regenerarlo)
- dlc_es_v1.zip â€” 17 .str de DLCs traducidos

SHA-256 de data_v4.psarc:
18cdec7617ed9066a4862b0e032d280b701d66508dc0a446ccbf509559b7b763

## InstalaciÃ³n rÃ¡pida (RPCS3)
1. Cerrar RPCS3.
2. Respaldar ...\PS3_GAME\USRDIR\rom\data.psarc como data.psarc.bak.
3. Copiar data_v4.psarc como data.psarc.
4. Para DLCs: respaldar y copiar cada dlcXXX_str_array_en.str en dev_hdd0\game\NPEB02013\USRDIR\dlc\dlcXXX\rom\data\.
5. Abrir RPCS3 y probar.

Ver guÃ­as detalladas en docs/.

## Contenido
- MenÃºs, opciones, pausa, tutoriales y mensajes del juego base.
- Letras de las 49 canciones base.
- Kagerou Daze (pv_721) con 48 lÃ­neas traducidas + 12 ranuras extra.
- 17 DLCs: Odds & Ends, Aikotoba, Sekiranun Graffiti, Look This Way Baby, Change Me, Yellow, Solitude's End, To the End of Infinity, Just Be Friends, Rosary Pale, Rolling Girl, Though My Song Has No Form, magnet, Marginal, When First Love Ends, Electric Angel, Promise.

## Estructura
- scripts/ â€” reconstrucciÃ³n de STR, PSARC y DLCs
- patches/ â€” JSON de traducciÃ³n del juego base y DLCs (dlcXXX_es.json)
- docs/ â€” guÃ­as de instalaciÃ³n y formatos binarios
- screenshots/ â€” capturas

## Notas
- No se incluyen crÃ©ditos ni .edat modificados.
- Romaji y crÃ©ditos [En]... se conservan intactos.
- Fix de 60 FPS no incluido (firmado solo para versiÃ³n USA).

## CrÃ©ditos
TraducciÃ³n e integraciÃ³n: ElXDP. Herramientas: UnPSARC_v2.7 y scripts propios. Juego original: SEGA / Crypton Future Media.
