# Launcher caracol 🐌

## 1. Configurar (config.json)
- `game_name`: título que se ve en el launcher.
- `github_repo`: `tu_usuario/tu_repo` (repo público).
- `game_exe`: nombre del .exe de tu juego dentro del zip (el que exporta GameMaker).
- `asset_name`: dejalo vacío para usar el primer .zip de cada release.

## 2. Probarlo
    pip install -r requirements.txt
    python launcher.py

## 3. Publicar una versión del juego
1. En GameMaker: Build > Create Executable, y comprimí la carpeta resultante en un .zip.
2. GitHub > tu repo > Releases > Create a new release.
3. Tag nuevo y distinto cada vez (v1.0.1, v1.0.2...), adjuntá el .zip, Publish.
Al abrir el launcher, los jugadores reciben la versión nueva solos.

## 4. Crear el instalador (FatSnail-Setup.exe)
Le das a los jugadores **solo `FatSnail-Setup.exe`** (nunca el .py). Instala en AppData sin pedir administrador, crea acceso directo con el ícono y desinstala limpio.

**Opción A (en tu PC):** instalá Python (python.org, tildando "Add Python to PATH") e Inno Setup (jrsoftware.org/isdl.php) y hacé doble clic en `build.bat`. Te deja `installer\FatSnail-Setup.exe`.

**Opción B (sin instalar nada):** subí esta carpeta a un repo de GitHub **aparte del juego**, andá a Actions > "Crear instalador" > Run workflow, y bajá `FatSnail-Setup` desde "Artifacts".

## Festividades (easter eggs)
Cambian solas según la fecha de la PC: Navidad (15-26 dic), fin de año, Reyes (5-6 ene), San Valentín (13-14 feb),
Pascua, Primavera (21 sep), Halloween (28-31 oct) y Día de Muertos (1-2 nov). Traen decoración que cae, gorrito para el
caracol y mensajes al hacerle clic. **El 21 de agosto todos los sprites son una pasa.**
Para verlas antes de tiempo poné en config.json, por ejemplo, `"fecha_prueba": "08-21"` (formato MM-DD; vacío = fecha real).

## Pantalla completa
Botón de arriba a la derecha (el de las esquinas) o tecla F11. Esc para salir.

## Al jugar
Al tocar JUGAR el launcher se esconde, y cuando cerrás el juego vuelve a aparecer (y busca actualizaciones de nuevo).
Si preferís que se cierre del todo, poné `"close_on_play": true` en config.json.

## Ícono para launcher.py
Un archivo .py no puede tener ícono propio. Hacé doble clic en `crear_acceso_directo.bat`: crea en el escritorio un
acceso directo con el ícono del caracol que abre el launcher sin ventana negra. (El Launcher.exe / instalador ya trae su ícono.)

## La pasa del 21 de agosto
Por defecto es pixel art. Para usar tu propia imagen, guardala como `pasa.png` (idealmente con fondo transparente; si
tiene fondo blanco, se lo saca solo) junto a `launcher.py` / `Launcher.exe`, o dentro de `assets` antes de compilar.
Usá una imagen libre de derechos (Pixabay, Wikimedia Commons con licencia CC0/dominio público) o hecha por vos.

## Borrar partidas
El botón borra la carpeta `save_folder` dentro de `%LOCALAPPDATA%` (ya está configurada con la de tu juego). Pide confirmación mostrando la ruta.

## Qué hace
- Música de fondo en loop (assets/music.mp3, solo Windows) con botón de silencio arriba a la derecha. El volumen se cambia con `music_volume` (0 a 1) en config.json.
- Si `game_exe` está vacío, busca solo el .exe del juego.
- Barra de progreso con el caracol caminando y dejando baba (clic en el caracol = se esconde).
- Descarga con reanudación si se corta internet, y verificación SHA-256 automática.
- Borra los archivos que ya no existen en la versión nueva.
- Sin internet y con el juego instalado, deja jugar igual.
- Botón Reparar: vuelve a bajar e instalar la versión actual.
- Botón Tutorial: muestra tus dos imágenes de tutorial.
