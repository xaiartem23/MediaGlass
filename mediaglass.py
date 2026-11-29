import ctypes
import os
import re
import sys
import urllib.request
from PyQt6.QtCore import Qt, QSettings, QThread, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)
import yt_dlp


def enable_windows_blur(hwnd):
    if sys.platform != "win32":
        return
    try:
        class ACCENTPOLICY(ctypes.Structure):
            _fields_ = [
                ("AccentState", ctypes.c_int),
                ("AccentFlags", ctypes.c_int),
                ("GradientColor", ctypes.c_uint),
                ("AnimationId", ctypes.c_int),
            ]

        class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
            _fields_ = [
                ("Attribute", ctypes.c_int),
                ("Data", ctypes.POINTER(ACCENTPOLICY)),
                ("SizeOfData", ctypes.c_size_t),
            ]

        accent = ACCENTPOLICY()
        accent.AccentState = 3
        accent.GradientColor = 0xAA18181B
        data = WINDOWCOMPOSITIONATTRIBDATA()
        data.Attribute = 19
        data.Data = ctypes.pointer(accent)
        data.SizeOfData = ctypes.sizeof(accent)
        ctypes.windll.user32.SetWindowCompositionAttribute(
            int(hwnd), ctypes.byref(data)
        )
    except Exception:
        pass


class SmartLineEdit(QLineEdit):
    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if not self.text().strip():
            clip = QApplication.clipboard().text().strip()
            if clip.startswith(("http://", "https://")):
                self.setText(clip)
                self.selectAll()


class DownloadWorker(QThread):
    progress_signal = pyqtSignal(int, str)
    finished_signal = pyqtSignal(bool, str)

    def __init__(self, url, quality_key, folder):
        super().__init__()
        self.url = url.replace("vkvideo.ru", "vk.com")
        self.quality_key = quality_key
        self.folder = folder
        self._is_cancelled = False

    def cancel(self):
        self._is_cancelled = True

    def format_bytes(self, size):
        if not size:
            return "?"
        for unit in ["Б", "КБ", "МБ", "ГБ"]:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} ТБ"

    def progress_hook(self, d):
        if self._is_cancelled:
            raise Exception("Загрузка отменена")

        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes", 0)
            speed = d.get("speed")
            eta = d.get("eta")

            info = d.get("info_dict", {})
            height = info.get("height")
            abr = info.get("abr")
            if height:
                if height >= 2160:
                    qual_str = "4K (2160p)"
                elif height >= 1440:
                    qual_str = "2K (1440p)"
                else:
                    qual_str = f"{height}p"
            elif abr:
                qual_str = f"{int(abr)} кбит/с"
            else:
                qual_str = ""

            size_str = f"{self.format_bytes(downloaded)}/{self.format_bytes(total)}"

            parts = []
            if qual_str:
                parts.append(qual_str)
            parts.append(size_str)

            if speed:
                parts.append(f"{self.format_bytes(speed)}/с")

            if eta is not None:
                mins, secs = divmod(int(eta), 60)
                parts.append(f"{mins}м {secs}с" if mins > 0 else f"{secs}с")

            extra_str = " | " + " | ".join(parts)

            if total and total > 0:
                percent = int(downloaded / total * 100)
                self.progress_signal.emit(percent, extra_str)

        elif d["status"] == "finished":
            total = d.get("total_bytes") or d.get("downloaded_bytes")
            size_done = self.format_bytes(total)
            self.progress_signal.emit(100, f" | {size_done} | Обработка...")
    def run(self):
        tags = {
            "best": "[Max]",
            "1080": "[1080p]",
            "720": "[720p]",
            "480": "[480p]",
            "360": "[360p]",
            "240": "[240p]",
            "audio": "[MP3]",
        }
        tag = tags.get(self.quality_key, "")
        output_template = os.path.join(self.folder, f"%(title)s {tag}.%(ext)s")

        bundle_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        os.environ["PATH"] = bundle_dir + os.pathsep + os.environ.get("PATH", "")
        ffmpeg_path = os.path.join(bundle_dir, "ffmpeg.exe")
        has_ffmpeg = os.path.exists(ffmpeg_path)

        # Для 720p и ниже берём единый готовый поток со звуком, чтобы не ловить 503 на втором запросе
        if self.quality_key == "audio":
            fmt = "bestaudio/best"
        elif self.quality_key == "best":
            fmt = "bestvideo[vcodec^=vp9]+bestaudio/bestvideo+bestaudio/best" if has_ffmpeg else "b/best"
        elif self.quality_key == "1080":
            fmt = (
                "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/"
                "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best"
            ) if has_ffmpeg else "b[height<=1080]/b/best"
        else:
            h = self.quality_key
            fmt = (
                f"best[height<={h}][acodec!=none][vcodec!=none]/"
                f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best"
            ) if has_ffmpeg else f"b[height<={h}]/b/best"

        ydl_opts = {
            "format": fmt,
            "outtmpl": output_template,
            "progress_hooks": [self.progress_hook],
            "overwrites": False,
            "noplaylist": True,
            "nocheckcertificate": True,
            "source_address": "0.0.0.0",
            "socket_timeout": 12,
            "retries": 3,
            "fragment_retries": 3,
            "sleep_interval_requests": 1,
            "quiet": True,
            "no_warnings": True,
        }

        if has_ffmpeg:
            ydl_opts["ffmpeg_location"] = ffmpeg_path
            ydl_opts["merge_output_format"] = "mp4"
            if self.quality_key == "audio":
                ydl_opts["postprocessors"] = [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }]
            else:
                # Гарантируем звук AAC, который играет в стандартном плеере Windows
                ydl_opts["postprocessor_args"] = {"merger": ["-c:v", "copy", "-c:a", "aac"]}

        sys_proxies = urllib.request.getproxies()
        if sys_proxies.get("http") or sys_proxies.get("https"):
            ydl_opts["proxy"] = sys_proxies.get("https") or sys_proxies.get("http")

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)
                expected_file = ydl.prepare_filename(info)
                base_name, _ = os.path.splitext(expected_file)
                if self.quality_key == "audio":
                    expected_file = base_name + ".mp3"
                elif has_ffmpeg:
                    expected_file = base_name + ".mp4"

                if os.path.exists(expected_file):
                    self.finished_signal.emit(True, "Этот файл уже был скачан в папку")
                    return

                # До 3 попыток получить рабочий сервер YouTube при ошибке 503
                for attempt in range(1, 4):
                    if self._is_cancelled:
                        raise Exception("Загрузка отменена")
                    try:
                        ydl.download([self.url])
                        break
                    except Exception as dl_err:
                        if "503" in str(dl_err) and attempt < 3:
                            self.progress_signal.emit(0, f" | Сервер занят (503), попытка {attempt + 1}/3...")
                            continue
                        raise dl_err

            self.finished_signal.emit(True, "Готово! Файл сохранён в папку")
        except Exception as e:
            clean_err = re.sub(r"\x1b\[[0-9;]*m", "", str(e))
            lines = clean_err.splitlines()
            first_line = lines[0] if lines else "Ошибка загрузки"
            err_msg = first_line[:65] + ("..." if len(first_line) > 65 else "")
            self.finished_signal.emit(False, err_msg)
DARK_THEME = """
#GlassContainer {
    background-color: rgba(24, 24, 28, 220);
    border: 1px solid rgba(255, 255, 255, 45);
    border-radius: 24px;
}
#TitleBadge {
    color: #FFFFFF;
    font-family: 'Segoe UI Variable', 'Segoe UI';
    font-size: 12px;
    font-weight: 600;
    background-color: rgba(255, 255, 255, 20);
    border: 1px solid rgba(255, 255, 255, 45);
    border-radius: 12px;
    padding: 4px 12px;
}
#WinBtn, #CloseBtn {
    background-color: rgba(255, 255, 255, 20);
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 45);
    border-radius: 14px;
    font-size: 11px;
}
#WinBtn:hover { background-color: rgba(255, 255, 255, 45); }
#CloseBtn:hover {
    background-color: rgba(239, 68, 68, 180);
    border-color: rgba(239, 68, 68, 220);
}
#HeroTitle {
    color: #FFFFFF;
    font-family: 'Segoe UI Variable', 'Segoe UI';
    font-size: 22px;
    font-weight: 600;
}
#SubTitle, #FolderText, #StatusText {
    color: rgba(255, 255, 255, 145);
    font-family: 'Segoe UI';
    font-size: 12px;
}
#InputCapsule {
    background-color: rgba(255, 255, 255, 20);
    border: 1px solid rgba(255, 255, 255, 45);
    border-radius: 22px;
}
#UrlInput {
    background: transparent;
    border: none;
    color: #FFFFFF;
    font-size: 13px;
    padding: 4px;
}
#PillBtn {
    background-color: rgba(255, 255, 255, 45);
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 45);
    border-radius: 15px;
    padding: 6px 14px;
    font-size: 12px;
}
#PillBtn:hover { background-color: rgba(255, 255, 255, 65); }
QComboBox#QualityCombo {
    background-color: rgba(255, 255, 255, 25);
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 55);
    border-radius: 14px;
    padding: 8px 14px;
    font-size: 13px;
    font-weight: 600;
}
QComboBox#QualityCombo:hover { background-color: rgba(255, 255, 255, 40); }
QComboBox#QualityCombo:disabled {
    color: rgba(255, 255, 255, 80);
    background-color: rgba(255, 255, 255, 10);
}
QComboBox#QualityCombo::drop-down { border: none; width: 28px; }
QComboBox#QualityCombo::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #FFFFFF;
    margin-right: 10px;
}
QComboBox#QualityCombo QAbstractItemView {
    background-color: #1E1E24;
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 60);
    border-radius: 14px;
    padding: 6px;
    outline: 0;
}
QComboBox#QualityCombo QAbstractItemView::item {
    padding: 7px 12px;
    border-radius: 9px;
    margin: 2px 0px;
}
QComboBox#QualityCombo QAbstractItemView::item:selected {
    background-color: rgba(59, 130, 246, 180);
    color: #FFFFFF;
}
QPushButton#MusicToggleBtn {
    background-color: rgba(255, 255, 255, 25);
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 55);
    border-radius: 14px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#MusicToggleBtn:hover { background-color: rgba(255, 255, 255, 40); }
QPushButton#MusicToggleBtn:checked {
    background-color: #FFFFFF;
    color: #111113;
    border: 1px solid #FFFFFF;
}
#GhostBtn {
    background: transparent;
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 45);
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
}
#GhostBtn:hover { background-color: rgba(255, 255, 255, 20); }
#PrimaryGlassBtn {
    background-color: #FFFFFF;
    color: #111113;
    border-radius: 22px;
    font-size: 14px;
    font-weight: 600;
}
#CancelGlassBtn {
    background-color: rgba(239, 68, 68, 200);
    color: #FFFFFF;
    border-radius: 22px;
    font-size: 14px;
    font-weight: 600;
}
#GlassProgress {
    background-color: rgba(255, 255, 255, 20);
    border-radius: 3px;
    border: none;
}
#GlassProgress::chunk { background-color: #10A37F; border-radius: 3px; }
"""

LIGHT_THEME = """
#GlassContainer {
    background-color: rgba(245, 245, 248, 235);
    border: 1px solid rgba(0, 0, 0, 35);
    border-radius: 24px;
}
#TitleBadge {
    color: #111113;
    font-size: 12px;
    font-weight: 600;
    background-color: rgba(0, 0, 0, 12);
    border: 1px solid rgba(0, 0, 0, 35);
    border-radius: 12px;
    padding: 4px 12px;
}
#WinBtn, #CloseBtn {
    background-color: rgba(0, 0, 0, 12);
    color: #111113;
    border: 1px solid rgba(0, 0, 0, 35);
    border-radius: 14px;
    font-size: 11px;
}
#WinBtn:hover { background-color: rgba(0, 0, 0, 32); }
#CloseBtn:hover {
    background-color: rgba(239, 68, 68, 180);
    color: #FFFFFF;
}
#HeroTitle { color: #111113; font-size: 22px; font-weight: 600; }
#SubTitle, #FolderText, #StatusText { color: rgba(0, 0, 0, 155); font-size: 12px; }
#InputCapsule {
    background-color: rgba(0, 0, 0, 12);
    border: 1px solid rgba(0, 0, 0, 35);
    border-radius: 22px;
}
#UrlInput { background: transparent; border: none; color: #111113; font-size: 13px; padding: 4px; }
#PillBtn {
    background-color: rgba(0, 0, 0, 32);
    color: #111113;
    border: 1px solid rgba(0, 0, 0, 35);
    border-radius: 15px;
    padding: 6px 14px;
    font-size: 12px;
}
QComboBox#QualityCombo {
    background-color: rgba(0, 0, 0, 15);
    color: #111113;
    border: 1px solid rgba(0, 0, 0, 40);
    border-radius: 14px;
    padding: 8px 14px;
    font-size: 13px;
    font-weight: 600;
}
QComboBox#QualityCombo:disabled {
    color: rgba(0, 0, 0, 80);
    background-color: rgba(0, 0, 0, 6);
}
QComboBox#QualityCombo::drop-down { border: none; width: 28px; }
QComboBox#QualityCombo::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #111113;
    margin-right: 10px;
}
QComboBox#QualityCombo QAbstractItemView {
    background-color: #FFFFFF;
    color: #111113;
    border: 1px solid rgba(0, 0, 0, 40);
    border-radius: 14px;
    padding: 6px;
    outline: 0;
}
QComboBox#QualityCombo QAbstractItemView::item {
    padding: 7px 12px;
    border-radius: 9px;
    margin: 2px 0px;
}
QComboBox#QualityCombo QAbstractItemView::item:selected {
    background-color: rgba(59, 130, 246, 200);
    color: #FFFFFF;
}
QPushButton#MusicToggleBtn {
    background-color: rgba(0, 0, 0, 15);
    color: #111113;
    border: 1px solid rgba(0, 0, 0, 40);
    border-radius: 14px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#MusicToggleBtn:checked {
    background-color: #111113;
    color: #FFFFFF;
    border: 1px solid #111113;
}
#GhostBtn {
    background: transparent;
    color: #111113;
    border: 1px solid rgba(0, 0, 0, 35);
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
}
#PrimaryGlassBtn {
    background-color: #111113;
    color: #FFFFFF;
    border-radius: 22px;
    font-size: 14px;
    font-weight: 600;
}
#CancelGlassBtn {
    background-color: rgba(239, 68, 68, 210);
    color: #FFFFFF;
    border-radius: 22px;
    font-size: 14px;
    font-weight: 600;
}
#GlassProgress { background-color: rgba(0, 0, 0, 12); border-radius: 3px; border: none; }
#GlassProgress::chunk { background-color: #10A37F; border-radius: 3px; }
"""

class LiquidGlassDownloader(QWidget):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("MediaGlass", "Downloader")
        default_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        self.save_folder = self.settings.value("save_folder", default_dir)
        self.is_dark = self.settings.value("is_dark", True, type=bool)
        self.saved_quality = self.settings.value("video_quality", "best")
        self.is_music_mode = self.settings.value("is_music_mode", False, type=bool)
        self.drag_pos = None
        self.worker = None
        self.init_ui()

    def init_ui(self):
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(560, 425)

        bundle_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        icon_path = os.path.join(bundle_dir, "icon.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.glass_frame = QFrame(self)
        self.glass_frame.setObjectName("GlassContainer")
        self.glass_frame.setGeometry(0, 0, 560, 425)

        main_layout = QVBoxLayout(self.glass_frame)
        main_layout.setContentsMargins(24, 18, 24, 22)
        main_layout.setSpacing(14)

        top_bar = QHBoxLayout()
        title_badge = QLabel("Media Glass")
        title_badge.setObjectName("TitleBadge")
        top_bar.addWidget(title_badge)
        top_bar.addStretch()

        self.theme_btn = QPushButton("Тема")
        self.theme_btn.setObjectName("WinBtn")
        self.theme_btn.setFixedSize(48, 28)
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self.toggle_theme)

        min_btn = QPushButton("—")
        min_btn.setObjectName("WinBtn")
        min_btn.setFixedSize(28, 28)
        min_btn.clicked.connect(self.showMinimized)

        close_btn = QPushButton("✕")
        close_btn.setObjectName("CloseBtn")
        close_btn.setFixedSize(28, 28)
        close_btn.clicked.connect(self.close)

        top_bar.addWidget(self.theme_btn)
        top_bar.addWidget(min_btn)
        top_bar.addWidget(close_btn)
        main_layout.addLayout(top_bar)

        hero_label = QLabel("Что скачаем сегодня?")
        hero_label.setObjectName("HeroTitle")
        hero_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(hero_label)

        sub_label = QLabel("YouTube | VK | TikTok | SoundCloud")
        sub_label.setObjectName("SubTitle")
        sub_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(sub_label)

        input_capsule = QFrame()
        input_capsule.setObjectName("InputCapsule")
        capsule_layout = QHBoxLayout(input_capsule)
        capsule_layout.setContentsMargins(14, 6, 8, 6)
        capsule_layout.setSpacing(8)

        self.url_input = SmartLineEdit()
        self.url_input.setPlaceholderText("Вставьте ссылку и нажмите Enter...")
        self.url_input.setObjectName("UrlInput")
        self.url_input.returnPressed.connect(self.handle_main_button)
        capsule_layout.addWidget(self.url_input)

        paste_btn = QPushButton("Вставить")
        paste_btn.setObjectName("PillBtn")
        paste_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        paste_btn.clicked.connect(self.paste_clipboard)
        capsule_layout.addWidget(paste_btn)
        main_layout.addWidget(input_capsule)

        # Одна строка с двумя кнопками: слева выбор качества, справа режим музыки
        controls_row = QHBoxLayout()
        controls_row.setSpacing(10)

        self.quality_combo = QComboBox()
        self.quality_combo.setObjectName("QualityCombo")
        self.quality_combo.setCursor(Qt.CursorShape.PointingHandCursor)

        quality_options = [
            ("Качество: Максимум", "best"),
            ("Качество: 1080p", "1080"),
            ("Качество: 720p", "720"),
            ("Качество: 480p", "480"),
            ("Качество: 360p", "360"),
            ("Качество: 240p", "240"),
        ]
        for label, key in quality_options:
            self.quality_combo.addItem(label, key)

        saved_idx = self.quality_combo.findData(self.saved_quality)
        if saved_idx >= 0:
            self.quality_combo.setCurrentIndex(saved_idx)

        self.quality_combo.currentIndexChanged.connect(self.save_quality_choice)
        controls_row.addWidget(self.quality_combo, 1)

        self.music_btn = QPushButton("Только музыка (MP3)")
        self.music_btn.setObjectName("MusicToggleBtn")
        self.music_btn.setCheckable(True)
        self.music_btn.setChecked(self.is_music_mode)
        self.music_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.music_btn.toggled.connect(self.toggle_music_mode)
        controls_row.addWidget(self.music_btn, 1)

        self.quality_combo.setEnabled(not self.is_music_mode)
        main_layout.addLayout(controls_row)

        folder_box = QHBoxLayout()
        folder_name = os.path.basename(self.save_folder) or self.save_folder
        self.folder_label = QLabel(f"Папка: {folder_name}")
        self.folder_label.setObjectName("FolderText")
        folder_box.addWidget(self.folder_label)
        folder_box.addStretch()

        open_dir_btn = QPushButton("Открыть")
        open_dir_btn.setObjectName("GhostBtn")
        open_dir_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        open_dir_btn.clicked.connect(self.open_folder)
        folder_box.addWidget(open_dir_btn)

        change_dir_btn = QPushButton("Изменить")
        change_dir_btn.setObjectName("GhostBtn")
        change_dir_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        change_dir_btn.clicked.connect(self.choose_folder)
        folder_box.addWidget(change_dir_btn)
        main_layout.addLayout(folder_box)

        self.download_btn = QPushButton("Скачать файл")
        self.download_btn.setObjectName("PrimaryGlassBtn")
        self.download_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.download_btn.setFixedHeight(44)
        self.download_btn.clicked.connect(self.handle_main_button)
        main_layout.addWidget(self.download_btn)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("GlassProgress")
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setValue(0)
        main_layout.addWidget(self.progress_bar)

        self.status_label = QLabel("Готов к работе")
        self.status_label.setObjectName("StatusText")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(self.status_label)

        self.apply_styles()
        enable_windows_blur(self.winId())

    def save_quality_choice(self):
        self.settings.setValue("video_quality", self.quality_combo.currentData())

    def toggle_music_mode(self, checked):
        self.is_music_mode = checked
        self.settings.setValue("is_music_mode", checked)
        self.quality_combo.setEnabled(not checked)

    def toggle_theme(self):
        self.is_dark = not self.is_dark
        self.settings.setValue("is_dark", self.is_dark)
        self.apply_styles()

    def apply_styles(self):
        self.setStyleSheet(DARK_THEME if self.is_dark else LIGHT_THEME)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton and self.drag_pos is not None:
            self.move(event.globalPosition().toPoint() - self.drag_pos)

    def paste_clipboard(self):
        text = QApplication.clipboard().text()
        if text:
            self.url_input.setText(text.strip())

    def open_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.save_folder))

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Выберите папку")
        if folder:
            self.save_folder = folder
            self.settings.setValue("save_folder", folder)
            folder_name = os.path.basename(folder) or folder
            self.folder_label.setText(f"Папка: {folder_name}")

    def handle_main_button(self):
        if self.worker is not None and self.worker.isRunning():
            self.worker.cancel()
            self.worker.progress_signal.disconnect()
            self.worker.finished_signal.disconnect()
            self.worker = None

            self.download_btn.setObjectName("PrimaryGlassBtn")
            self.download_btn.setText("Скачать файл")
            self.apply_styles()
            self.progress_bar.setValue(0)
            self.status_label.setText("Загрузка отменена")
            return
        self.start_download()

    def start_download(self):
        url = self.url_input.text().strip()
        if not url:
            self.status_label.setText("Сначала вставьте ссылку")
            return

        quality_key = "audio" if self.music_btn.isChecked() else self.quality_combo.currentData()
        self.download_btn.setObjectName("CancelGlassBtn")
        self.download_btn.setText("Отменить загрузку")
        self.apply_styles()

        self.progress_bar.setValue(0)
        self.status_label.setText("Получаем поток с сайта...")

        self.worker = DownloadWorker(url, quality_key, self.save_folder)
        self.worker.progress_signal.connect(self.update_progress)
        self.worker.finished_signal.connect(self.on_finished)
        self.worker.finished.connect(self.cleanup_worker)
        self.worker.start()

    def cleanup_worker(self):
        if self.worker:
            self.worker.deleteLater()
            self.worker = None

    def update_progress(self, percent, extra_str):
        self.progress_bar.setValue(percent)
        self.status_label.setText(f"Скачивание: {percent}%{extra_str}")

    def on_finished(self, success, message):
        self.download_btn.setObjectName("PrimaryGlassBtn")
        self.download_btn.setText("Скачать файл")
        self.apply_styles()
        if success:
            self.progress_bar.setValue(100)
        self.status_label.setText(message)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = LiquidGlassDownloader()
    window.show()
    sys.exit(app.exec())
