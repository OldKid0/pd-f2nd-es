# Formatos binarios — Project DIVA F 2nd (BLES02029)

Referencia byte-a-byte de los formatos que toca este mod. Todos los detalles están implementados en `scripts/build_str_array.py`, `scripts/rebuild_dlc_str.py` y `scripts/build_v4.py`; aquí se explica el porqué.

> [!WARNING]
> **Nota de endianness.** En Project DIVA F 2nd se mezclan endiannesses:
> - El header del STRA (campos 0x04 y 0x14) es **siempre Little-Endian**, en el juego base y en los DLCs.
> - La tabla del STRA del **juego base** es **Little-Endian**.
> - La tabla del STRA de los **DLCs** es **Big-Endian**.
> - El header de PSARC y sus tablas son **Big-Endian** (formato Sony).
> - POF0 y ENRS son **Little-Endian** en ambos.
>
> Confundir esto es la causa #1 de crash al cargar un `.STR`.

## Índice

1. [STRA (juego base) — Little-Endian](#s1)
2. [STRA (DLC) — Big-Endian en tabla](#s2)
3. [POF0 (LE, base y DLC)](#s3)
4. [ENRS (LE, solo juego base)](#s4)
5. [DIVAFILE (AES-128-ECB)](#s5)
6. [PSARC (`data.psarc`)](#s6)
7. [IDs y rangos](#s7)
8. [Referencia rápida: magic y tamaños](#s8)

---

<a id="s1"></a>

## 1. STRA (juego base) — Little-Endian

Usado por `str_array_en.str` dentro de `data.psarc` (entrada 5712).

**Cabecera (0x40 bytes)**

| Offset        | Campo | Tipo / contenido               |
| ------------- | ----- | ------------------------------ |
| `0x00`        | magic | `"STRA"` (u32)                 |
| `0x04`        | `h04` | u32 LE = `total_size - 0x60`   |
| `0x08`        | `h08` | u32 LE = `0x40` (offset tabla) |
| `0x0C`        | `h0C` | u32 LE = `0x00`                |
| `0x10`        | `h10` | u32 LE = `0x00`                |
| `0x14`        | `h14` | u32 LE = `pof0_offset - 0x40`  |
| `0x18`–`0x3F` | —     | ceros                          |

**Tabla**

| Offset           | Campo         | Tipo / contenido                |
| ---------------- | ------------- | ------------------------------- |
| `0x40`           | `count`       | u32 LE                          |
| `0x44`           | `table_start` | u32 LE = `0x80`                 |
| `0x48`–`0x7F`    | —             | ceros (padding a `0x80`)        |
| `0x80`           | `entry[0]`    | `{ offset u32 LE, sid u32 LE }` |
| `0x88`           | `entry[1]`    | … y así sucesivamente           |
| `0x80 + count*8` | sentinela     | `(0, 0)`, 8 bytes               |

**Secciones siguientes (en orden)**

1. **Pool:** strings UTF-8 con terminador NUL; los offsets de la tabla apuntan aquí.
2. **Padding:** ceros hasta alinear POF0 a `0x20`.
3. **POF0 (LE):** ver [§3](#s3).
4. **ENRS (LE):** ver [§4](#s4).
5. **EOFC:** `"EOFC"` + padding final.

### Constantes observadas en BLES02029

| Campo                  | Valor     | Notas                                   |
| ---------------------- | --------: | --------------------------------------- |
| `count` (original)     | 8477      | tras añadir las 12 de Kagerou: **8489** |
| `table_start`          | 0x80      | fijo                                    |
| alineación de POF0     | 0x20      | 32 bytes                                |
| `STR_ARRAY_EN_dec.bin` | 300 912 B | plantilla original                      |
| `STR_ARRAY_EN_v4.STR`  | 314 224 B | v4 con Kagerou extras                   |

### Sentinela de la tabla

Siempre hay **una entrada extra (0,0) al final** de la tabla (`0x80 + count*8`). Algunos lectores la usan como terminador. En el juego base siempre está; en los DLCs es opcional (ver §2).

---

<a id="s2"></a>

## 2. STRA (DLC) — Big-Endian en tabla

Usado por los 17 `dlcXXX_str_array_en.str` en `dev_hdd0/game/NPEB02013/USRDIR/dlc/dlcXXX/rom/data/`.

Diferencias respecto al juego base:

| Aspecto                            | Base (LE)     | DLC (BE)                                  |
| ---------------------------------- | ------------- | ----------------------------------------- |
| Endianness de `count` (0x40)       | LE            | **BE**                                    |
| Endianness de `table_start` (0x44) | LE            | **BE**                                    |
| Endianness de entradas             | LE            | **BE**                                    |
| `h04` y `h14` (header)             | LE            | LE (igual)                                |
| Sentinela final                    | siempre 8 B   | **gap de 0 u 8 B**                        |
| ENRS                               | presente      | **ausente**                               |
| POF0                               | 0x20 alineado | 0x10 alineado, contenido distinto al base |
| EOFC                               | presente      | presente                                  |

### Layout de DLC

**Cabecera (0x40 bytes)**

| Offset | Campo | Tipo / contenido              |
| ------ | ----- | ----------------------------- |
| `0x00` | magic | `"STRA"`                      |
| `0x04` | `h04` | u32 LE = `total_size - 0x60`  |
| `0x14` | `h14` | u32 LE = `pof0_offset - 0x40` |

**Tabla**

| Offset           | Campo         | Tipo / contenido                |
| ---------------- | ------------- | ------------------------------- |
| `0x40`           | `count`       | u32 BE                          |
| `0x44`           | `table_start` | u32 BE = `0x80`                 |
| `0x80`           | `entry[0]`    | `{ offset u32 BE, sid u32 BE }` |
| `0x80 + count*8` | —             | fin de tabla                    |

**Secciones siguientes (en orden)**

1. **Gap:** 0 u 8 bytes. Si son 8, son ceros (equivalen a sentinela); si es 0, el pool empieza justo aquí.
2. **Pool:** strings UTF-8 + NUL.
3. **Padding:** ceros hasta alinear POF0 a `0x10`.
4. **POF0 (LE):** ver [§3](#s3); en DLC se **copia intacto** del original (ver §3.3).
5. **Tail:** padding + EOFC (se copia intacto).

### Valores observados en los 17 DLC activos

| DLC    | Canción                    | `count` | `gap` | `pof0` | `eofc` |
| ------ | -------------------------- | ------: | ----: | -----: | -----: |
| dlc004 | Odds & Ends                | 141     | 8     | 0x1630 | 0x1710 |
| dlc755 | Aikotoba                   | 74      | 0     | 0x0b70 | 0x0c00 |
| dlc756 | Sekiranun Graffiti         | 73      | 8     | 0x0970 | 0x0a00 |
| dlc757 | Look This Way, Baby        | 111     | 8     | 0x0f00 | 0x0fc0 |
| dlc758 | Change Me                  | 64      | 0     | 0x0840 | 0x08d0 |
| dlc759 | Yellow                     | 63      | 8     | 0x0950 | 0x09e0 |
| dlc760 | Solitude's End             | 69      | 8     | 0x08c0 | 0x0950 |
| dlc761 | To the End of Infinity     | 61      | 8     | 0x07c0 | 0x0850 |
| dlc762 | Just Be Friends            | 89      | 8     | 0x0c90 | 0x0d30 |
| dlc763 | Rosary Pale                | 45      | 8     | 0x0710 | 0x0790 |
| dlc764 | Rolling Girl               | 92      | 0     | 0x0c00 | 0x0cb0 |
| dlc765 | Though My Song Has No Form | 61      | 8     | 0x0880 | 0x0910 |
| dlc766 | magnet                     | 61      | 8     | 0x0880 | 0x0910 |
| dlc767 | Marginal                   | 56      | 0     | 0x07f0 | 0x0870 |
| dlc768 | When First Love Ends       | 98      | 0     | 0x0d00 | 0x0db0 |
| dlc769 | Electric Angel             | 69      | 8     | 0x07a0 | 0x0830 |
| dlc770 | Promise                    | 64      | 0     | 0x0710 | 0x07a0 |

### `gap` y sentinela

`gap = min(offsets) - (0x80 + count*8)`. Debe ser **0 u 8**:

- **gap = 8**: hay 8 bytes de ceros actuando como sentinela `(0,0)` BE.
- **gap = 0**: no hay sentinela; el motor lee `count` entradas y empieza el pool.

Al reconstruir se **respeta el gap del original**. No se fuerza 8 si el original tenía 0.

---

<a id="s3"></a>

## 3. POF0 (LE, base y DLC)

"Pointer OFFsets" de Diva. Lista de offsets (en bytes) del STRA, codificada en deltas divididos entre 4. Es la sección que dice "aquí empieza la tabla / los bloques que PS3 debe byte-swapear".

### 3.1 Header de POF0 (32 bytes, LE)

```
0x00  "POF0"
0x04  dlen    u32 LE  longitud del cuerpo (incluye el prefijo de 4B)
0x08  hlen    u32 LE  = 0x20 (cabecera)
0x0C  const   u32 LE  = 0x10000000
0x10  0       u32 LE
0x14  dlen    u32 LE  repetido
0x18  0       u32 LE
0x1C  0       u32 LE
0x20  ...cuerpo de dlen bytes...
```

`build_pof0_diva()` en `scripts/build_v4.py` reproduce esta cabecera.

### 3.2 Cuerpo (delta encoding)

```
prefijo u32 LE  = (4 + len(enc) + 3) & ~3   // longitud rounded a 4
enc            = deltas concatenados (ver abajo)
padding        = ceros hasta múltiplo de 16
```

Cada delta `diff = ptr[i] - ptr[i-1]` se divide entre 4 (`q = diff >> 2`) y se codifica con un tag en los 2 bits altos:

| Tag         | Bytes | Rango de `q`      | Bytes del ejemplo                                      |
| ----------- | ----: | ----------------- | ------------------------------------------------------ |
| `0x40` (01) | 1     | `q <= 0x3F`       | `[0x40 \| q]`                                          |
| `0x80` (10) | 2     | `q <= 0x3FFF`     | `[0x80 \| (q>>8), q & 0xFF]`                           |
| `0xC0` (11) | 4     | `q <= 0x3FFFFFFF` | `[0xC0 \| (q>>24), (q>>16)&0xFF, (q>>8)&0xFF, q&0xFF]` |

Los offsets del STRA son siempre múltiplos de 4, así que `diff % 4 == 0`. El primer puntero suele ser `0x44` (donde empieza la cabecera de la tabla).

### 3.3 Por qué en DLCs se copia POF0 tal cual

En el juego base POF0 se **reconstruye** (porque `count` cambia al añadir 12 entradas de Kagerou y hay que recalcular deltas). El script lo valida byte-a-byte contra el original antes de fiarse.

En los DLCs **no** se reconstruye: se copia el bloque `[pof0, pof0_end)` del original. Motivo empírico: el campo `+0x10` de la cabecera POF0 de los DLCs vale `1` (no `0` como en el base), y `dlen`/padding tienen particularidades por DLC. Copiar es seguro porque:

- POF0 solo apunta a **la tabla** (`0x80 + i*8`), que no se mueve al no cambiar `count`.
- Los offsets de las cadenas sí cambian, pero POF0 no las referencia; los offsets de strings están en la tabla, no en POF0.
- `EOFC` y el padding final se copian también verbatim.

Si algún día se añadieran entradas a un DLC, habría que reconstruir POF0 y replicar ese `+0x10=1`. Mientras tanto: **copia y no toques**.

---

<a id="s4"></a>

## 4. ENRS (LE, solo juego base)

"ENdian ReferenceS" — le dice al motor PS3 qué rangos del STRA están en Little-Endian y deben byte-swapearse a Big-Endian al cargar en la consola.

```
0x00  "ENRS"
0x04  dlen    u32 LE  (igual patrón que POF0)
0x08  hlen    u32 LE  = 0x20
0x0C  const   u32 LE  = 0x10000000
0x10  0       u32 LE
0x14  dlen    u32 LE
0x18  0       u32 LE
0x1C  0       u32 LE
0x20  ...cuerpo...
```

### Cuerpo de ENRS

```
u32 LE x4 = (0, 2, 0, 0)   // header del cuerpo: "2 regiones"
```

Seguido de dos descriptores, cada uno con 6 enteros codificados variable-length (misma técnica que POF0 pero con distintos tags):

| Rango de `v`         | Bytes                                                  |
| -------------------- | ------------------------------------------------------ |
| `v < 0x40`           | `[v]`                                                  |
| `0x40 <= v < 0x4000` | `[0x40 \| (v>>8), v & 0xFF]`                           |
| `v >= 0x4000`        | `[0x80 \| (v>>24), (v>>16)&0xFF, (v>>8)&0xFF, v&0xFF]` |

Descriptores (fijos para el STRA de Project DIVA):

```
Entrada 1 — cabecera STRA (offset 0x00), 1 elemento:
    (0x00, 1, 0x40, 1, 0x10, 2)

Entrada 2 — tabla (offset 0x40), 1 bloque de `count` elementos:
    (0x40, 1, 0x08, count, 0x10, 2)
```

El cuerpo se rellena con ceros hasta múltiplo de 16. `build_enrs_stra(count)` en `scripts/build_v4.py` lo implementa.

**Los DLCs no llevan ENRS.** Por eso su layout salta de POF0 a EOFC.

---

<a id="s5"></a>

## 5. DIVAFILE (AES-128-ECB)

Envoltorio cifrado que usan los `.ppr`, los DLCs `.str` y otros recursos. Es el mismo que la comunidad de modding de Project DIVA usa en todas las entregas.

```
0x00  "DIVAFILE"   8 bytes magic
0x08  plen         u32 LE  longitud del bloque cifrado (múltiplo de 16)
0x0C  tlen         u32 LE  longitud real del plaintext
0x10  ciphertext   plen bytes, AES-128-ECB
```

- **Clave**: `b"file access deny"` (16 bytes, pública desde hace años).
- **Modo**: ECB, sin IV.
- **Padding**: el plaintext se rellena hasta múltiplo de 16 con un byte constante. En la práctica ese byte varía por archivo (0x00 en unos, 0x78 en otros). Al reconstruir, se **conserva el pad_byte original** para no cambiar el tamaño en disco:

```python
plen, tlen = struct.unpack("<II", raw[8:16])
dec = AES.new(DIVA_KEY, AES.MODE_ECB).decrypt(raw[16:16+plen])
pad_byte = dec[tlen:tlen+1] if plen > tlen else b"\x00"
```

`rebuild_dlc_str.py` guarda `pad_byte` y lo usa al re-cifrar. Si el archivo original no empieza por `DIVAFILE`, se asume plaintext y pad = 0.

Aplicaciones en este mod:

| Archivo                   | Ubicación              | Contenido                                    |
| ------------------------- | ---------------------- | -------------------------------------------- |
| `pv_db.ppr`               | PSARC entrada 8504     | texto plano con `pv_721.lyric.num=48` → `60` |
| `dlcXXX_str_array_en.str` | NPEB02013, 17 archivos | STRA BE (ver §2)                             |

---

<a id="s6"></a>

## 6. PSARC (`data.psarc`)

Contenedor de archivos del juego. El header y las tablas son **Big-Endian** (formato Sony). Los datos comprimidos usan zlib.

**Cabecera (32 bytes)**

| Offset | Campo         | Tipo / contenido                 |
| ------ | ------------- | -------------------------------- |
| `0x00` | magic         | `"PSAR"`                         |
| `0x04` | `version`     | u32 BE = `0x00010000` (típico)   |
| `0x08` | `compression` | u32 BE = `0x7A6C6962` (`"zlib"`) |
| `0x0C` | `toc_length`  | u32 BE, longitud total del TOC   |
| `0x10` | `entry_size`  | u32 BE = `30`                    |
| `0x14` | `N`           | u32 BE, número de entradas       |
| `0x18` | `block_size`  | u32 BE = `65536`                 |
| `0x1C` | `flags`       | u32 BE                           |

**Secciones siguientes (en orden)**

1. **TOC:** `N × 30` bytes. La entrada `[0]` es el manifest de paths; `[1..N-1]` son archivos.
2. **zLengths:** `(toc_length - 32 - N*30) / 2` valores u16 BE, uno por cada bloque (comprimido o crudo) de cada entrada.
3. **Región de datos:** bloques de `block_size` bytes. Si `zLength[k] == 0`, el bloque está crudo; si es `> 0`, está comprimido con zlib y ocupa esa longitud.

### Entrada de 30 bytes

```
0x00  md5                16 bytes  MD5(path.upper()) en ASCII
0x10  zIndex             BE u32    índice del primer zLength
0x14  uncompressed_size  BE u40    5 bytes, tamaño real
0x19  offset             BE u40    5 bytes, offset absoluto en el psarc
```

### Reglas de bloques

Cada entrada con `uncompressed_size = U` ocupa `ceil(U / block_size)` bloques. Cada bloque `k` representa `min(block_size, U - k*block_size)` bytes descomprimidos:

- `zLength[k] == 0` → el bloque está **crudo** en disco; ocupa `min(block_size, U - k*block_size)` bytes.
- `zLength[k] > 0` → el bloque está **comprimido** con zlib; ocupa `zLength[k]` bytes.

`uncompressed_size` y `offset` son `u40` (5 bytes big-endian sin signo), codificados a mano con `.to_bytes(5, "big")`.

### Constantes de BLES02029

| Constante                     | Valor                                                              |
| ----------------------------- | -----------------------------------------------------------------: |
| `N` (entradas)                | 10343                                                              |
| `block_size`                  | 65536                                                              |
| `TARGET` (`str_array_en.str`) | 5712                                                               |
| `data.psarc` original         | 2 929 729 920 B                                                    |
| `data_v4.psarc`               | 2 929 735 306 B (delta `+5386`)                                    |
| SHA-256 `data_v4.psarc`       | `18cdec7617ed9066a4862b0e032d280b701d66508dc0a446ccbf509559b7b763` |

### Al reemplazar una entrada

Cuando `patch_psarc_multi` (en `build_v4.py`) sustituye una entrada:

1. Recompila los bloques del target con zlib (nivel 9). Si el bloque comprimido no es más corto que el crudo, se guarda crudo con `zLength = 0`.
2. Cambia el número de bloques del target. Eso altera el número de `zLengths` globales y por tanto **desplaza el inicio de la región de datos** en `2 * delta_blocks` bytes (cada `zLength` ocupa 2).
3. Recalcula `zIndex` y `offset` de **todas las entradas posteriores**.
   - `zIndex`: `+delta_blocks` si `zi >= old_zi + old_nb`.
   - `offset`: `+2*delta_blocks + (new_comp - old_comp)` para entradas que van después del target. La copia en bloque de los datos no tocados se hace por rangos contiguos para no recompresión innecesaria.
4. Al terminar, verifica la estructura entera (`offsets` monótonos, `zIndex` consecutivos, `md5_err = 0`) y comprueba que una muestra de entradas (incluido el target) descomprime a los bytes esperados.

`patch_psarc_single.py` es una versión anterior que solo reemplaza `str_array_en.str` (entrada 5712) y no toca más entradas. Se mantiene como herramienta de diagnóstico; `patch_psarc_multi` es la que se usa en v4.

---

<a id="s7"></a>

## 7. IDs y rangos

Los `sid` (string ID) del STRA siguen una convención que conviene conocer al depurar.

### Juego base (`str_array_en.str`)

```
200 xx y zz   con xx = canción (01..49), y = bloque, zz = línea
```

Bloques relevantes:

| Rango                                                                                          | Contenido                                                   |
| ---------------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| `200xx010..200xx0xx`                                                                           | romaji (JP transliterado) — **no se muestra en BLES02029**  |
| `200xx510..200xx5xx`                                                                           | inglés — **lo que se ve en Europa/USA**                     |
| `200xx000..200xx009`                                                                           | título y créditos (ej. `20001000` "Melt", `20001002` autor) |
| `20006xxx`                                                                                     | Kokoro: incluye 10 cadenas vacías legítimas                 |
| `20021xxx`                                                                                     | Kagerou Daze: 48 líneas EN + 12 reservadas en v4            |
| `20042..20049`                                                                                 | último batch (batch 06)                                     |
| `100xxxx`, `110xxxx`, `120xxxx`, `300xxxx`, `500xxxx`, `600xxxx`, `7xxxxx`, `8xxxxx`, `9xxxxx` | UI, menús, créditos, edit mode, DLC metadata etc.           |

### DLCs (NPEB02013)

```
dlc004  →  20051xxx  (Odds & Ends)        + 5100xxxx (metadatos)
dlc755  →  20055xxx  (Aikotoba)
dlc756  →  20056xxx  (Sekiranun Graffiti)
dlc757  →  20057xxx  (Look This Way, Baby)
dlc758  →  20058xxx  (Change Me)
dlc759  →  20059xxx  (Yellow)
dlc760  →  20060xxx  (Solitude's End)
dlc761  →  20061xxx  (To the End of Infinity)
dlc762  →  20062xxx  (Just Be Friends)
dlc763  →  20063xxx  (Rosary Pale)
dlc764  →  20064xxx  (Rolling Girl)
dlc765  →  20065xxx  (Though My Song Has No Form)
dlc766  →  20066xxx  (magnet)
dlc767  →  20067xxx  (Marginal)
dlc768  →  20068xxx  (When First Love Ends)
dlc769  →  20069xxx  (Electric Angel)
dlc770  →  20070xxx  (Promise)
```

En DLCs se traduce solo `200xx5xx` (inglés). El romaji `200xx0xx` y los créditos `[En]...` / `5100xxxx` se preservan intactos.

---

<a id="s8"></a>

## 8. Referencia rápida: magic y tamaños

| Magic      | Dónde                                                | Tamaño cabecera               |
| ---------- | ---------------------------------------------------- | ----------------------------: |
| `STRA`     | `.str` (base y DLC)                                  | 0x40 + tabla                  |
| `POF0`     | dentro del STRA                                      | 0x20 (base y DLC)             |
| `ENRS`     | dentro del STRA base                                 | 0x20                          |
| `EOFC`     | dentro del STRA                                      | variable (suele ser 4B + pad) |
| `DIVAFILE` | `.ppr`, DLC `.str`                                   | 0x10                          |
| `PSAR`     | `data.psarc`                                         | 0x20                          |
| `PVSC`     | `pv_XXX_system.dsc` (dentro de `pv_XXX_common.farc`) | variable                      |

Ver también:

- `scripts/build_str_array.py` — STRA LE (base)
- `scripts/rebuild_dlc_str.py` — STRA BE + DIVAFILE (DLCs)
- `scripts/build_v4.py` — POF0/ENRS + PSARC multi-target