import sys
import webbrowser
import math
import struct
import wave
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal, QSettings, QStandardPaths, QUrl
from PySide6.QtGui import QFont, QColor
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPushButton, QVBoxLayout, QWidget, QListWidget, QListWidgetItem,
    QColorDialog, QFileDialog, QSlider, QCheckBox
)
from PIL import Image, ImageFilter, ImageEnhance

from .providers import fetch_anilist, fetch_kitsu, fetch_mal, ProviderError
from .wheel import WheelWidget


THEMES = {
    "Windows XP Luna": {"window":"#d4d0c8","panel":"#ece9d8","text":"#17243a","muted":"#53627a","control":"#ffffff","border":"#7f9db9","button":"#e4e9f2","button_hover":"#d5e5f7","accent":"#316ac5"},
    "XP Royale Noir": {"window":"#20232c","panel":"#303541","text":"#f0f2f7","muted":"#b2bacb","control":"#252a35","border":"#59677f","button":"#3c4659","button_hover":"#4c5c78","accent":"#4d91e8"},
    "Modern Dark": {"window":"#10111f","panel":"#191b2e","text":"#eef0ff","muted":"#a7aac5","control":"#20233a","border":"#363a5c","button":"#292c49","button_hover":"#393d66","accent":"#7654e8"},
    "Aero": {"window":"#b9d6e8","panel":"#e8f4fa","text":"#18344a","muted":"#52718a","control":"#f7fcff","border":"#78a9c7","button":"#d8edf8","button_hover":"#c5e3f4","accent":"#2584c7"},
    "Windows 95": {"window":"#c0c0c0","panel":"#d4d0c8","text":"#111111","muted":"#404040","control":"#ffffff","border":"#404040","button":"#c0c0c0","button_hover":"#dedede","accent":"#000080"},
    "Cherry Blossom": {"window":"#fff0f6","panel":"#fff8fb","text":"#49243a","muted":"#875b75","control":"#ffffff","border":"#e7a9c8","button":"#ffe0ed","button_hover":"#ffc9df","accent":"#d84b91"},
    "Sakura Night": {"window":"#171321","panel":"#251b30","text":"#fff1fa","muted":"#c5a9c5","control":"#30243b","border":"#68466b","button":"#3b2b48","button_hover":"#52385f","accent":"#e879b9"},
    "Mint": {"window":"#e9f7f0","panel":"#f6fff9","text":"#173b30","muted":"#587c6d","control":"#ffffff","border":"#91c7ae","button":"#d8f1e4","button_hover":"#c4e9d5","accent":"#26966a"},
    "Cyberpunk": {"window":"#101020","panel":"#1a1a31","text":"#f5f4ff","muted":"#b4b1d5","control":"#22223d","border":"#514a83","button":"#292747","button_hover":"#39345f","accent":"#ff3e9d"},
}


def make_style(theme_name, custom_accent="", corner_style="Rounded", gradient_colors=None):
    t = THEMES.get(theme_name, THEMES["Windows XP Luna"]).copy()
    if custom_accent:
        t["accent"] = custom_accent
    radius = {"Square": "0px", "Slightly rounded": "4px", "Rounded": "9px", "Pill": "18px"}.get(corner_style, "9px")
    panel_radius = "0px" if corner_style == "Square" else radius
    if theme_name == "Custom Gradient":
        colors = gradient_colors or ["#172554", "#6d28d9", "#db2777"]
        colors = (colors + ["#db2777"] * 3)[:3]
        window_background = f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {colors[0]}, stop:0.52 {colors[1]}, stop:1 {colors[2]})"
        t["window"] = window_background
        t["panel"] = "#20243a"
        t["text"] = "#ffffff"
        t["muted"] = "#d6d9ec"
        t["border"] = custom_accent or colors[1]
        t["button"] = "#303650"
        t["button_hover"] = "#424d72"
        t["control"] = "#171c30"
        t["accent"] = custom_accent or colors[2]
    panel_color = QColor("#20243a" if theme_name == "Custom Gradient" else t["panel"])
    panel_rgba = f"rgba({panel_color.red()}, {panel_color.green()}, {panel_color.blue()}, 205)"
    return f"""
    QMainWindow, QWidget {{ background: {t['window'] if theme_name == "Custom Gradient" else t["window"]}; color: {t['text']}; }}
    QLabel#subtitle {{ color: {t['muted']}; }}
    QFrame#panel {{ background-color: {panel_rgba}; border: 1px solid {t['border']}; border-radius: {panel_radius}; }}
    QFrame#wheelPanel {{ background: transparent; border: none; }}
    QWidget#wheelCanvas {{ background: transparent; }}
    QPushButton {{ background-color: {t['button']}; border: 1px solid {t['border']}; border-radius: {radius}; padding: 8px 13px; color: {t['text']}; font-weight: 600; }}
    QPushButton:hover {{ background-color: {t['button_hover']}; border-color: {t['accent']}; }}
    QPushButton:focus, QComboBox:focus, QLineEdit:focus {{ border: 2px solid {t['accent']}; }}
    QListWidget::item:selected {{ background-color: {t['accent']}; color: white; }}
    QSlider::handle:horizontal {{ background: {t['accent']}; }}
    QPushButton#primary {{ background-color: {t['accent']}; border: 1px solid {t['accent']}; color: white; }}
    QLineEdit, QComboBox, QListWidget {{ background-color: {t['control']}; border: 1px solid {t['border']}; border-radius: {radius}; padding: 6px; color: {t['text']}; }}
    QListWidget::item {{ padding: 5px; }}
    QDialog {{ background-color: {t['window']}; }}
    """


class ImportWorker(QThread):
    done = Signal(list)
    failed = Signal(str)

    def __init__(self, provider, username, client_id):
        super().__init__()
        self.provider, self.username, self.client_id = provider, username, client_id

    def run(self):
        try:
            if self.provider == "AniList":
                result = fetch_anilist(self.username)
            elif self.provider == "Kitsu":
                result = fetch_kitsu(self.username)
            else:
                result = fetch_mal(self.username, self.client_id)
            self.done.emit(result)
        except ProviderError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:
            self.failed.emit(f"Something went wrong: {exc}")


class SettingsDialog(QDialog):
    def __init__(self, parent, current_provider, username, mal_client_id):
        super().__init__(parent)
        self.setWindowTitle("Import watchlist")
        self.setMinimumWidth(390)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.provider = QComboBox()
        self.provider.addItems(["AniList", "MyAnimeList", "Kitsu"])
        self.provider.setCurrentText(current_provider)
        self.username = QLineEdit(username)
        self.username.setPlaceholderText("Your public username")
        self.client_id = QLineEdit(mal_client_id)
        self.client_id.setPlaceholderText("Only needed for MyAnimeList")
        form.addRow("Service", self.provider)
        form.addRow("Username", self.username)
        form.addRow("MAL Client ID", self.client_id)
        layout.addLayout(form)
        note = QLabel(
            "The first version reads public Plan to Watch / Planning lists. "
            "MyAnimeList also requires an API Client ID. Your account password is never requested."
        )
        note.setWordWrap(True)
        note.setObjectName("subtitle")
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel | QDialogButtonBox.Ok)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        return self.provider.currentText(), self.username.text().strip(), self.client_id.text().strip()



class AppearanceDialog(QDialog):
    def __init__(self, parent, theme, accent, background, blur, gradient_colors=None):
        super().__init__(parent)
        self.setWindowTitle("Appearance settings")
        self.setMinimumWidth(440)
        self.accent, self.background = accent, background
        self.gradient_colors = list(gradient_colors or ["#172554", "#6d28d9", "#db2777"])
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.theme_box = QComboBox()
        self.theme_box.addItems(list(THEMES.keys()) + ["Custom Gradient"])
        self.theme_box.setCurrentText(theme if theme in THEMES else "Windows XP Luna")
        form.addRow("App style", self.theme_box)
        self.corner_box = QComboBox()
        self.corner_box.addItems(["Square", "Slightly rounded", "Rounded", "Pill"])
        self.corner_box.setCurrentText(getattr(parent, "corner_style", "Rounded"))
        form.addRow("Button / panel shape", self.corner_box)

        self.accent_button = QPushButton("Choose custom accent…")
        self.accent_button.clicked.connect(self.choose_accent)
        form.addRow("Custom accent", self.accent_button)

        gradient_row = QHBoxLayout()
        self.gradient_buttons = []
        for index, color in enumerate(self.gradient_colors):
            button = QPushButton(f"Color {index + 1}")
            button.setStyleSheet(f"background-color: {color}; color: white;")
            button.clicked.connect(lambda checked=False, i=index: self.choose_gradient(i))
            self.gradient_buttons.append(button)
            gradient_row.addWidget(button)
        form.addRow("Gradient colors", gradient_row)

        bg_row = QHBoxLayout()
        self.bg_label = QLabel(Path(background).name if background else "No image selected")
        self.bg_label.setWordWrap(True)
        choose = QPushButton("Choose image…")
        choose.clicked.connect(self.choose_background)
        remove = QPushButton("Remove")
        remove.clicked.connect(self.clear_background)
        bg_row.addWidget(self.bg_label, 1)
        bg_row.addWidget(choose)
        bg_row.addWidget(remove)
        form.addRow("Background", bg_row)

        blur_row = QHBoxLayout()
        self.blur_slider = QSlider(Qt.Horizontal)
        self.blur_slider.setRange(0, 30)
        self.blur_slider.setValue(int(blur))
        self.blur_label = QLabel(f"{int(blur)} px")
        self.blur_slider.valueChanged.connect(lambda value: self.blur_label.setText(f"{value} px"))
        blur_row.addWidget(self.blur_slider, 1)
        blur_row.addWidget(self.blur_label)
        form.addRow("Background blur", blur_row)
        layout.addLayout(form)

        hint = QLabel("The app's controls follow the selected theme. The outer window frame/title bar is still drawn by your operating system.")
        hint.setWordWrap(True)
        hint.setObjectName("subtitle")
        layout.addWidget(hint)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel | QDialogButtonBox.Ok)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def choose_accent(self):
        color = QColorDialog.getColor(QColor(self.accent or "#316ac5"), self, "Choose accent")
        if color.isValid():
            self.accent = color.name()

    def choose_gradient(self, index):
        color = QColorDialog.getColor(QColor(self.gradient_colors[index]), self, f"Choose gradient color {index + 1}")
        if color.isValid():
            self.gradient_colors[index] = color.name()
            self.gradient_buttons[index].setStyleSheet(f"background-color: {color.name()}; color: white;")

    def choose_background(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose background", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)")
        if path:
            self.background = path
            self.bg_label.setText(Path(path).name)

    def clear_background(self):
        self.background = ""
        self.bg_label.setText("No image selected")

    def values(self):
        return self.theme_box.currentText(), self.accent, self.background, self.blur_slider.value(), self.corner_box.currentText(), self.gradient_colors


class AudioSettingsDialog(QDialog):
    def __init__(self, parent, finish_file, music_file, finish_volume, music_volume, music_muted):
        super().__init__(parent)
        self.setWindowTitle("Audio settings")
        self.setMinimumWidth(470)
        self.finish_file, self.music_file = finish_file, music_file
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.finish_label = QLabel(Path(finish_file).name if finish_file else "Built-in chime")
        finish_row = QHBoxLayout()
        finish_row.addWidget(self.finish_label, 1)
        pick_finish = QPushButton("Choose sound…")
        pick_finish.clicked.connect(self.choose_finish)
        clear_finish = QPushButton("Built-in")
        clear_finish.clicked.connect(self.clear_finish)
        finish_row.addWidget(pick_finish)
        finish_row.addWidget(clear_finish)
        form.addRow("Spin complete", finish_row)
        self.finish_volume = QSlider(Qt.Horizontal)
        self.finish_volume.setRange(0, 100)
        self.finish_volume.setValue(finish_volume)
        form.addRow("Effect volume", self.finish_volume)
        self.music_label = QLabel(Path(music_file).name if music_file else "No music selected")
        music_row = QHBoxLayout()
        music_row.addWidget(self.music_label, 1)
        pick_music = QPushButton("Choose music…")
        pick_music.clicked.connect(self.choose_music)
        clear_music = QPushButton("Remove")
        clear_music.clicked.connect(self.clear_music)
        music_row.addWidget(pick_music)
        music_row.addWidget(clear_music)
        form.addRow("Background music", music_row)
        self.music_volume = QSlider(Qt.Horizontal)
        self.music_volume.setRange(0, 100)
        self.music_volume.setValue(music_volume)
        form.addRow("Music volume", self.music_volume)
        self.music_muted = QCheckBox("Mute background music")
        self.music_muted.setChecked(music_muted)
        form.addRow("", self.music_muted)
        layout.addLayout(form)
        note = QLabel("The built-in completion chime needs no audio file. Custom effects and background music use your system multimedia codecs (WAV, MP3, OGG and other supported formats).")
        note.setWordWrap(True)
        note.setObjectName("subtitle")
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel | QDialogButtonBox.Ok)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def choose_finish(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose completion sound", "", "Audio (*.wav *.mp3 *.ogg *.flac *.m4a)")
        if path:
            self.finish_file = path
            self.finish_label.setText(Path(path).name)

    def clear_finish(self):
        self.finish_file = ""
        self.finish_label.setText("Built-in chime")

    def choose_music(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose background music", "", "Audio (*.mp3 *.wav *.ogg *.flac *.m4a)")
        if path:
            self.music_file = path
            self.music_label.setText(Path(path).name)

    def clear_music(self):
        self.music_file = ""
        self.music_label.setText("No music selected")

    def values(self):
        return (self.finish_file, self.music_file, self.finish_volume.value(),
                self.music_volume.value(), self.music_muted.isChecked())


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Anime Roulette")
        self.resize(1050, 720)
        self.items = []
        self.provider = "AniList"
        self.username = ""
        self.mal_client_id = ""
        self.settings = QSettings("AnimeRoulette", "AnimeRoulette")
        self.theme_name = self.settings.value("theme", "Windows XP Luna")
        self.custom_accent = self.settings.value("accent", "")
        self.gradient_colors = self.settings.value("gradient_colors", ["#172554", "#6d28d9", "#db2777"])
        self.background_path = self.settings.value("background", "")
        self.background_blur = int(self.settings.value("background_blur", 5))
        self.corner_style = self.settings.value("corner_style", "Rounded")
        self.finish_sound = self.settings.value("finish_sound", "")
        self.music_file = self.settings.value("music_file", "")
        self.finish_volume = int(self.settings.value("finish_volume", 80))
        self.music_volume = int(self.settings.value("music_volume", 35))
        self.music_muted = self.settings.value("music_muted", "false") == "true"
        self._build()
        self._setup_audio()
        self.apply_appearance()

    def _build(self):
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(24, 20, 24, 22)
        root.setSpacing(14)

        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title = QLabel("ANIME ROULETTE")
        title.setFont(QFont("Sans Serif", 23, QFont.Black))
        subtitle = QLabel("Your Plan to Watch list. One spin. One anime.")
        subtitle.setObjectName("subtitle")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header.addLayout(title_col)
        header.addStretch()
        self.settings_btn = QPushButton("⚙  Appearance")
        self.settings_btn.clicked.connect(self.open_appearance)
        header.addWidget(self.settings_btn)
        self.audio_btn = QPushButton("♫  Audio")
        self.audio_btn.clicked.connect(self.open_audio_settings)
        header.addWidget(self.audio_btn)
        self.import_btn = QPushButton("＋  Import watchlist")
        self.import_btn.clicked.connect(self.open_import)
        header.addWidget(self.import_btn)
        root.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(18)
        wheel_panel = QFrame()
        wheel_panel.setObjectName("wheelPanel")
        wheel_layout = QVBoxLayout(wheel_panel)
        wheel_layout.setContentsMargins(16, 16, 16, 16)
        self.wheel = WheelWidget()
        self.wheel.setObjectName("wheelCanvas")
        wheel_layout.addWidget(self.wheel, 1)
        self.wheel.clicked.connect(self.spin)
        body.addWidget(wheel_panel, 3)

        side = QFrame()
        side.setObjectName("panel")
        side.setMaximumWidth(330)
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(16, 16, 16, 16)
        side_layout.addWidget(QLabel("YOUR ANIME"))
        self.count_label = QLabel("No list imported")
        self.count_label.setObjectName("subtitle")
        side_layout.addWidget(self.count_label)
        side_layout.addWidget(QLabel("Anime per spin"))
        self.amount_box = QComboBox()
        self.amount_box.addItems(["10", "25", "50", "100", "Entire watchlist"])
        self.amount_box.setCurrentText("50")
        side_layout.addWidget(self.amount_box)
        self.list_widget = QListWidget()
        side_layout.addWidget(self.list_widget, 1)
        self.winner_label = QLabel("✨ Your next anime will appear here")
        self.winner_label.setWordWrap(True)
        self.winner_label.setAlignment(Qt.AlignCenter)
        self.winner_label.setStyleSheet(
            "background:#242642; border-radius:12px; padding:14px; font-size:15px; font-weight:700;"
        )
        side_layout.addWidget(self.winner_label)
        self.open_btn = QPushButton("Open anime page")
        self.open_btn.setEnabled(False)
        self.open_btn.clicked.connect(self.open_winner)
        side_layout.addWidget(self.open_btn)
        body.addWidget(side, 2)
        root.addLayout(body, 1)

        footer = QLabel("Public-list mode • Your login password is never needed")
        footer.setObjectName("subtitle")
        root.addWidget(footer)


    def open_appearance(self):
        dialog = AppearanceDialog(self, self.theme_name, self.custom_accent,
                                  self.background_path, self.background_blur, self.gradient_colors)
        if dialog.exec() == QDialog.Accepted:
            self.theme_name, self.custom_accent, self.background_path, self.background_blur, self.corner_style, self.gradient_colors = dialog.values()
            self.settings.setValue("theme", self.theme_name)
            self.settings.setValue("accent", self.custom_accent)
            self.settings.setValue("gradient_colors", self.gradient_colors)
            self.settings.setValue("background", self.background_path)
            self.settings.setValue("background_blur", self.background_blur)
            self.settings.setValue("corner_style", self.corner_style)
            self.apply_appearance()

    def apply_appearance(self):
        QApplication.instance().setStyleSheet(make_style(self.theme_name, self.custom_accent, self.corner_style, self.gradient_colors))
        if self.background_path and Path(self.background_path).is_file():
            try:
                config_dir = Path(QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation))
                config_dir.mkdir(parents=True, exist_ok=True)
                output = config_dir / "background-blurred.jpg"
                with Image.open(self.background_path) as source:
                    image = source.convert("RGB")
                    if self.background_blur:
                        image = image.filter(ImageFilter.GaussianBlur(self.background_blur))
                    image = ImageEnhance.Brightness(image).enhance(0.82)
                    image.thumbnail((2200, 1400))
                    image.save(output, "JPEG", quality=88)
                self.centralWidget().setStyleSheet(
                    f"QWidget#central {{ background-image: url('{output.as_posix()}'); "
                    "background-position: center; background-repeat: no-repeat; }"
                )
            except Exception as exc:
                QMessageBox.warning(self, "Background image", f"Could not process background: {exc}")
                self.centralWidget().setStyleSheet("")
        else:
            self.centralWidget().setStyleSheet("")

    def _setup_audio(self):
        # Keep dedicated players alive for the lifetime of the window. Opening
        # settings must never recreate or restart the background music player.
        self.music_output = QAudioOutput(self)
        self.music_player = QMediaPlayer(self)
        self.music_player.setAudioOutput(self.music_output)
        self.finish_output = QAudioOutput(self)
        self.finish_player = QMediaPlayer(self)
        self.finish_player.setAudioOutput(self.finish_output)
        self._music_source = QUrl()
        self._finish_source = QUrl()
        self.builtin_chime = self._create_builtin_chime()
        self._apply_audio_settings(initial=True)

    def _create_builtin_chime(self):
        config_dir = Path(QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation))
        config_dir.mkdir(parents=True, exist_ok=True)
        path = config_dir / "builtin-chime.wav"
        # Recreate the file so a previously generated/invalid file cannot persist.
        sample_rate = 44100
        duration = 0.78
        with wave.open(str(path), "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(sample_rate)
            frames = bytearray()
            notes = [(660, 0.0, 0.22), (880, 0.20, 0.24), (1046, 0.42, 0.34)]
            for n in range(int(sample_rate * duration)):
                t = n / sample_rate
                sample = 0.0
                for freq, start, length in notes:
                    local = t - start
                    if 0 <= local <= length:
                        fade = min(1.0, local * 25, (length - local) * 7)
                        sample += 6500 * fade * math.sin(2 * math.pi * freq * local)
                frames.extend(struct.pack("<h", max(-32767, min(32767, int(sample)))))
            audio.writeframes(frames)
        return path

    def _apply_audio_settings(self, initial=False):
        self.music_output.setVolume(self.music_volume / 100)
        self.music_output.setMuted(self.music_muted)
        music_path = self.music_file if self.music_file and Path(self.music_file).is_file() else ""
        music_source = QUrl.fromLocalFile(music_path) if music_path else QUrl()
        # Only change the source when the user actually chooses a different file.
        # Volume/mute changes and reopening the dialog leave playback position alone.
        if music_source != self._music_source:
            self._music_source = music_source
            if music_source.isEmpty():
                self.music_player.stop()
                self.music_player.setSource(QUrl())
            else:
                self.music_player.setSource(music_source)
                self.music_player.setLoops(QMediaPlayer.Loops.Infinite)
                self.music_player.play()

        sound_path = self.finish_sound if self.finish_sound and Path(self.finish_sound).is_file() else str(self.builtin_chime)
        finish_source = QUrl.fromLocalFile(sound_path)
        self.finish_output.setVolume(self.finish_volume / 100)
        if finish_source != self._finish_source:
            self._finish_source = finish_source
            self.finish_player.setSource(finish_source)

    def _play_finish_sound(self):
        if self.finish_volume > 0 and not self._finish_source.isEmpty():
            self.finish_player.stop()
            self.finish_player.setPosition(0)
            self.finish_player.play()

    def open_audio_settings(self):
        dialog = AudioSettingsDialog(self, self.finish_sound, self.music_file,
                                     self.finish_volume, self.music_volume, self.music_muted)
        if dialog.exec() == QDialog.Accepted:
            old_music = self.music_file
            (self.finish_sound, self.music_file, self.finish_volume,
             self.music_volume, self.music_muted) = dialog.values()
            self.settings.setValue("finish_sound", self.finish_sound)
            self.settings.setValue("music_file", self.music_file)
            self.settings.setValue("finish_volume", self.finish_volume)
            self.settings.setValue("music_volume", self.music_volume)
            self.settings.setValue("music_muted", str(self.music_muted).lower())
            self._apply_audio_settings()

    def open_import(self):
        dialog = SettingsDialog(self, self.provider, self.username, self.mal_client_id)
        if dialog.exec() != QDialog.Accepted:
            return
        self.provider, self.username, self.mal_client_id = dialog.values()
        if not self.username:
            QMessageBox.warning(self, "Username required", "Enter your public username.")
            return
        self.import_btn.setEnabled(False)
        self.import_btn.setText("Importing…")
        self.worker = ImportWorker(self.provider, self.username, self.mal_client_id)
        self.worker.done.connect(self.import_done)
        self.worker.failed.connect(self.import_failed)
        self.worker.start()

    def import_done(self, items):
        self.import_btn.setEnabled(True)
        self.import_btn.setText("＋  Import watchlist")
        self.items = items
        self.wheel.set_items(items)
        self.list_widget.clear()
        for item in items:
            self.list_widget.addItem(QListWidgetItem(item["title"]))
        self.count_label.setText(f"{len(items)} anime imported from {self.provider}")
        self.winner_label.setText("✨ Ready! Click the wheel to spin.")
        self.open_btn.setEnabled(False)
        if not items:
            QMessageBox.information(self, "No anime found", "No Plan to Watch entries were found for that public account.")

    def import_failed(self, message):
        self.import_btn.setEnabled(True)
        self.import_btn.setText("＋  Import watchlist")
        QMessageBox.warning(self, "Could not import list", message)

    def spin(self):
        if not self.items:
            return
        import random
        choice = self.amount_box.currentText()
        limit = len(self.items) if choice == "Entire watchlist" else int(choice)
        selected = random.sample(self.items, min(limit, len(self.items)))
        self.wheel.set_items(selected)
        self.wheel.spin(self.show_winner)

    def show_winner(self, item):
        self._play_finish_sound()
        self.current_winner = item
        episodes = item.get("episodes")
        detail = f"\n{episodes} episodes" if episodes else ""
        self.winner_label.setText(f"✨ YOUR PICK\n\n{item['title']}{detail}")
        self.open_btn.setEnabled(bool(item.get("url")))

    def open_winner(self):
        if getattr(self, "current_winner", None):
            url = self.current_winner.get("url")
            if url:
                webbrowser.open(url)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Anime Roulette")
    app.setStyleSheet(make_style("Windows XP Luna", corner_style="Rounded"))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
