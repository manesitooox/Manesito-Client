"""
Manesito Client 0.3.3
Interfaz de escritorio inspirada en la distribución visual mostrada por el usuario.
Esta versión implementa navegación, ajustes locales, importación de skins y actualizaciones desde GitHub
y protección de "Mis archivos". Todavía no instala ni ejecuta Minecraft.
"""
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import re
import sys
import tempfile
import urllib.request
import urllib.error
import zipfile
import ctypes
from pathlib import Path, PurePosixPath

# Rutas de bibliotecas nativas de Qt para Windows
QT_DLL_HANDLES = []

import PySide6

PYSIDE6_DIR = Path(PySide6.__file__).resolve().parent

for qt_directory in (
    PYSIDE6_DIR,
    PYSIDE6_DIR / "lib",
    PYSIDE6_DIR / "bin",
):
    if qt_directory.is_dir():
        QT_DLL_HANDLES.append(
            os.add_dll_directory(str(qt_directory))
        )

from PySide6.QtCore import Qt, QSize, QTimer, QThread, Signal
from PySide6.QtGui import QFont, QPixmap, QIcon
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QLineEdit, QComboBox,
    QSlider, QMessageBox, QDialog, QFormLayout, QDialogButtonBox,
    QStackedWidget, QSizePolicy, QCheckBox, QFileDialog, QScrollArea,
    QTabWidget, QListWidget, QListWidgetItem
)

APP_NAME = "Manesito Client"
APP_VERSION = "0.3.3"
MANESITO_API_URL = "http://127.0.0.1:8000"
def manesito_api_request(path, method="GET", data=None, token=None):
    url = MANESITO_API_URL.rstrip("/") + path

    headers = {
        "Accept": "application/json"
    }

    body = None

    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"

    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = urllib.request.Request(
        url,
        data=body,
        headers=headers,
        method=method
    )

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))

    except urllib.error.HTTPError as error:
        try:
            detail = json.loads(error.read().decode("utf-8"))
        except Exception:
            detail = {"detail": "Error de comunicación con Manesito Auth."}

        raise RuntimeError(
            detail.get("detail", "Error de autenticación.")
        ) from None

    except urllib.error.URLError:
        raise RuntimeError(
            "No se pudo conectar con Manesito Auth."
        ) from None
# Configura estos dos valores cuando crees el repositorio público en GitHub.
GITHUB_OWNER = "manesitooox"
GITHUB_REPO = "Manesito-Client"
MINECRAFT_VERSION = "1.16.5"
UPDATE_ASSET_NAME = "Manesito-Client-Windows.zip"
MODPACKS_CATALOG_URL = "https://raw.githubusercontent.com/manesitooox/Manesito-Modpacks/main/catalog.json"
FORGE_1165_36234_INSTALLER_URL = (
    "https://maven.minecraftforge.net/net/minecraftforge/forge/"
    "1.16.5-36.2.34/forge-1.16.5-36.2.34-installer.jar"
)
FORGE_1165_36234_INSTALLER_SHA1 = "ab306b654c44d659ce69da5d4f87590b66dc91e8"
APP_DIR = Path(os.getenv("APPDATA", str(Path.home()))) / "ManesitoClient"
CONFIG_FILE = APP_DIR / "config.json"
SKINS_DIR = APP_DIR / "skins"
LAYERS_DIR = APP_DIR / "layers"
FILES_DIR = APP_DIR / "Mis archivos"
PBKDF2_ROUNDS = 310_000

DEFAULTS = {
    "nickname": "Manesito",
    "ram_gb": 4,
    "version": MINECRAFT_VERSION,
    "loader": "Forge",
    "game_dir": str(Path.home() / "AppData" / "Roaming" / ".minecraft"),
    "java_path": "",
    "fullscreen": True,
    "night_mode": True,
    "particles": True,
    "skin_model": "Steve",
    "skin_file": "",
    "layer_file": ""
}

def ensure_dirs():
    for path in (APP_DIR, SKINS_DIR, LAYERS_DIR, FILES_DIR):
        path.mkdir(parents=True, exist_ok=True)

def load_config():
    ensure_dirs()
    data = DEFAULTS.copy()
    if CONFIG_FILE.exists():
        try:
            stored = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                data.update(stored)
        except (json.JSONDecodeError, OSError):
            pass
    return data

def save_config(config):
    ensure_dirs()
    CONFIG_FILE.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")

def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS)
    return {"salt": salt.hex(), "hash": digest.hex(), "rounds": PBKDF2_ROUNDS}

def verify_password(password, saved):
    try:
        salt = bytes.fromhex(saved["salt"])
        expected = bytes.fromhex(saved["hash"])
        rounds = int(saved.get("rounds", PBKDF2_ROUNDS))
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)
        return secrets.compare_digest(actual, expected)
    except (KeyError, ValueError, TypeError):
        return False

class PasswordDialog(QDialog):
    def __init__(self, parent=None, setup=False):
        super().__init__(parent)
        self.setup = setup
        self.setWindowTitle("Configurar clave" if setup else "Acceso protegido")
        self.setMinimumWidth(390)
        self.setModal(True)
        self.setStyleSheet("""
            QDialog {
                background-color: #0b1711;
                color: #e8eee9;
            }

            QLabel {
                color: #e8eee9;
                font-size: 10pt;
            }

            QLabel#dialogTitle {
                color: #e8eee9;
                font-size: 13pt;
                font-weight: bold;
            }

            QLabel#muted {
                color: #a8b8ad;
            }

            QLineEdit {
                background-color: #07110c;
                color: #e8eee9;
                border: 1px solid #294536;
                border-radius: 5px;
                padding: 10px;
                selection-background-color: #e34b45;
            }

            QLineEdit:focus {
                border: 1px solid #e34b45;
            }

            QPushButton {
                background-color: #e34b45;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px 22px;
                min-width: 75px;
            }

            QPushButton:hover {
                background-color: #f05b54;
            }
        """)

        layout = QVBoxLayout(self)
        title = QLabel("CREAR CLAVE DE ACCESO" if setup else "MIS ARCHIVOS")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)
        info = QLabel("Crea una clave para proteger esta carpeta." if setup else "Introduce tu clave para acceder a los archivos del launcher.")
        info.setObjectName("muted")
        info.setWordWrap(True)
        layout.addWidget(info)
        form = QFormLayout()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("Contraseña")
        form.addRow("Clave:", self.password)
        self.confirm = None
        if setup:
            self.confirm = QLineEdit()
            self.confirm.setEchoMode(QLineEdit.Password)
            self.confirm.setPlaceholderText("Repite la contraseña")
            form.addRow("Confirmar:", self.confirm)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.validate)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def validate(self):
        value = self.password.text()

        if len(value) < 6:
            QMessageBox.warning(
                self,
                "Clave demasiado corta",
                "Utiliza al menos 6 caracteres."
            )
            return

        if self.setup and value != self.confirm.text():
            QMessageBox.warning(
                self,
                "Las claves no coinciden",
                "Vuelve a escribir la misma clave en ambos campos."
            )
            return

        self.accept()

class ModpackInstallWorker(QThread):
    progress = Signal(str)
    succeeded = Signal(dict)
    failed = Signal(str)

    def __init__(self, modpack, instance_dir, java_path):
        super().__init__()
        self.modpack = dict(modpack)
        self.instance_dir = Path(instance_dir)
        self.java_path = java_path or ""

    @staticmethod
    def _download(url, destination, timeout=60):
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "Manesito-Client/0.3.2", "Accept": "*/*"}
        )
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".part")
        digest_sha256 = hashlib.sha256()
        digest_sha1 = hashlib.sha1()
        with urllib.request.urlopen(request, timeout=timeout) as response:
            with temporary.open("wb") as output:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
                    digest_sha256.update(chunk)
                    digest_sha1.update(chunk)
        temporary.replace(destination)
        return digest_sha256.hexdigest(), digest_sha1.hexdigest()


def _find_java8(self):
    candidates = []

    # Primero comprobamos la ruta configurada manualmente.
    if self.java_path:
        candidates.append(Path(self.java_path.strip()))

    # Buscamos instalaciones de Java 8 de Eclipse Adoptium.
    adoptium_dir = Path("C:/Program Files/Eclipse Adoptium")
    if adoptium_dir.exists():
        for java in sorted(adoptium_dir.glob("jdk-8*/bin/java.exe")):
            candidates.append(java)

    # Otras ubicaciones habituales de Java 8.
    java_dir = Path("C:/Program Files/Java")
    if java_dir.exists():
        for java in sorted(java_dir.glob("*/bin/java.exe")):
            candidates.append(java)

    # Java disponible en PATH.
    path_java = shutil.which("java")
    if path_java:
        candidates.append(Path(path_java))

    checked = set()

    for java in candidates:
        if java.name.lower() == "javaw.exe":
            java = java.with_name("java.exe")

        java_key = str(java).lower()
        if java_key in checked:
            continue
        checked.add(java_key)

        if not java.exists() and not shutil.which(str(java)):
            continue

        try:
            result = subprocess.run(
                [str(java), "-version"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False
            )
        except Exception:
            continue

        version_text = (result.stdout or "") + "\n" + (result.stderr or "")
        match = re.search(
            r'version\s+"(?:1\.)?(\d+)',
            version_text,
            re.IGNORECASE
        )

        if match and int(match.group(1)) == 8:
            return str(java)

    raise RuntimeError(
        "No encontramos una instalación válida de Java 8 de 64 bits. "
        "Instálala o comprueba su ubicación."
    )

    @staticmethod
    def _safe_extract_overrides(archive, game_dir):
        game_root = Path(game_dir).resolve()
        extracted = 0
        with zipfile.ZipFile(archive, "r") as zf:
            for info in zf.infolist():
                name = info.filename.replace("\\", "/")
                if name == "manifest.json":
                    continue
                if not name.startswith("overrides/"):
                    continue
                relative = PurePosixPath(name).parts[1:]
                if not relative or any(part in ("", ".", "..") for part in relative):
                    raise RuntimeError("El ZIP contiene una ruta de archivos no segura.")
                target = game_root.joinpath(*relative).resolve()
                if target != game_root and game_root not in target.parents:
                    raise RuntimeError("El ZIP intenta escribir fuera de la instancia.")
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)
                extracted += 1
        return extracted

    def run(self):
        try:
            self.progress.emit("Comprobando Java 8 para Minecraft 1.16.5...")
            java = self._find_java8()

            manifest_url = self.modpack.get("manifest_url", "")
            if not isinstance(manifest_url, str) or not manifest_url.startswith(
                "https://raw.githubusercontent.com/manesitooox/Manesito-Modpacks/"
            ):
                raise RuntimeError("La URL del manifiesto no pertenece al repositorio oficial de Manesito.")

            self.progress.emit("Consultando el manifiesto oficial de Permadeath...")
            request = urllib.request.Request(
                manifest_url,
                headers={"User-Agent": "Manesito-Client/0.3.2", "Accept": "application/json"}
            )
            with urllib.request.urlopen(request, timeout=20) as response:
                manifest = json.loads(response.read().decode("utf-8"))

            if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
                raise RuntimeError("El manifiesto del modpack no tiene un formato compatible.")
            if manifest.get("id") != self.modpack.get("id"):
                raise RuntimeError("El identificador del manifiesto no coincide con el catálogo.")
            minecraft = manifest.get("minecraft", {}).get("version")
            loader = manifest.get("loader", {})
            if minecraft != "1.16.5" or loader.get("type") != "forge" or loader.get("version") != "36.2.34":
                raise RuntimeError("Esta versión del instalador solo admite Permadeath 1.16.5 con Forge 36.2.34.")

            distribution = manifest.get("distribution", {})
            archive_url = distribution.get("download_url", "")
            archive_name = distribution.get("asset_name", "")
            expected_sha256 = distribution.get("sha256", "").lower()
            if (
                not archive_url.startswith("https://github.com/manesitooox/Manesito-Modpacks/releases/download/")
                or archive_name != "Permadeath-1.0.0.zip"
                or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256)
            ):
                raise RuntimeError("Los datos de descarga del paquete no son válidos o no son oficiales.")

            downloads_dir = self.instance_dir / "downloads"
            game_dir = self.instance_dir / "game"
            downloads_dir.mkdir(parents=True, exist_ok=True)
            game_dir.mkdir(parents=True, exist_ok=True)

            self.progress.emit("Descargando el paquete oficial de Permadeath...")
            archive_path = downloads_dir / archive_name
            actual_sha256, _ = self._download(archive_url, archive_path, timeout=120)
            if actual_sha256.lower() != expected_sha256:
                archive_path.unlink(missing_ok=True)
                raise RuntimeError("La verificación SHA-256 del paquete falló. El archivo descargado fue descartado.")

            self.progress.emit("Aplicando configuraciones y archivos personalizados...")
            with zipfile.ZipFile(archive_path, "r") as zf:
                if "manifest.json" not in zf.namelist():
                    raise RuntimeError("El paquete no contiene el manifiesto de CurseForge esperado.")
                curseforge_manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            if curseforge_manifest.get("minecraft", {}).get("version") != "1.16.5":
                raise RuntimeError("El manifiesto de CurseForge no corresponde a Minecraft 1.16.5.")
            extracted_count = self._safe_extract_overrides(archive_path, game_dir)
            (self.instance_dir / "curseforge-manifest.json").write_text(
                json.dumps(curseforge_manifest, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )

            self.progress.emit("Descargando el instalador oficial de Forge 36.2.34...")
            forge_installer = downloads_dir / "forge-1.16.5-36.2.34-installer.jar"
            _, actual_sha1 = self._download(
                FORGE_1165_36234_INSTALLER_URL,
                forge_installer,
                timeout=120
            )
            if actual_sha1.lower() != FORGE_1165_36234_INSTALLER_SHA1:
                forge_installer.unlink(missing_ok=True)
                raise RuntimeError("La verificación SHA-1 del instalador de Forge falló. El archivo fue descartado.")

            # Forge 1.16.x expects a Minecraft launcher profile file in the target game directory.
            profiles_file = game_dir / "launcher_profiles.json"
            if not profiles_file.exists():
                profiles_file.write_text(
                    json.dumps({"profiles": {}, "settings": {}, "version": 3}, indent=2),
                    encoding="utf-8"
                )

            self.progress.emit("Instalando Minecraft y Forge en la instancia independiente...")
            result = subprocess.run(
                [java, "-jar", str(forge_installer), "--installClient", str(game_dir)],
                cwd=str(downloads_dir),
                capture_output=True,
                text=True,
                timeout=900,
                check=False
            )
            if result.returncode != 0:
                details = (result.stderr or result.stdout or "Sin detalles del instalador.")[-1800:]
                raise RuntimeError("El instalador de Forge terminó con un error.\n\n" + details)

            forge_versions = list((game_dir / "versions").glob("*forge*36.2.34*")) if (game_dir / "versions").exists() else []
            if not forge_versions:
                raise RuntimeError(
                    "Forge terminó sin informar errores, pero no encontramos su perfil dentro de la instancia. "
                    "No marcaremos la instalación como completada."
                )

            metadata_path = self.instance_dir / "instance.json"
            metadata = {}
            if metadata_path.exists():
                try:
                    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                except Exception:
                    metadata = {}
            metadata.update({
                "minecraft_version": "1.16.5",
                "loader": "Forge",
                "loader_version": "36.2.34",
                "game_directory": str(game_dir.resolve()),
                "installation_stage": "forge_installed_mods_pending",
                "mods_pending": len(curseforge_manifest.get("files", [])),
                "overrides_extracted": extracted_count
            })
            metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=4), encoding="utf-8")
            self.succeeded.emit({
                "game_dir": str(game_dir.resolve()),
                "mods_pending": len(curseforge_manifest.get("files", [])),
                "overrides_extracted": extracted_count
            })
        except Exception as error:
            self.failed.emit(str(error))


class ManesitoWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        icon_path = Path(__file__).parent / "assets" / "manesito_client.ico"
        self.setWindowIcon(QIcon(str(icon_path)))
        self.config = load_config()
        self.session_token = None
        self.account_username = None
        self.setWindowTitle(APP_NAME)
        self.resize(1366, 768)
        self.setMinimumSize(1050, 680)
        self.nav_buttons = []
        self.available_update = None
        self.modpacks_catalog = []
        self.modpack_install_worker = None
        self.build_ui()
        self.apply_style()
        self.sync_controls()
        self.set_page(0)
        if GITHUB_OWNER != "":
            QTimer.singleShot(1800, self.check_for_updates)

    def make_button(self, text, object_name="outlineButton", callback=None):
        button = QPushButton(text)
        button.setObjectName(object_name)
        button.setCursor(Qt.PointingHandCursor)
        if callback:
            button.clicked.connect(callback)
        return button

    def show_themed_message(self, icon, title, message):
        dialog = QMessageBox(self)
        dialog.setIcon(icon)
        dialog.setWindowTitle(title)
        dialog.setText(message)
        dialog.setStandardButtons(QMessageBox.Ok)

        dialog.setStyleSheet("""
            QMessageBox {
                background-color: #0b1711;
                color: #e8eee9;
            }

            QMessageBox QLabel {
                color: #e8eee9;
                font-size: 10pt;
                min-width: 280px;
            }

            QMessageBox QPushButton {
                background-color: #e34b45;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px 22px;
                min-width: 70px;
            }

            QMessageBox QPushButton:hover {
                background-color: #f05b54;
            }
        """)

        dialog.exec()

    def show_themed_warning(self, title, message):
        self.show_themed_message(
            QMessageBox.Warning,
            title,
            message
        )

    def open_login(self):
        visible = self.login_form.isVisible()

        self.register_form.hide()
        self.register_button.setText("CREAR CUENTA")

        self.login_form.setVisible(not visible)

        if not visible:
            self.login_username.setFocus()
            self.login_button.setText("CERRAR")
        else:
            self.login_button.setText("INICIAR SESIÓN")

    def open_register(self):
        visible = self.register_form.isVisible()

        self.login_form.hide()
        self.login_button.setText("INICIAR SESIÓN")

        self.register_form.setVisible(not visible)

        if not visible:
            self.register_username.setFocus()
            self.register_button.setText("CERRAR")
        else:
            self.register_button.setText("CREAR CUENTA")
    def perform_login(self):
        username = self.login_username.text().strip()
        password = self.login_password.text()

        if not username or not password:
            self.show_themed_warning(
                "Campos incompletos",
                "Ingresa tu usuario y contraseña."
            )
            return

        self.submit_login_button.setEnabled(False)
        self.submit_login_button.setText("CONECTANDO...")

        try:
            response = manesito_api_request(
                "/login",
                method="POST",
                data={
                    "username": username,
                    "password": password
                }
            )

            if (
                response.get("status") != "success"
                or not response.get("access_token")
                or not isinstance(response.get("account"), dict)
            ):
                raise RuntimeError("La API devolvió una respuesta no válida.")

            self.session_token = response["access_token"]
            self.account_username = response["account"]["username"]

            self.account_status.setText(
                f"Sesión iniciada como {self.account_username}"
            )

            self.login_password.clear()
            self.login_form.hide()
            self.login_button.setText("VER CUENTA")
            self.logout_button.show()
            self.register_button.hide()

            self.show_themed_message(
                QMessageBox.Information,
                "Bienvenido",
                f"¡Hola, {self.account_username}!\n"
                "Has iniciado sesión correctamente."
            )

        except RuntimeError as error:
            self.show_themed_warning(
                "Error de inicio de sesión",
                str(error)
            )

        finally:
            self.submit_login_button.setEnabled(True)
            self.submit_login_button.setText("INICIAR SESIÓN")


    def perform_logout(self):
        if not self.session_token:
            return

        try:
            manesito_api_request(
                "/logout",
                method="POST",
                token=self.session_token
            )

        except RuntimeError as error:
            self.show_themed_warning(
                "Error al cerrar sesión",
                str(error)
            )
            return

        self.session_token = None
        self.account_username = None

        self.account_status.setText("No has iniciado sesión")

        self.login_button.setText("INICIAR SESIÓN")

        self.logout_button.hide()
        self.register_button.show()

        self.login_form.hide()
        self.register_form.hide()

        self.show_themed_message(
            QMessageBox.Information,
            "Sesión cerrada",
            "Has cerrado sesión correctamente."
        )

    def perform_register(self):
        username = self.register_username.text().strip()
        nickname = self.register_nickname.text().strip()
        password = self.register_password.text()
        password_confirm = self.register_password_confirm.text()

        if not username or not nickname or not password or not password_confirm:
            self.show_themed_warning(
                "Campos incompletos",
                "Completa todos los campos."
            )
            return

        if password != password_confirm:
            self.show_themed_warning(
                "Contraseñas diferentes",
                "Las contraseñas no coinciden."
            )
            return

        if not 3 <= len(username) <= 24:
            self.show_themed_warning(
                "Usuario inválido",
                "El usuario debe tener entre 3 y 24 caracteres."
            )
            return

        if not 3 <= len(nickname) <= 16:
            self.show_themed_warning(
                "Nickname inválido",
                "El nickname debe tener entre 3 y 16 caracteres."
            )
            return

        if not username.replace("_", "").isalnum():
            self.show_themed_warning(
                "Usuario inválido",
                "Solo se permiten letras, números y guion bajo (_)."
            )
            return

        if not nickname.replace("_", "").isalnum():
            self.show_themed_warning(
                "Nickname inválido",
                "Solo se permiten letras, números y guion bajo (_)."
            )
            return

        if not 12 <= len(password) <= 128:
            self.show_themed_warning(
                "Contraseña inválida",
                "La contraseña debe tener entre 12 y 128 caracteres."
            )
            return

        self.submit_register_button.setEnabled(False)
        self.submit_register_button.setText("CREANDO CUENTA...")

        try:
            response = manesito_api_request(
                "/register",
                method="POST",
                data={
                    "username": username,
                    "nickname": nickname,
                    "password": password
                }
            )

            if (
                response.get("status") != "success"
                or not isinstance(response.get("account"), dict)
            ):
                raise RuntimeError("La API devolvió una respuesta no válida.")

            if (
                response["account"].get("username") != username
                or response["account"].get("nickname") != nickname
            ):
                raise RuntimeError("Los datos recibidos de la API no coinciden.")

            self.register_password.clear()
            self.register_password_confirm.clear()

            self.register_form.hide()
            self.register_button.setText("CREAR CUENTA")

            self.login_username.setText(username)
            self.login_password.setFocus()
            self.login_form.show()
            self.login_button.setText("CERRAR")

            self.show_themed_message(
                QMessageBox.Information,
                "Cuenta creada",
                "¡Tu cuenta Manesito fue creada correctamente!\n"
                "Ahora puedes iniciar sesión."
            )

        except RuntimeError as error:
            self.show_themed_warning(
                "Error de registro",
                str(error)
            )

        finally:
            self.submit_register_button.setEnabled(True)
            self.submit_register_button.setText("CREAR MI CUENTA")

    def build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(210)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(22, 22, 22, 18)
        side.setSpacing(10)

        self.logo = QLabel()
        self.logo.setAlignment(Qt.AlignCenter)

        logo_pixmap = QPixmap(
            str(Path(__file__).parent / "assets" / "manesito_studio_transparente.png")
        )

        self.logo.setPixmap(
            logo_pixmap.scaled(
                160,
                90,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
        )

        side.addWidget(self.logo)
        brand = QLabel("MANESITO")
        brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignCenter)
        sub = QLabel("CLIENT")
        sub.setObjectName("brandSub")
        sub.setAlignment(Qt.AlignCenter)
        side.addWidget(brand)
        side.addWidget(sub)
        side.addSpacing(20)
        caption = QLabel("TU UNIVERSO")
        caption.setObjectName("sideCaption")
        side.addWidget(caption)

        self.nav_play = self.nav_button("Jugar")
        self.nav_modpacks = self.nav_button("Modpacks")
        self.nav_skins = self.nav_button("Skins")
        self.nav_settings = self.nav_button("Ajustes")
        for btn in (self.nav_play, self.nav_modpacks, self.nav_skins, self.nav_settings):
            side.addWidget(btn)
        side.addStretch(1)
        self.install_info = QLabel("MANESITO\n1.16.5\nForge 36.2.34")
        self.install_info.setObjectName("installInfo")
        self.install_info.setWordWrap(True)
        side.addWidget(self.install_info)
        self.footer_side = QLabel("Modo offline\nMANESITO CLIENT")
        self.footer_side.setObjectName("muted")
        side.addWidget(self.footer_side)
        outer.addWidget(sidebar)

        content = QWidget()
        content.setObjectName("mainArea")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(30, 16, 30, 18)
        content_layout.setSpacing(10)

        top = QHBoxLayout()
        self.page_heading = QLabel("JUGAR")
        self.page_heading.setObjectName("pageTitle")
        top.addWidget(self.page_heading)
        top.addStretch(1)
        edition = QLabel("JAVA EDITION")
        edition.setObjectName("edition")
        top.addWidget(edition)
        content_layout.addLayout(top)

        self.pages = QStackedWidget()
        self.pages.addWidget(self.build_play_page())
        self.pages.addWidget(self.build_modpacks_page())
        self.pages.addWidget(self.build_skins_page())
        self.pages.addWidget(self.build_settings_page())
        content_layout.addWidget(self.pages, 1)

        self.global_status = QLabel(f"Manesito Client {APP_VERSION}")
        self.global_status.setObjectName("statusBar")
        content_layout.addWidget(self.global_status)
        outer.addWidget(content, 1)

    def nav_button(self, text):
        btn = QPushButton(text)
        btn.setObjectName("navButton")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setCheckable(True)
        btn.clicked.connect(lambda checked=False, b=btn: self.set_page(self.nav_buttons.index(b)))
        self.nav_buttons.append(btn)
        return btn

    def build_play_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        hero = QFrame()
        hero.setObjectName("hero")
        hero.setMinimumHeight(330)
        background_path = Path(__file__).resolve().parent / "assets" / "play_background.jpg"

        if background_path.exists():
            hero.setStyleSheet(f"""
                QFrame#hero {{
                    border-image: url("{background_path.as_posix()}") 0 0 0 0 stretch stretch;
                }}
            """)
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(28, 22, 28, 20)
        hero_layout.setSpacing(8)

        top = QHBoxLayout()
        tag = QLabel("BIENVENIDO A")
        tag.setObjectName("welcome")
        top.addWidget(tag)
        top.addStretch(1)
        self.files_button = self.make_button("Mis archivos", "smallButton", self.open_protected_files)
        top.addWidget(self.files_button)
        hero_layout.addLayout(top)

        self.hero_name = QLabel("MANESITO CLIENT")
        self.hero_name.setObjectName("heroName")
        hero_layout.addWidget(self.hero_name)
        hero_version = QLabel("MINECRAFT JAVA EDITION")
        hero_version.setObjectName("heroVersion")
        hero_layout.addWidget(hero_version)
        hero_layout.addStretch(1)

        actions = QHBoxLayout()
        self.skin_shortcut = self.make_button("PERSONALIZAR SKIN", "outlineButton", lambda: self.set_page(2))
        self.mods_shortcut = self.make_button("CARPETA DE MODS", "outlineButton", self.open_mods_folder)
        actions.addWidget(self.skin_shortcut)
        actions.addWidget(self.mods_shortcut)
        actions.addStretch(1)
        hero_layout.addLayout(actions)
        layout.addWidget(hero)

         # PANEL DE CUENTA MANESITO
        account_panel = QFrame()
        account_panel.setObjectName("launchPanel")

        account_layout = QVBoxLayout(account_panel)
        account_layout.setContentsMargins(20, 12, 20, 12)

        account_header = QHBoxLayout()

        account_info = QVBoxLayout()

        account_title = QLabel("CUENTA MANESITO")
        account_title.setObjectName("fieldLabel")
        account_info.addWidget(account_title)

        self.account_status = QLabel("No has iniciado sesión")
        self.account_status.setObjectName("muted")
        account_info.addWidget(self.account_status)

        account_header.addLayout(account_info)
        account_header.addStretch(1)
        self.register_button = self.make_button(
            "CREAR CUENTA",
            "outlineButton",
            self.open_register
        )
        account_header.addWidget(self.register_button)

        self.login_button = self.make_button(
            "INICIAR SESIÓN",
            "playButton",
            self.open_login
        )
        account_header.addWidget(self.login_button)

        self.logout_button = self.make_button(
            "CERRAR SESIÓN",
            "outlineButton",
            self.perform_logout
        )
        self.logout_button.hide()
        account_header.addWidget(self.logout_button)

        account_layout.addLayout(account_header)

        self.login_form = QFrame()
        login_form_layout = QGridLayout(self.login_form)

        self.login_username = QLineEdit()
        self.login_username.setPlaceholderText("Usuario de Manesito")

        self.login_password = QLineEdit()
        self.login_password.setPlaceholderText("Contraseña")
        self.login_password.setEchoMode(QLineEdit.Password)

        login_form_layout.addWidget(QLabel("Usuario:"), 0, 0)
        login_form_layout.addWidget(self.login_username, 0, 1)

        login_form_layout.addWidget(QLabel("Contraseña:"), 1, 0)
        login_form_layout.addWidget(self.login_password, 1, 1)
        self.submit_login_button = self.make_button(
            "INICIAR SESIÓN",
            "playButton",
            self.perform_login
        )

        login_form_layout.addWidget(
            self.submit_login_button, 2, 0, 1, 2
        )
        self.login_form.hide()
        account_layout.addWidget(self.login_form)

        self.register_form = QFrame()
        register_form_layout = QGridLayout(self.register_form)

        self.register_username = QLineEdit()
        self.register_username.setPlaceholderText("Elige tu usuario Manesito")

        self.register_nickname = QLineEdit()
        self.register_nickname.setPlaceholderText("Tu nickname de Minecraft")

        self.register_password = QLineEdit()
        self.register_password.setPlaceholderText("Elige una contraseña")
        self.register_password.setEchoMode(QLineEdit.Password)

        self.register_password_confirm = QLineEdit()
        self.register_password_confirm.setPlaceholderText("Repite tu contraseña")
        self.register_password_confirm.setEchoMode(QLineEdit.Password)

        register_form_layout.addWidget(QLabel("Usuario:"), 0, 0)
        register_form_layout.addWidget(self.register_username, 0, 1)

        register_form_layout.addWidget(QLabel("Nickname:"), 1, 0)
        register_form_layout.addWidget(self.register_nickname, 1, 1)

        register_form_layout.addWidget(QLabel("Contraseña:"), 2, 0)
        register_form_layout.addWidget(self.register_password, 2, 1)

        register_form_layout.addWidget(QLabel("Confirmar contraseña:"), 3, 0)
        register_form_layout.addWidget(self.register_password_confirm, 3, 1)

        self.submit_register_button = self.make_button(
            "CREAR MI CUENTA",
            "playButton",
            self.perform_register
        )

        register_form_layout.addWidget(
            self.submit_register_button, 4, 0, 1, 2
        )

        self.register_form.hide()
        account_layout.addWidget(self.register_form)

        layout.addWidget(account_panel)

        panel = QFrame()
        panel.setObjectName("launchPanel")
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(20, 12, 20, 16)
        pl.setSpacing(10)
        notice_row = QHBoxLayout()
        notice = QLabel(f"●  MANESITO CLIENT {APP_VERSION}")
        notice.setObjectName("notice")
        notice_row.addWidget(notice)
        notice_row.addStretch(1)
        pl.addLayout(notice_row)
        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setObjectName("separator")
        pl.addWidget(separator)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(7)
        for col, text in enumerate(("INSTALACIÓN", "TU NOMBRE", "MEMORIA RAM")):
            label = QLabel(text)
            label.setObjectName("fieldLabel")
            grid.addWidget(label, 0, col)

        self.loader_combo = QComboBox()
        self.loader_combo.addItems(["Vanilla", "Forge"])
        self.loader_combo.currentTextChanged.connect(self.update_install_info)
        grid.addWidget(self.loader_combo, 1, 0)

        self.nick_input = QLineEdit()
        self.nick_input.setPlaceholderText("Tu nombre de jugador")
        self.nick_input.textChanged.connect(lambda value: self.hero_name.setText(value.upper() if value else "MANESITO CLIENT"))
        grid.addWidget(self.nick_input, 1, 1)

        self.ram_value = QLabel("4 GB")
        self.ram_value.setObjectName("ramValue")
        grid.addWidget(self.ram_value, 1, 2)
        self.ram_slider = QSlider(Qt.Horizontal)
        self.ram_slider.setRange(2, 16)
        self.ram_slider.valueChanged.connect(lambda v: self.ram_value.setText(f"{v} GB"))
        grid.addWidget(self.ram_slider, 2, 2)

        self.game_version_label = QLabel(f"Minecraft {MINECRAFT_VERSION} · versión definida por Manesito Client")
        self.game_version_label.setObjectName("muted")
        grid.addWidget(self.game_version_label, 2, 0, 1, 2)

        self.launch_button = self.make_button("▶  JUGAR", "playButton", self.launch_placeholder)
        grid.addWidget(self.launch_button, 1, 3, 2, 1)
        grid.setColumnStretch(1, 2)
        grid.setColumnStretch(3, 1)
        pl.addLayout(grid)
        layout.addWidget(panel)

        update_row = QHBoxLayout()
        self.update_status = QLabel(f"Manesito Client {APP_VERSION}")
        self.update_status.setObjectName("muted")
        update_row.addWidget(self.update_status, 1)
        self.update_button = self.make_button("INSTALAR ACTUALIZACIÓN", "outlineButton", self.install_available_update)
        self.update_button.hide()
        update_row.addWidget(self.update_button)
        layout.addLayout(update_row)
        layout.addStretch(1)
        return page

    def build_modpacks_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        intro = QLabel("TU PRÓXIMA AVENTURA COMIENZA AQUÍ")
        intro.setObjectName("welcome")
        layout.addWidget(intro)

        title = QLabel("MODPACKS OFICIALES")
        title.setObjectName("heroName")
        layout.addWidget(title)

        panel = QFrame()
        panel.setObjectName("launchPanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(20, 16, 20, 18)
        panel_layout.setSpacing(12)

        description = QLabel(
            "Explora los modpacks publicados por Manesito Studio. "
            "El catálogo es administrado por el creador del launcher; "
            "no se pueden importar paquetes externos."
        )
        description.setObjectName("muted")
        description.setWordWrap(True)
        panel_layout.addWidget(description)

        self.modpacks_status = QLabel(
            "Pulsa «ACTUALIZAR CATÁLOGO» para consultar los modpacks oficiales."
        )
        self.modpacks_status.setObjectName("notice")
        self.modpacks_status.setWordWrap(True)
        panel_layout.addWidget(self.modpacks_status)

        self.modpacks_list = QListWidget()
        self.modpacks_list.setMinimumHeight(220)
        self.modpacks_list.currentItemChanged.connect(self.show_selected_modpack)
        panel_layout.addWidget(self.modpacks_list, 1)

        self.modpacks_detail = QLabel(
            "Selecciona un modpack para consultar sus detalles."
        )
        self.modpacks_detail.setObjectName("notice")
        self.modpacks_detail.setWordWrap(True)
        panel_layout.addWidget(self.modpacks_detail)

        buttons = QHBoxLayout()
        self.modpacks_install_button = self.make_button(
            "INSTALAR",
            "playButton",
            self.prepare_modpack_installation
        )
        self.modpacks_install_button.setEnabled(False)
        buttons.addWidget(self.modpacks_install_button)

        buttons.addStretch(1)
        self.modpacks_refresh_button = self.make_button(
            "ACTUALIZAR CATÁLOGO",
            "outlineButton",
            self.load_modpacks_catalog
        )
        buttons.addWidget(self.modpacks_refresh_button)
        panel_layout.addLayout(buttons)

        layout.addWidget(panel, 1)
        return page

    def show_selected_modpack(self, current, previous=None):
        if current is None:
            self.selected_modpack = None
            self.modpacks_detail.setText(
                "Selecciona un modpack para consultar sus detalles."
            )
            self.modpacks_install_button.setEnabled(False)
            return

        modpack = current.data(Qt.UserRole)
        if not isinstance(modpack, dict):
            self.selected_modpack = None
            self.modpacks_install_button.setEnabled(False)
            return

        self.selected_modpack = modpack
        status = (
            "PRELANZAMIENTO"
            if modpack.get("status") == "prerelease"
            else "OFICIAL"
        )
        description = modpack.get("description", "Sin descripción disponible.")
        self.modpacks_detail.setText(
            f"{modpack.get('name', 'Modpack')}  ·  "
            f"Versión {modpack.get('version', '?')}  ·  {status}\\n"
            f"{description}"
        )
        self.modpacks_install_button.setEnabled(True)

    def prepare_modpack_installation(self):
        modpack = getattr(self, "selected_modpack", None)
        if not modpack:
            return

        modpack_id = modpack.get("id", "")
        modpack_version = modpack.get("version", "")
        safe_chars = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_ .")
        if (
            not isinstance(modpack_id, str)
            or not isinstance(modpack_version, str)
            or not modpack_id
            or not modpack_version
            or any(char not in safe_chars for char in modpack_id)
            or any(char not in safe_chars for char in modpack_version)
            or modpack_id in (".", "..")
            or modpack_version in (".", "..")
        ):
            self.show_themed_message(
                QMessageBox.Warning,
                "Modpack no válido",
                "El identificador o la versión del modpack contienen caracteres no permitidos."
            )
            return

        if self.modpack_install_worker and self.modpack_install_worker.isRunning():
            return

        instance_dir = APP_DIR / "instances" / modpack_id / modpack_version
        game_dir = instance_dir / "game"
        try:
            for directory in (
                game_dir / "mods", game_dir / "config", game_dir / "resourcepacks",
                game_dir / "shaderpacks", game_dir / "saves", instance_dir / "downloads"
            ):
                directory.mkdir(parents=True, exist_ok=True)
            metadata = {
                "id": modpack_id,
                "name": modpack.get("name", "Modpack"),
                "version": modpack_version,
                "status": modpack.get("status", "unknown"),
                "manifest_url": modpack.get("manifest_url", ""),
                "release_url": modpack.get("release_url", ""),
                "game_directory": str(game_dir.resolve()),
                "installation_stage": "directory_prepared"
            }
            (instance_dir / "instance.json").write_text(
                json.dumps(metadata, ensure_ascii=False, indent=4), encoding="utf-8"
            )
        except OSError as error:
            self.show_themed_message(
                QMessageBox.Critical,
                "No se pudo preparar la instalación",
                f"Manesito Client no pudo crear la carpeta del modpack.\n\nDetalle: {error}"
            )
            return

        self.modpacks_install_button.setEnabled(False)
        self.modpacks_install_button.setText("INSTALANDO...")
        self.modpacks_status.setText("Preparando la instalación de Permadeath...")
        self.modpack_install_worker = ModpackInstallWorker(
            modpack, instance_dir, self.config.get("java_path", "")
        )
        self.modpack_install_worker.progress.connect(self.on_modpack_install_progress)
        self.modpack_install_worker.succeeded.connect(self.on_modpack_install_success)
        self.modpack_install_worker.failed.connect(self.on_modpack_install_error)
        self.modpack_install_worker.finished.connect(self.on_modpack_install_finished)
        self.modpack_install_worker.start()

    def on_modpack_install_progress(self, message):
        self.modpacks_status.setText(message)

    def on_modpack_install_success(self, result):
        self.modpacks_status.setText(
            "Minecraft 1.16.5 y Forge 36.2.34 están instalados. "
            f"Faltan {result['mods_pending']} mods por descargar."
        )
        self.show_themed_message(
            QMessageBox.Information,
            "Base de Permadeath instalada",
            "La instancia independiente ya tiene Minecraft 1.16.5, Forge 36.2.34 "
            "y sus archivos personalizados.\n\n"
            f"Mods pendientes: {result['mods_pending']}\n"
            f"Archivos personalizados aplicados: {result['overrides_extracted']}\n\n"
            "Todavía no se puede iniciar el modpack: falta resolver y descargar los archivos de mods."
        )

    def on_modpack_install_error(self, message):
        self.modpacks_status.setText("No se pudo completar la preparación de Permadeath.")
        self.show_themed_message(
            QMessageBox.Warning,
            "Instalación detenida",
            message
        )

    def on_modpack_install_finished(self):
        self.modpacks_install_button.setEnabled(True)
        self.modpacks_install_button.setText("REINTENTAR INSTALACIÓN")

    def load_modpacks_catalog(self):
        self.modpacks_refresh_button.setEnabled(False)
        self.modpacks_refresh_button.setText("CONSULTANDO...")
        self.modpacks_status.setText("Conectando con el catálogo oficial de Manesito...")
        self.modpacks_list.clear()
        self.selected_modpack = None
        self.modpacks_detail.setText(
            "Selecciona un modpack para consultar sus detalles."
        )
        self.modpacks_install_button.setEnabled(False)
        QApplication.processEvents()

        try:
            request = urllib.request.Request(
                MODPACKS_CATALOG_URL,
                headers={
                    "User-Agent": "Manesito-Client-Modpack-Manager",
                    "Accept": "application/json"
                }
            )
            with urllib.request.urlopen(request, timeout=15) as response:
                catalog = json.loads(response.read().decode("utf-8"))

            if not isinstance(catalog, dict) or catalog.get("schema_version") != 1:
                raise RuntimeError("El catálogo tiene un formato o una versión no compatible.")

            modpacks = catalog.get("modpacks")
            if not isinstance(modpacks, list):
                raise RuntimeError("El catálogo no contiene una lista válida de modpacks.")

            official_modpacks = []
            for modpack in modpacks:
                if not isinstance(modpack, dict):
                    continue

                required_fields = ("id", "name", "version", "manifest_url", "release_url")
                if any(not isinstance(modpack.get(field), str) or not modpack[field].strip()
                       for field in required_fields):
                    continue

                # Los borradores no se muestran a los usuarios del launcher.
                if modpack.get("status") not in ("published", "prerelease"):
                    continue

                official_modpacks.append(modpack)

            self.modpacks_catalog = official_modpacks

            for modpack in official_modpacks:
                status = "PRELANZAMIENTO" if modpack.get("status") == "prerelease" else "OFICIAL"
                description = modpack.get("description", "")
                item_text = (
                    f"{modpack['name']}  ·  v{modpack['version']}  ·  {status}"
                    + (f"\n{description}" if description else "")
                )
                item = QListWidgetItem(item_text)
                item.setData(Qt.UserRole, modpack)
                self.modpacks_list.addItem(item)

            if official_modpacks:
                self.modpacks_status.setText(
                    f"Se encontraron {len(official_modpacks)} modpack(s) en el catálogo oficial."
                )
            else:
                self.modpacks_status.setText(
                    "El catálogo se conectó correctamente, pero todavía no hay modpacks publicados."
                )

        except Exception as error:
            self.modpacks_catalog = []
            self.modpacks_status.setText(
                "No se pudo cargar el catálogo. Comprueba tu conexión e inténtalo nuevamente."
            )
            print(f"[Manesito Client] Error al cargar modpacks: {error}")

        finally:
            self.modpacks_refresh_button.setEnabled(True)
            self.modpacks_refresh_button.setText("ACTUALIZAR CATÁLOGO")

    def build_skins_page(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        intro = QLabel("TU PERSONAJE, TU ESTILO")
        intro.setObjectName("welcome")
        outer.addWidget(intro)
        title = QLabel("VESTIDOR")
        title.setObjectName("heroName")
        outer.addWidget(title)

        body = QHBoxLayout()
        body.setSpacing(22)

        preview_area = QFrame()
        preview_area.setObjectName("previewArea")
        preview_layout = QVBoxLayout(preview_area)
        preview_layout.setContentsMargins(12, 12, 12, 12)
        preview_layout.addStretch(1)
        self.skin_preview = QLabel("VISTA PREVIA\n3D")
        self.skin_preview.setObjectName("skinPreview")
        self.skin_preview.setAlignment(Qt.AlignCenter)
        self.skin_preview.setMinimumSize(260, 300)
        preview_layout.addWidget(self.skin_preview, 0, Qt.AlignCenter)
        preview_layout.addStretch(1)
        hint = QLabel("La vista previa 3D se conectará en una siguiente etapa.")
        hint.setObjectName("muted")
        hint.setAlignment(Qt.AlignCenter)
        preview_layout.addWidget(hint)
        rotate_row = QHBoxLayout()
        self.rotate_button = self.make_button("Girar 180", "outlineButton", self.rotate_preview)
        self.center_button = self.make_button("Centrar", "outlineButton", self.center_preview)
        self.auto_rotate = QCheckBox("Auto")
        rotate_row.addWidget(self.rotate_button)
        rotate_row.addWidget(self.center_button)
        rotate_row.addWidget(self.auto_rotate)
        preview_layout.addLayout(rotate_row)
        body.addWidget(preview_area, 3)

        right = QFrame()
        right.setObjectName("settingsCard")
        right.setMinimumWidth(360)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(18, 16, 18, 16)
        right_layout.setSpacing(10)
        current_label = QLabel("SKIN ACTUAL")
        current_label.setObjectName("fieldLabel")
        right_layout.addWidget(current_label)
        self.skin_filename = QLabel("Sin skin importada")
        self.skin_filename.setObjectName("cardTitle")
        right_layout.addWidget(self.skin_filename)

        self.skin_tabs = QTabWidget()
        skin_tab = QWidget()
        skin_layout = QVBoxLayout(skin_tab)
        self.import_skin_btn = self.make_button("IMPORTAR SKIN", "playButton", self.import_skin)
        skin_layout.addWidget(self.import_skin_btn)
        note = QLabel("PNG de 64 × 64 o 64 × 32 píxeles.")
        note.setObjectName("muted")
        skin_layout.addWidget(note)
        self.alex_check = QCheckBox("Brazos delgados (Alex)")
        self.alex_check.stateChanged.connect(self.update_skin_model)
        skin_layout.addWidget(self.alex_check)
        self.steve_button = self.make_button("Volver a Steve", "outlineButton", self.set_steve)
        skin_layout.addWidget(self.steve_button)
        self.apply_skin_btn = self.make_button("APLICAR SKIN", "outlineButton", self.apply_skin)
        skin_layout.addWidget(self.apply_skin_btn)
        skin_layout.addStretch(1)

        layers_tab = QWidget()
        layers_layout = QVBoxLayout(layers_tab)
        self.layer_list = QListWidget()
        self.layer_list.addItem("Sin capa")
        self.layer_list.addItem("Importar capa local…")
        self.layer_list.setMinimumHeight(180)
        layers_layout.addWidget(self.layer_list)
        self.apply_layer_btn = self.make_button("USAR CAPA LOCAL", "outlineButton", self.apply_layer)
        layers_layout.addWidget(self.apply_layer_btn)
        layer_note = QLabel("Las capas locales son una función del launcher; su visibilidad depende del soporte del juego/servidor.")
        layer_note.setObjectName("muted")
        layer_note.setWordWrap(True)
        layers_layout.addWidget(layer_note)
        self.skin_tabs.addTab(skin_tab, "SKIN")
        self.skin_tabs.addTab(layers_tab, "CAPAS")
        right_layout.addWidget(self.skin_tabs)
        body.addWidget(right, 2)
        outer.addLayout(body, 1)
        return page

    def build_settings_page(self):
        page = QWidget()
        page.setStyleSheet("background-color: #0b1711;")

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("""
            QScrollArea {
                background-color: #0b1711;
                border: none;
            }

            QScrollBar:vertical {
                background-color: #0b1711;
                width: 10px;
                margin: 0;
            }

            QScrollBar::handle:vertical {
                background-color: #294536;
                border-radius: 4px;
                min-height: 25px;
            }

            QScrollBar::handle:vertical:hover {
                background-color: #3b654b;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0;
            }
        """)

        scroll.viewport().setStyleSheet(
            "background-color: #0b1711;"
        )

        container = QWidget()
        container.setStyleSheet(
            "background-color: #0b1711;"
        )
        layout = QVBoxLayout(container)
        layout.setContentsMargins(2, 4, 12, 8)
        layout.setSpacing(12)

        appearance = self.card("Apariencia")
        self.night_check = QCheckBox("Modo nocturno")
        self.night_check.setChecked(True)
        self.night_check.stateChanged.connect(self.save_settings)
        self.particles_check = QCheckBox("Fondo animado: partículas")
        self.particles_check.setChecked(True)
        self.particles_check.stateChanged.connect(self.save_settings)
        appearance.layout().addWidget(self.night_check)
        appearance.layout().addWidget(self.particles_check)
        layout.addWidget(appearance)

        performance = self.card("Rendimiento")
        self.ram_setting_label = QLabel("Memoria asignada: 4 GB")
        self.ram_setting_label.setObjectName("muted")
        performance.layout().addWidget(self.ram_setting_label)
        self.ram_setting_slider = QSlider(Qt.Horizontal)
        self.ram_setting_slider.setRange(2, 16)
        self.ram_setting_slider.valueChanged.connect(self.update_ram_from_settings)
        performance.layout().addWidget(self.ram_setting_slider)
        ram_hint = QLabel("Deja memoria libre para Windows. 4–6 GB suele ser un buen punto de partida.")
        ram_hint.setObjectName("muted")
        performance.layout().addWidget(ram_hint)
        java_row = QHBoxLayout()
        self.java_path_label = QLineEdit()
        self.java_path_label.setReadOnly(True)
        self.java_path_label.setPlaceholderText("Java automático · recomendado según versión")
        self.java_button = self.make_button("Elegir Java…", "outlineButton", self.choose_java)
        java_row.addWidget(self.java_path_label, 1)
        java_row.addWidget(self.java_button)
        performance.layout().addLayout(java_row)
        layout.addWidget(performance)

        display = self.card("Pantalla de Minecraft")
        self.display_combo = QComboBox()
        self.display_combo.addItems(["Pantalla completa", "Ventana"])
        self.display_combo.currentTextChanged.connect(self.save_settings)
        display.layout().addWidget(self.display_combo)
        layout.addWidget(display)

        location = self.card("Ubicación de Minecraft")
        self.game_dir_input = QLineEdit()
        self.game_dir_input.setReadOnly(True)
        location.layout().addWidget(self.game_dir_input)
        self.change_dir_btn = self.make_button("Cambiar ubicación…", "outlineButton", self.choose_game_dir)
        location.layout().addWidget(self.change_dir_btn)
        location_hint = QLabel("La ubicación se utilizará cuando implementemos el instalador y gestor de instancias.")
        location_hint.setObjectName("muted")
        location.layout().addWidget(location_hint)
        layout.addWidget(location)

        mods = self.card("Mods")
        self.open_mods_btn = self.make_button("Carpeta de mods", "outlineButton", self.open_mods_folder)
        mods.layout().addWidget(self.open_mods_btn)
        layout.addWidget(mods)

        files = self.card("Archivos del launcher")
        self.password_setup_btn = self.make_button("Configurar / cambiar clave de Mis archivos", "outlineButton", self.configure_password)
        files.layout().addWidget(self.password_setup_btn)
        layout.addWidget(files)
        layout.addStretch(1)
        scroll.setWidget(container)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)
        return page

    def card(self, title):
        frame = QFrame()
        frame.setObjectName("settingsCard")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(20, 14, 20, 16)
        layout.setSpacing(9)
        label = QLabel(title)
        label.setObjectName("cardTitle")
        layout.addWidget(label)
        return frame

    def set_page(self, index):
        self.pages.setCurrentIndex(index)
        self.page_heading.setText(["JUGAR", "MODPACKS", "EL VESTIDOR", "CONFIGURACIÓN"][index])
        for i, button in enumerate(self.nav_buttons):
            button.setChecked(i == index)

    def sync_controls(self):
        self.nick_input.setText(self.config.get("nickname", "Manesito"))
        self.ram_slider.setValue(int(self.config.get("ram_gb", 4)))
        self.ram_setting_slider.setValue(int(self.config.get("ram_gb", 4)))
        self.loader_combo.setCurrentText(self.config.get("loader", "Forge"))
        self.java_path_label.setText(self.config.get("java_path", ""))
        self.game_dir_input.setText(self.config.get("game_dir", ""))
        self.night_check.setChecked(bool(self.config.get("night_mode", True)))
        self.particles_check.setChecked(bool(self.config.get("particles", True)))
        self.display_combo.setCurrentText("Pantalla completa" if self.config.get("fullscreen", True) else "Ventana")
        self.alex_check.setChecked(self.config.get("skin_model") == "Alex")
        skin_file = self.config.get("skin_file", "")
        if skin_file and Path(skin_file).exists():
            self.skin_filename.setText(Path(skin_file).name)
            self.show_skin_file(skin_file)
        # Restaurar la capa equipada
        layer_file = self.config.get("layer_file", "")

        if layer_file and Path(layer_file).is_file():
            layer_name = Path(layer_file).name
            layer_index = -1

            for i in range(self.layer_list.count()):
                if self.layer_list.item(i).text() == layer_name:
                    layer_index = i
                    break

            if layer_index == -1:
                self.layer_list.insertItem(1, layer_name)
                layer_index = 1

            self.layer_list.setCurrentRow(layer_index)
        else:
            self.layer_list.setCurrentRow(0)
        self.ram_setting_label.setText(f"Memoria asignada: {self.ram_setting_slider.value()} GB")
        self.update_install_info()

    def update_install_info(self):
        loader = self.loader_combo.currentText()
        version = MINECRAFT_VERSION
        self.install_info.setText(f"MANESITO\n{version}\n{loader}")
        self.config["loader"] = loader
        self.config["version"] = MINECRAFT_VERSION
        save_config(self.config)

    def update_ram_from_settings(self, value):
        self.ram_setting_label.setText(f"Memoria asignada: {value} GB")
        self.ram_slider.setValue(value)
        self.config["ram_gb"] = value
        save_config(self.config)

    def save_settings(self, *_):
        self.config["night_mode"] = self.night_check.isChecked()
        self.config["particles"] = self.particles_check.isChecked()
        self.config["fullscreen"] = self.display_combo.currentText() == "Pantalla completa"
        self.config["java_path"] = self.java_path_label.text()
        self.config["game_dir"] = self.game_dir_input.text()
        self.config["nickname"] = self.nick_input.text().strip() or "Manesito"
        self.config["ram_gb"] = self.ram_setting_slider.value()
        save_config(self.config)
        self.apply_style()

    def apply_style(self):
        # Paleta basada en las capturas: verde casi negro, bordes verde apagado y acento coral.
        self.setStyleSheet("""
        QWidget { color: #e6e8dc; font-family: 'Consolas', 'Lucida Console', monospace; font-size: 14px; }
        #root, #mainArea { background: #0b110e; }
        #sidebar { background: #0d1a13; border-right: 1px solid #263b2e; }
        #logoMark { color: #e64d45; font-size: 42px; font-weight: bold; min-height: 55px; }
        #brand { color: #f1f0e5; font-size: 29px; font-weight: bold; letter-spacing: 3px; }
        #brandSub, #sideCaption, #edition, #fieldLabel, #welcome { color: #aab5a8; }
        #brandSub { font-size: 13px; letter-spacing: 2px; }
        #sideCaption { margin-top: 8px; font-size: 12px; }
        #navButton { text-align: left; border: 0; border-left: 3px solid transparent; padding: 11px 14px; background: transparent; color: #e7e8df; font-size: 17px; }
        #navButton:hover { background: #14281d; }
        #navButton:checked { background: #172d20; border-left: 3px solid #e34d45; color: #b8e6c5; }
        #tree { color: #e3c94e; font-size: 38px; min-height: 90px; }
        #installInfo { background: #101d15; border: 1px solid #294333; border-radius: 7px; padding: 9px; color: #b4bdb1; }
        #muted { color: #9aa69a; }
        #pageTitle { font-size: 23px; font-weight: bold; color: #f1f0e7; }
        #hero { border: 1px solid #263c2e; border-radius: 7px; background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #15291d, stop:0.55 #0d1a13, stop:1 #101710); }
        #welcome { font-size: 15px; letter-spacing: 2px; }
        #heroName { color: #f2f1e8; font-size: 42px; font-weight: bold; letter-spacing: 2px; }
        #heroVersion { color: #c4cbbd; font-size: 16px; letter-spacing: 2px; }
        #launchPanel, #settingsCard { background: #101d15; border: 1px solid #2a4032; border-radius: 8px; }
        #notice { color: #d9c28a; font-size: 13px; }
        #separator { color: #293d30; background: #293d30; max-height: 1px; }
        #fieldLabel { font-size: 12px; letter-spacing: 1px; }
        #ramValue { color: #c5d9c8; }
        QLineEdit, QComboBox, QListWidget { background: #0b140e; border: 1px solid #294233; border-radius: 4px; padding: 9px; color: #f0f0e8; selection-background-color: #254431; }
        QComboBox QAbstractItemView { background: #102017; selection-background-color: #254431; }
        QSlider::groove:horizontal { height: 6px; background: #263d2e; border-radius: 3px; }
        QSlider::sub-page:horizontal { background: #df5148; border-radius: 3px; }
        QSlider::handle:horizontal { background: #b9e4c2; width: 13px; margin: -5px 0; border-radius: 2px; }
        QPushButton { border-radius: 5px; padding: 10px 14px; }
        #outlineButton, #smallButton { background: #102017; border: 1px solid #2c4937; color: #e8e9df; }
        #outlineButton:hover, #smallButton:hover { background: #1b3525; border-color: #76a784; }
        #smallButton { padding: 8px 14px; }
        #playButton { background: #df4c43; border: 1px solid #f06a5f; color: white; font-size: 19px; font-weight: bold; min-height: 54px; }
        #playButton:hover { background: #ed5a50; }
        #statusBar { color: #aab5a8; padding: 7px 0; border-top: 1px solid #1c2d22; }
        #previewArea { background: #0b110e; border: 1px solid #203428; border-radius: 7px; }
        #skinPreview { color: #b9c5b8; border: 1px dashed #385642; border-radius: 8px; font-size: 20px; min-width: 220px; }
        #cardTitle { color: #f0f0e7; font-size: 18px; font-weight: bold; }
        QTabWidget::pane { border: 1px solid #2a4032; background: #0d1711; }
        QTabBar::tab { background: #0b140e; color: #aab5a8; padding: 9px 18px; }
        QTabBar::tab:selected { color: #bde4c6; border-bottom: 2px solid #df5148; background: #14271b; }
        QCheckBox { spacing: 8px; }
        QCheckBox::indicator { width: 17px; height: 17px; }
        QCheckBox::indicator:unchecked { border: 1px solid #55715c; background: #0b140e; }
        QCheckBox::indicator:checked { border: 1px solid #e15148; background: #df5148; }
        #dialogTitle { font-size: 19px; font-weight: bold; }
        """)


    def launch_placeholder(self):
        self.config["nickname"] = self.nick_input.text().strip() or "Manesito"
        self.config["ram_gb"] = self.ram_slider.value()
        self.config["version"] = MINECRAFT_VERSION
        self.config["loader"] = self.loader_combo.currentText()

        save_config(self.config)

        self.show_themed_message(
            QMessageBox.Information,
            "Motor de Minecraft pendiente",
            "La interfaz ya guarda tu nick, versión, loader y RAM.\n\n"
            "La instalación y el inicio real de Minecraft "
            "(Vanilla/Forge) se implementarán en la siguiente versión."
        )


    def github_latest_release(self):
        if not GITHUB_OWNER.strip():
            raise RuntimeError("Configura GITHUB_OWNER en main.py para habilitar las actualizaciones.")
        url = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
        request = urllib.request.Request(url, headers={"User-Agent": "Manesito-Client-Updater", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(request, timeout=12) as response:
            return json.loads(response.read().decode("utf-8"))

    @staticmethod
    def version_tuple(value):
        cleaned = str(value).strip().lstrip("vV")
        try:
            return tuple(int(part) for part in cleaned.split("."))
        except ValueError:
            return (0,)

    def check_for_updates(self):
        """Comprueba GitHub al iniciar y solo muestra el botón si hay una versión nueva."""
        self.update_button.hide()
        self.available_update = None
        self.update_status.setText(f"Manesito Client {APP_VERSION} · buscando actualizaciones...")
        try:
            release = self.github_latest_release()
            latest = release.get("tag_name", "").lstrip("vV")
            if not latest:
                raise RuntimeError("La publicación más reciente no tiene una etiqueta de versión (tag).")

            if self.version_tuple(latest) <= self.version_tuple(APP_VERSION):
                self.update_status.setText(f"Manesito Client {APP_VERSION} · estás actualizado")
                return

            asset = next((a for a in release.get("assets", []) if a.get("name") == UPDATE_ASSET_NAME), None)
            if not asset:
                raise RuntimeError(
                    f"GitHub detectó la versión {latest}, pero falta el archivo "
                    f"{UPDATE_ASSET_NAME} en los archivos adjuntos de esa publicación."
                )

            self.available_update = {
                "version": latest,
                "url": asset["browser_download_url"]
            }
            self.update_status.setText(
                f"¡Actualización disponible! Manesito Client {latest}"
            )
            self.update_button.setText(f"INSTALAR ACTUALIZACIÓN {latest}")
            self.update_button.show()
        except Exception as exc:
            self.update_status.setText("No se pudo comprobar GitHub; se volverá a intentar al abrir el launcher.")
            self.available_update = None
            self.update_button.hide()
            print(f"[Manesito Client] Error al comprobar actualizaciones: {exc}")

    def install_available_update(self):
        """Instala la actualización que ya fue detectada por el comprobador."""
        if not self.available_update:
            self.update_button.hide()
            return
        version = self.available_update["version"]
        url = self.available_update["url"]
        self.update_button.setEnabled(False)
        self.update_button.setText("DESCARGANDO...")
        self.update_status.setText(f"Descargando Manesito Client {version}...")
        QApplication.processEvents()
        try:
            self.download_and_apply_update(url, version)
        except Exception as exc:
            self.update_status.setText("No se pudo instalar la actualización.")
            self.show_themed_warning( "Actualizador", str(exc))
            self.update_button.setEnabled(True)
            self.update_button.setText(f"REINTENTAR ACTUALIZACIÓN {version}")

    def download_and_apply_update(self, download_url, latest):
        self.update_status.setText(f"Descargando Manesito Client {latest}...")
        QApplication.processEvents()
        request = urllib.request.Request(download_url, headers={"User-Agent": "Manesito-Client-Updater"})
        with urllib.request.urlopen(request, timeout=60) as response:
            archive_bytes = response.read()
        temp_root = Path(tempfile.mkdtemp(prefix="manesito_update_"))
        archive_path = temp_root / UPDATE_ASSET_NAME
        archive_path.write_bytes(archive_bytes)
        with zipfile.ZipFile(archive_path, "r") as archive:
            names = archive.namelist()
            if not any(name.endswith("main.py") for name in names) and not getattr(sys, "frozen", False):
                raise RuntimeError("El ZIP de actualización no parece contener el proyecto (no se encontró main.py).")
            for name in names:
                target = (temp_root / "extract" / name).resolve()
                if not str(target).startswith(str((temp_root / "extract").resolve()) + os.sep):
                    raise RuntimeError("El ZIP contiene una ruta no válida y se canceló la actualización.")
            archive.extractall(temp_root / "extract")
        extracted = temp_root / "extract"
        # Acepta ZIP con archivos en la raíz o dentro de una única carpeta contenedora.
        if not (extracted / "main.py").exists():
            candidates = [p for p in extracted.iterdir() if p.is_dir() and (p / "main.py").exists()]
            if len(candidates) == 1:
                extracted = candidates[0]
        install_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
        launch_file = Path(sys.executable).resolve()
        is_frozen = bool(getattr(sys, "frozen", False))
        ps1 = temp_root / "apply_update.ps1"
        ps1.write_text(
            "$ErrorActionPreference='Stop'\n"
            f"$pidToWait={os.getpid()}\n"
            f"$source='{str(extracted).replace(chr(39), chr(39)*2)}'\n"
            f"$destination='{str(install_dir).replace(chr(39), chr(39)*2)}'\n"
            f"$exe='{str(launch_file).replace(chr(39), chr(39)*2)}'\n"
            f"$isFrozen=${str(is_frozen).lower()}\n"
            "Start-Sleep -Seconds 2; Wait-Process -Id $pidToWait -ErrorAction SilentlyContinue;\n"
            "Get-ChildItem -LiteralPath $source -Force | ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $destination -Recurse -Force };\n"
            "if ($isFrozen) { Start-Process -FilePath $exe -WorkingDirectory $destination } else { Start-Process -FilePath $exe -ArgumentList 'main.py' -WorkingDirectory $destination };\n"
            "Start-Sleep -Seconds 2; Remove-Item -LiteralPath (Split-Path $source -Parent) -Recurse -Force -ErrorAction SilentlyContinue\n",
            encoding="utf-8"
        )
        self.show_themed_message( "Actualización lista", "La actualización se descargó. Manesito Client se cerrará, aplicará los archivos nuevos y volverá a abrirse.")
        import subprocess
        subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1)], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        QApplication.quit()

    def open_mods_folder(self):
        path = Path(self.config.get("game_dir", DEFAULTS["game_dir"])) / "mods"
        path.mkdir(parents=True, exist_ok=True)
        self.open_folder(path)

    def open_protected_files(self):
        saved = self.config.get("files_password")
        if not saved:
            dialog = PasswordDialog(self, setup=True)
            if dialog.exec() != QDialog.Accepted:
                return
            self.config["files_password"] = password_hash(dialog.password.text())
            save_config(self.config)
        else:
            dialog = PasswordDialog(self, setup=False)
            if dialog.exec() != QDialog.Accepted:
                return
            if not verify_password(dialog.password.text(), saved):
                self.show_themed_warning( "Acceso denegado", "La contraseña no es correcta.")
                return
        self.open_folder(FILES_DIR)

    def configure_password(self):
        dialog = PasswordDialog(self, setup=True)

        if dialog.exec() == QDialog.Accepted:
            self.config["files_password"] = password_hash(
                dialog.password.text()
            )
            save_config(self.config)

            self.show_themed_message(
                QMessageBox.Information,
                "Clave actualizada",
                "La clave de Mis archivos se guardó correctamente."
            )

    def open_folder(self, path):
        try:
            if sys.platform == "win32":
                os.startfile(str(path))
            elif sys.platform == "darwin":
                os.system(f'open "{path}"')
            else:
                os.system(f'xdg-open "{path}"')
        except Exception as exc:
            self.show_themed_warning( "No se pudo abrir la carpeta", str(exc))

    def choose_java(self):
        path, _ = QFileDialog.getOpenFileName(self, "Seleccionar Java", "", "Java (javaw.exe java.exe);;Todos los archivos (*)")
        if path:
            self.java_path_label.setText(path)
            self.config["java_path"] = path
            save_config(self.config)

    def choose_game_dir(self):
        path = QFileDialog.getExistingDirectory(self, "Elegir ubicación de Minecraft", self.game_dir_input.text())
        if path:
            self.game_dir_input.setText(path)
            self.config["game_dir"] = path
            save_config(self.config)

    def import_skin(self):
        path, _ = QFileDialog.getOpenFileName(self, "Importar skin", "", "Imágenes PNG (*.png)")
        if not path:
            return
        try:
            pixmap = QPixmap(path)
            if pixmap.isNull():
                raise ValueError("No se pudo leer la imagen.")
            if pixmap.size().width() != 64 or pixmap.size().height() not in (64, 32):
                self.show_themed_warning( "Formato no compatible", "La skin debe ser PNG de 64×64 o 64×32 píxeles.")
                return
            destination = SKINS_DIR / Path(path).name
            if Path(path).resolve() != destination.resolve():
                shutil.copy2(path, destination)
            self.config["skin_file"] = str(destination)
            save_config(self.config)
            self.skin_filename.setText(destination.name)
            self.show_skin_file(str(destination))
            self.show_themed_message( "Skin importada", "La imagen se guardó en la biblioteca local de skins.")
        except Exception as exc:
            self.show_themed_warning( "No se pudo importar", str(exc))

    def show_skin_file(self, path):
        pixmap = QPixmap(path)
        if not pixmap.isNull():
            self.skin_preview.setPixmap(pixmap.scaled(QSize(180, 180), Qt.KeepAspectRatio, Qt.FastTransformation))

    def update_skin_model(self):
        self.config["skin_model"] = "Alex" if self.alex_check.isChecked() else "Steve"
        save_config(self.config)

    def set_steve(self):
        self.alex_check.setChecked(False)
        self.config["skin_model"] = "Steve"
        save_config(self.config)

    def apply_skin(self):
        skin = self.config.get("skin_file")

        if not skin or not Path(skin).exists():
            self.show_themed_message(
                QMessageBox.Warning,
                "Sin skin",
                "Primero importa una skin PNG."
            )
            return

        self.show_themed_message(
            QMessageBox.Information,
            "Skin guardada",
            "La skin está guardada localmente. "
            "Su integración en el perfil del juego "
            "se conectará al motor de Minecraft."
        )


    def apply_layer(self):
        selected = self.layer_list.currentItem()

        if not selected or selected.text() == "Sin capa":
            self.config["layer_file"] = ""
            save_config(self.config)

            self.show_themed_message(
                QMessageBox.Information,
                "Capa",
                "Se seleccionó «Sin capa»."
            )
            return

        if selected.text() == "Importar capa local…":
            path, _ = QFileDialog.getOpenFileName(
                self,
                "Importar capa",
                "",
                "Imágenes PNG (*.png)"
            )

            if path:
                destination = LAYERS_DIR / Path(path).name
                shutil.copy2(path, destination)

                self.config["layer_file"] = str(destination)
                save_config(self.config)

                self.layer_list.insertItem(1, destination.name)
                self.layer_list.setCurrentRow(1)

                self.show_themed_message(
                    QMessageBox.Information,
                    "Capa importada",
                    "La capa se guardó localmente. "
                    "Su integración en el juego se añadirá con el motor."
                )
            return

        self.config["layer_file"] = selected.text()
        save_config(self.config)

        self.show_themed_message(
            QMessageBox.Information,
            "Capa seleccionada",
            "La selección se guardó localmente."
        )


    def rotate_preview(self):
        self.global_status.setText("Control de rotación preparado; la vista 3D se integrará en una siguiente etapa.")

    def center_preview(self):
        self.global_status.setText("Vista previa centrada.")

def main():
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
        "ManesitoStudio.ManesitoClient"
    )

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)

    icon_path = Path(__file__).parent / "assets" / "manesito_client.ico"
    app.setWindowIcon(QIcon(str(icon_path)))

    window = ManesitoWindow()
    window.setWindowIcon(QIcon(str(icon_path)))
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
