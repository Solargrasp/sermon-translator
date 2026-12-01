# PyInstaller spec — builds "Sermon Translator.app" (macOS) or "SermonTranslator/" (Windows).
# Run from the repository root:  pyinstaller packaging/sermon_translator.spec --noconfirm
# Whisper models are NOT bundled; they download on first run (~1.5 GB) into the user's cache.
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = Path(SPECPATH).parent
IS_MAC = sys.platform == "darwin"
sys.path.insert(0, str(ROOT / "packaging"))
from version import version as _version  # noqa: E402

VERSION = _version()

datas = [(str(ROOT / "sermon_translator" / "web"), "sermon_translator/web")]
# whisper.cpp server with Vulkan (graphics-card speech recognition), built by build_whispercpp.ps1
_wcpp = ROOT / "packaging" / "whispercpp" / ("macos" if IS_MAC else "windows" if sys.platform == "win32" else "linux")
if (_wcpp / ("whisper-server.exe" if sys.platform == "win32" else "whisper-server")).exists():
    datas.append((str(_wcpp), "whispercpp"))
binaries = []
hiddenimports = (
    collect_submodules("uvicorn")
    + collect_submodules("sermon_translator")
    + ["webrtcvad", "keyring.backends.macOS", "keyring.backends.Windows"]
)

packages = ["webview", "av", "qrcode", "anthropic", "openai", "tiktoken", "huggingface_hub"]
if IS_MAC:
    packages += ["mlx", "mlx_whisper"]
else:
    packages += ["faster_whisper", "ctranslate2", "tokenizers"]
    # Optional CUDA runtime (pip install .[cuda]) so NVIDIA GPUs work out of the box.
    for pkg in ("nvidia.cublas", "nvidia.cudnn", "nvidia.cuda_runtime"):
        try:
            __import__(pkg)
            packages.append(pkg)
        except ImportError:
            pass

for pkg in packages:
    try:
        d, b, h = collect_all(pkg)
    except Exception:
        continue
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "matplotlib", "torch", "tensorflow"],
    noarchive=False,
)
pyz = PYZ(a.pure)

icon = None
if IS_MAC and (ROOT / "packaging" / "icon.icns").exists():
    icon = str(ROOT / "packaging" / "icon.icns")
elif not IS_MAC and (ROOT / "packaging" / "icon.ico").exists():
    icon = str(ROOT / "packaging" / "icon.ico")

# Windows: version details on the .exe (right-click -> Properties -> Details, Task Manager name).
version_file = None
if sys.platform == "win32":
    try:
        from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct,
                                                         StringTable, VarFileInfo, VarStruct, VSVersionInfo)

        nums = tuple(int(x) for x in VERSION.split(".")[:3]) + (0,)
        info = VSVersionInfo(
            ffi=FixedFileInfo(filevers=nums, prodvers=nums),
            kids=[StringFileInfo([StringTable("040904B0", [
                      StringStruct("CompanyName", "Sermon Translator"),
                      StringStruct("FileDescription", "Sermon Translator"),
                      StringStruct("ProductName", "Sermon Translator"),
                      StringStruct("FileVersion", VERSION),
                      StringStruct("ProductVersion", VERSION),
                      StringStruct("OriginalFilename", "SermonTranslator.exe")])]),
                  VarFileInfo([VarStruct("Translation", [1033, 1200])])])
        version_file = str(Path(workpath) / "version_info.txt")
        Path(version_file).parent.mkdir(parents=True, exist_ok=True)
        Path(version_file).write_text(str(info), encoding="utf-8")
    except Exception as e:  # cosmetic only: never fail the build over it
        print("WARNING: no version details on the .exe:", e)
        version_file = None

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="SermonTranslator",
    console=False,
    icon=icon,
    version=version_file,
)
coll = COLLECT(exe, a.binaries, a.datas, name="SermonTranslator")

if IS_MAC:
    app = BUNDLE(
        coll,
        name="Sermon Translator.app",
        icon=icon,
        bundle_identifier="org.sermontranslator.app",
        info_plist={
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSMicrophoneUsageDescription":
                "Sermon Translator listens to the sermon audio to translate it live.",
            "NSLocalNetworkUsageDescription":
                "Lets phones on the same Wi-Fi open the live translation page.",
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "13.3",
        },
    )
