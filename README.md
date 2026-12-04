# Manesito Client 0.3.0

Launcher de escritorio para Minecraft Java Edition, desarrollado con Python y PySide6. Esta versión establece la base del proyecto y del actualizador de GitHub.

## Características de esta versión

- Interfaz de escritorio inspirada en las referencias visuales de Topo Launcher.
- Navegación entre Jugar, Skins y Ajustes.
- Selector de cargador Vanilla / Forge. La versión de Minecraft se fija desde `MINECRAFT_VERSION` en `main.py`; el usuario no elige versiones desde la interfaz.
- Ajustes locales de RAM, Java, pantalla y directorio del juego.
- Importación local de skins PNG y selección de modelo Steve/Alex.
- Biblioteca local de capas.
- Sección Mis archivos protegida con contraseña almacenada mediante PBKDF2.
- Comprobación de actualizaciones mediante GitHub Releases.
- Datos personales guardados fuera de la carpeta del programa, en `%APPDATA%\ManesitoClient`, para conservarlos al actualizar.

## Repositorio y actualizaciones

El actualizador consulta las publicaciones de este repositorio:

`https://github.com/manesitooox/Manesito-Client`

Para publicar una actualización:

1. Actualiza `APP_VERSION` en `main.py` usando versionado semántico, por ejemplo `0.3.1`.
2. Actualiza también la versión indicada en el encabezado y en este README cuando corresponda.
3. Crea y sube una etiqueta Git que comience con `v`, por ejemplo `v0.3.1`.
4. La acción de GitHub definida en `.github/workflows/release.yml` creará una GitHub Release y adjuntará `Manesito-Client-Windows.zip`.
5. El launcher instalado detectará la publicación y ofrecerá descargarla.

El ZIP publicado contiene el código fuente Python (`main.py`, `requirements.txt` y `README.md`). Esta distribución está pensada para instalaciones que ejecutan el launcher desde Python. Antes de distribuir una versión a otras personas, hay que probar el ciclo completo de actualización en Windows.

## Instalación para desarrollo

Requisitos: Windows 10/11 y Python 3.10 o superior.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

## Configuración del proyecto

- `APP_VERSION`: versión de Manesito Client.
- `GITHUB_OWNER` y `GITHUB_REPO`: repositorio que publica las actualizaciones.
- `MINECRAFT_VERSION`: versión de Minecraft fijada para esta compilación.
- `UPDATE_ASSET_NAME`: nombre del ZIP que adjunta cada GitHub Release.

## Estado actual y limitaciones

Esta versión sigue siendo un prototipo de interfaz. El motor real para descargar, instalar y ejecutar Minecraft/Forge, la vista previa 3D y la integración efectiva de skins/capas aún están pendientes. El botón JUGAR todavía no inicia Minecraft. El modo offline está previsto para el flujo de juego futuro; no permite entrar a servidores que exijan autenticación oficial.

La actualización automática de esta versión es una primera implementación y debe probarse en Windows antes de considerarla lista para distribución general.
