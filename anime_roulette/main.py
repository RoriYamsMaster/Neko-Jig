import sys
import webbrowser
import math
import struct
import wave
import json
import random
import hashlib
import requests
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal, QSettings, QStandardPaths, QUrl
from PySide6.QtGui import QFont, QColor
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QSoundEffect
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPushButton, QVBoxLayout, QWidget, QListWidget, QListWidgetItem,
    QColorDialog, QFileDialog, QSlider, QCheckBox, QAbstractItemView, QMenu,
    QTabWidget, QInputDialog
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
    "Custom Gradient": {"window":"#15213b","panel":"#202b48","text":"#ffffff","muted":"#e0e7ff","control":"#192541","border":"#91a7d8","button":"#293b62","button_hover":"#3b5485","accent":"#6c8cff"},
}


def make_style(theme_name, custom_accent="", corner_style="Rounded", gradient_colors=None):
    t = THEMES.get(theme_name, THEMES["Windows XP Luna"]).copy()
    if custom_accent:
        t["accent"] = custom_accent
    radius = {"Square": "0px", "Slightly rounded": "4px", "Rounded": "9px", "Pill": "18px"}.get(corner_style, "9px")
    panel_radius = "0px" if corner_style == "Square" else radius
    panel_color = QColor(t["panel"])
    gradient_colors = gradient_colors or ["#173c73", "#482a72", "#111827"]
    gradient_css = f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {gradient_colors[0]}, stop:0.5 {gradient_colors[1]}, stop:1 {gradient_colors[2]})"
    window_css = gradient_css if theme_name == "Custom Gradient" else t["window"]
    panel_rgba = f"rgba({panel_color.red()}, {panel_color.green()}, {panel_color.blue()}, 205)"
    return f"""
    QMainWindow {{ background: {window_css}; color: {t['text']}; }}
    QWidget#central {{ background-color: transparent; color: {t['text']}; }}
    QWidget {{ color: {t['text']}; }}
    QLabel {{ background: transparent; color: {t['text']}; }}
    QLabel#subtitle {{ background: transparent; color: {t['muted']}; }}
    QFrame#panel {{ background-color: {panel_rgba}; border: 1px solid {t['border']}; border-radius: {panel_radius}; }}
    QFrame#wheelPanel {{ background: transparent; border: none; }}
    QWidget#wheelCanvas {{ background: transparent; }}
    QPushButton {{ background-color: {t['button']}; border: 1px solid {t['border']}; border-radius: {radius}; padding: 8px 13px; color: {t['text']}; font-weight: 600; }}
    QPushButton:hover {{ background-color: {t['button_hover']}; border-color: {t['accent']}; }}
    QPushButton:pressed {{ background-color: {t['accent']}; color: white; }}
    QComboBox:focus, QLineEdit:focus, QListWidget:focus {{ border: 2px solid {t['accent']}; }}
    QSlider::groove:horizontal {{ height: 6px; background: {t['border']}; border-radius: 3px; }}
    QSlider::handle:horizontal {{ background: {t['accent']}; border: 1px solid {t['accent']}; width: 14px; margin: -5px 0; border-radius: 7px; }}
    QCheckBox::indicator:checked {{ background: {t['accent']}; border: 1px solid {t['accent']}; }}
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
    def __init__(self, parent, theme, accent, background, blur, gradient_colors, spinner_image):
        super().__init__(parent)
        self.setWindowTitle("Appearance settings")
        self.setMinimumWidth(470)
        self.accent, self.background = accent, background
        self.gradient_colors = list(gradient_colors)
        self.spinner_image = spinner_image
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.theme_box = QComboBox()
        self.theme_box.addItems(list(THEMES.keys()))
        self.theme_box.setCurrentText(theme if theme in THEMES else "Windows XP Luna")
        form.addRow("App style", self.theme_box)
        self.corner_box = QComboBox()
        self.corner_box.addItems(["Square", "Slightly rounded", "Rounded", "Pill"])
        self.corner_box.setCurrentText(getattr(parent, "corner_style", "Rounded"))
        form.addRow("Button / panel shape", self.corner_box)
        self.accent_button = QPushButton("Choose custom accent…")
        self.accent_button.clicked.connect(self.choose_accent)
        form.addRow("Custom accent", self.accent_button)
        self.gradient_buttons = []
        for i in range(3):
            button = QPushButton(f"Colour {i+1}: {self.gradient_colors[i]}")
            button.clicked.connect(lambda checked=False, index=i: self.choose_gradient(index))
            self.gradient_buttons.append(button)
            form.addRow(f"Gradient colour {i+1}", button)
        bg_row = QHBoxLayout()
        self.bg_label = QLabel(Path(background).name if background else "No image selected")
        self.bg_label.setWordWrap(True)
        choose = QPushButton("Choose image…")
        choose.clicked.connect(self.choose_background)
        remove = QPushButton("Remove")
        remove.clicked.connect(self.clear_background)
        bg_row.addWidget(self.bg_label, 1); bg_row.addWidget(choose); bg_row.addWidget(remove)
        form.addRow("Background", bg_row)
        spinner_row = QHBoxLayout()
        self.spinner_label = QLabel(Path(spinner_image).name if spinner_image else "No spinner image")
        self.spinner_label.setWordWrap(True)
        choose_spinner = QPushButton("Choose image…")
        choose_spinner.clicked.connect(self.choose_spinner_image)
        remove_spinner = QPushButton("Remove")
        remove_spinner.clicked.connect(self.clear_spinner_image)
        spinner_row.addWidget(self.spinner_label, 1); spinner_row.addWidget(choose_spinner); spinner_row.addWidget(remove_spinner)
        form.addRow("Wheel centre picture", spinner_row)
        blur_row = QHBoxLayout()
        self.blur_slider = QSlider(Qt.Horizontal); self.blur_slider.setRange(0, 30); self.blur_slider.setValue(int(blur))
        self.blur_label = QLabel(f"{int(blur)} px")
        self.blur_slider.valueChanged.connect(lambda value: self.blur_label.setText(f"{value} px"))
        blur_row.addWidget(self.blur_slider, 1); blur_row.addWidget(self.blur_label)
        form.addRow("Background blur", blur_row)
        layout.addLayout(form)
        hint = QLabel("Custom Gradient uses the three colours above. The wheel-centre picture is cropped into a circle.")
        hint.setWordWrap(True); hint.setObjectName("subtitle"); layout.addWidget(hint)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel | QDialogButtonBox.Ok)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject); layout.addWidget(buttons)

    def choose_accent(self):
        color = QColorDialog.getColor(QColor(self.accent or "#316ac5"), self, "Choose accent")
        if color.isValid(): self.accent = color.name()

    def choose_gradient(self, index):
        color = QColorDialog.getColor(QColor(self.gradient_colors[index]), self, "Choose gradient colour")
        if color.isValid():
            self.gradient_colors[index] = color.name()
            self.gradient_buttons[index].setText(f"Colour {index+1}: {color.name()}")

    def choose_background(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose background", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)")
        if path: self.background = path; self.bg_label.setText(Path(path).name)

    def clear_background(self):
        self.background = ""; self.bg_label.setText("No image selected")

    def choose_spinner_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose wheel-centre picture", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)")
        if path: self.spinner_image = path; self.spinner_label.setText(Path(path).name)

    def clear_spinner_image(self):
        self.spinner_image = ""; self.spinner_label.setText("No spinner image")

    def values(self):
        return (self.theme_box.currentText(), self.accent, self.background,
                self.blur_slider.value(), self.corner_box.currentText(),
                self.gradient_colors, self.spinner_image)


class GenreDialog(QDialog):
    def __init__(self, parent, genres, selected, mode="ANY"):
        super().__init__(parent)
        self.setWindowTitle("Filter by genres")
        self.setMinimumSize(320, 420)
        layout = QVBoxLayout(self)
        note = QLabel("Choose one or more genres. Leave everything unchecked to include all genres.")
        note.setWordWrap(True); layout.addWidget(note)
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Genre matching"))
        self.mode_box = QComboBox()
        self.mode_box.addItems(["Match ANY selected genre", "Match ALL selected genres"])
        self.mode_box.setCurrentIndex(1 if mode == "ALL" else 0)
        mode_row.addWidget(self.mode_box, 1)
        layout.addLayout(mode_row)
        self.list = QListWidget(); layout.addWidget(self.list, 1)
        for genre in genres:
            item = QListWidgetItem(genre)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if genre in selected else Qt.Unchecked)
            self.list.addItem(item)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel | QDialogButtonBox.Ok)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject); layout.addWidget(buttons)

    def values(self):
        genres = {self.list.item(i).text() for i in range(self.list.count())
                  if self.list.item(i).checkState() == Qt.Checked}
        return genres, ("ALL" if self.mode_box.currentIndex() == 1 else "ANY")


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
        note = QLabel("The built-in completion chime needs no audio file. Custom completion effects support common formats; background music supports common formats such as MP3, WAV and OGG, depending on your system's multimedia codecs.")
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


class CoverWorker(QThread):
    loaded = Signal(bytes)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            response = requests.get(self.url, timeout=8, headers={"User-Agent": "Neko-Jig/0.1"})
            response.raise_for_status()
            self.loaded.emit(response.content)
        except Exception:
            self.loaded.emit(b"")


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Neko-Jig help")
        self.resize(620, 480)
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        pages = [
            ("Getting started", """<h2>Welcome to Neko-Jig!</h2>
            <ol><li>Click <b>Import watchlist</b>.</li><li>Choose AniList, Kitsu, or MyAnimeList and enter your public username.</li><li>For MyAnimeList, add your API Client ID. Your account password is never needed.</li><li>Choose how many anime should appear on the wheel.</li><li>Click the wheel to spin!</li></ol>
            <p>If an import fails, check that the list is public and that the username is spelled correctly.</p>"""),
            ("Choosing anime", """<h2>Control what can be picked</h2>
            <ul><li><b>Check an anime</b> to put it on the wheel; uncheck it to leave it out.</li><li><b>Search</b> is always available above the tabs; typing opens the Selection tab and filters titles immediately.</li><li><b>Filter genres</b> supports ANY (at least one chosen genre) or ALL (every chosen genre).</li><li>Year, studio and airing filters depend on the information supplied by your list provider.</li><li><b>Enable all</b> adds all matching anime. <b>Disable all</b> clears the wheel.</li><li><b>Reroll selection</b> creates a fresh random group using the current filters and count.</li><li>Right-click an anime to favorite it or add/remove it from the blacklist.</li></ul>"""),
            ("Game modes", """<h2>Game modes</h2>
            <ul><li><b>Classic:</b> click the wheel to pick one anime.</li><li><b>Tournament:</b> choose between head-to-head matchups until one champion remains.</li><li><b>Marathon:</b> create a randomized watch order from the current wheel selection.</li><li><b>Daily Pick:</b> get one consistent daily choice from your current eligible anime.</li><li><b>Survival:</b> spin to eliminate one anime at a time; the final remaining anime survives.</li></ul>"""),
            ("Settings & tips", """<h2>Personalize and protect your setup</h2>
            <ul><li><b>Appearance</b> changes themes, colors, backgrounds and the wheel-center image.</li><li><b>Audio</b> controls the completion sound and optional background music.</li><li><b>Wheel style</b> changes the wheel's color palette.</li><li><b>Wheel profiles</b> save and restore your current selection and filters.</li><li><b>Statistics</b> shows your picks. <b>Backup / Restore</b> exports important settings and collection data.</li><li>Use the anti-repeat checkbox to avoid the five most recent winners during random selection.</li></ul>"""),
        ]
        for title, html in pages:
            page = QWidget()
            page_layout = QVBoxLayout(page)
            label = QLabel(html)
            label.setWordWrap(True)
            label.setTextFormat(Qt.RichText)
            label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            page_layout.addWidget(label)
            page_layout.addStretch()
            tabs.addTab(page, title)
        layout.addWidget(tabs)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Neko-Jig")
        self.resize(1050, 720)
        self.items = []
        self.provider = "AniList"
        self.username = ""
        self.mal_client_id = ""
        self.settings = QSettings("Neko-Jig", "Neko-Jig")
        # Carry existing preferences forward from the previous Anime Roulette name.
        legacy_settings = QSettings("AnimeRoulette", "AnimeRoulette")
        if not self.settings.allKeys() and legacy_settings.allKeys():
            for key in legacy_settings.allKeys():
                self.settings.setValue(key, legacy_settings.value(key))
            self.settings.sync()
        self.theme_name = self.settings.value("theme", "Windows XP Luna")
        self.custom_accent = self.settings.value("accent", "")
        self.background_path = self.settings.value("background", "")
        self.background_blur = int(self.settings.value("background_blur", 5))
        self.corner_style = self.settings.value("corner_style", "Rounded")
        self.gradient_colors = self.settings.value("gradient_colors", ["#173c73", "#482a72", "#111827"])
        if isinstance(self.gradient_colors, str): self.gradient_colors = ["#173c73", "#482a72", "#111827"]
        self.spinner_image = self.settings.value("spinner_image", "")
        self.excluded_titles = set()
        self.selected_genres = set()
        self.genre_mode = self.settings.value("genre_mode", "ANY")
        self.candidate_keys = set()
        self._updating_list = False
        self.watch_history = self._read_json_setting("watch_history", [])
        self.favorite_keys = set(self._read_json_setting("favorite_keys", []))
        self.blacklist_keys = set(self._read_json_setting("blacklist_keys", []))
        self.anti_repeat = self.settings.value("anti_repeat", "true") == "true"
        self.favorites_only = False
        self.finish_sound = self.settings.value("finish_sound", "")
        self.music_file = self.settings.value("music_file", "")
        self.finish_volume = int(self.settings.value("finish_volume", 80))
        self.music_volume = int(self.settings.value("music_volume", 35))
        self.music_muted = self.settings.value("music_muted", "false") == "true"
        self.wheel_style = self.settings.value("wheel_style", "Classic")
        self.wheel_profiles = self._read_json_setting("wheel_profiles", {})
        self.survival_pool = None
        self._build()
        self._setup_audio()
        self.apply_appearance()
        self.change_wheel_style(self.wheel_style)

    def _build(self):
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 14, 18, 16)
        root.setSpacing(10)

        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title = QLabel("NEKO-JIG")
        title.setFont(QFont("Sans Serif", 22, QFont.Black))
        subtitle = QLabel("Your Plan to Watch list. One spin. One anime.")
        subtitle.setObjectName("subtitle")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header.addLayout(title_col)
        header.addStretch()
        self.help_btn = QPushButton("?  Help")
        self.help_btn.clicked.connect(self.open_help)
        header.addWidget(self.help_btn)
        self.modes_btn = QPushButton("🎮  Game modes")
        self.modes_btn.clicked.connect(self.open_game_modes)
        header.addWidget(self.modes_btn)
        self.settings_btn = QPushButton("⚙  Appearance")
        self.settings_btn.clicked.connect(self.open_appearance)
        header.addWidget(self.settings_btn)
        self.audio_btn = QPushButton("♫  Audio")
        self.audio_btn.clicked.connect(self.open_audio_settings)
        header.addWidget(self.audio_btn)
        self.import_btn = QPushButton("＋  Import")
        self.import_btn.clicked.connect(self.open_import)
        header.addWidget(self.import_btn)
        root.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(12)

        wheel_panel = QFrame()
        wheel_panel.setObjectName("wheelPanel")
        wheel_layout = QVBoxLayout(wheel_panel)
        wheel_layout.setContentsMargins(4, 4, 4, 4)
        self.wheel = WheelWidget()
        self.wheel.setObjectName("wheelCanvas")
        self.wheel.setMinimumSize(300, 300)
        wheel_layout.addWidget(self.wheel, 1)
        self.wheel.clicked.connect(self.spin)

        # Keep the latest result visible beside the wheel, without requiring
        # the user to switch to the Winner tab after every spin.
        last_pick = QFrame()
        last_pick.setObjectName("panel")
        last_pick.setMaximumHeight(76)
        last_pick_layout = QHBoxLayout(last_pick)
        last_pick_layout.setContentsMargins(10, 6, 10, 6)
        last_pick_layout.setSpacing(10)
        last_pick_text = QVBoxLayout()
        last_pick_heading = QLabel("LAST PICK")
        last_pick_heading.setStyleSheet("font-weight: 800;")
        self.last_winner_label = QLabel("Nothing picked yet — click the wheel to spin!")
        self.last_winner_label.setWordWrap(True)
        self.last_winner_label.setObjectName("subtitle")
        last_pick_text.addWidget(last_pick_heading)
        last_pick_text.addWidget(self.last_winner_label)
        last_pick_layout.addLayout(last_pick_text, 1)
        self.last_disable_btn = QPushButton("Disable from wheel")
        self.last_disable_btn.setEnabled(False)
        self.last_disable_btn.clicked.connect(self.disable_current_winner)
        last_pick_layout.addWidget(self.last_disable_btn)
        wheel_layout.addWidget(last_pick)
        body.addWidget(wheel_panel, 7)

        side = QFrame()
        side.setObjectName("panel")
        side.setMinimumWidth(330)
        side.setMaximumWidth(410)
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(10, 10, 10, 10)
        side_layout.setSpacing(8)

        # Keep search outside the tabs so it is available from every panel.
        search_row = QHBoxLayout()
        search_label = QLabel("Search")
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search your anime list…")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self._on_search_text_changed)
        search_row.addWidget(search_label)
        search_row.addWidget(self.search_box, 1)
        side_layout.addLayout(search_row)

        self.side_tabs = QTabWidget()
        self.side_tabs.setDocumentMode(True)
        side_layout.addWidget(self.side_tabs, 1)

        # Selection tab: only the controls used most often.
        selection_page = QWidget()
        selection = QVBoxLayout(selection_page)
        selection.setContentsMargins(8, 8, 8, 8)
        selection.setSpacing(7)
        selection.addWidget(QLabel("YOUR ANIME"))
        self.count_label = QLabel("No list imported")
        self.count_label.setObjectName("subtitle")
        self.count_label.setWordWrap(True)
        selection.addWidget(self.count_label)
        selection.addWidget(QLabel("Anime per spin"))
        self.amount_box = QComboBox()
        self.amount_box.addItems(["10", "25", "50", "100", "Entire watchlist"])
        self.amount_box.setCurrentText("50")
        self.amount_box.currentTextChanged.connect(self.amount_changed)
        selection.addWidget(self.amount_box)
        self.wheel_style_box = QComboBox()
        self.wheel_style_box.addItems(["Classic", "Neon", "Pastel", "Retro XP"])
        self.wheel_style_box.setCurrentText(self.wheel_style if self.wheel_style in ["Classic", "Neon", "Pastel", "Retro XP"] else "Classic")
        self.wheel_style_box.currentTextChanged.connect(self.change_wheel_style)
        selection.addWidget(QLabel("Wheel colours"))
        selection.addWidget(self.wheel_style_box)
        self.profiles_btn = QPushButton("Wheel profiles…")
        self.profiles_btn.clicked.connect(self.manage_wheel_profiles)
        selection.addWidget(self.profiles_btn)
        bulk_row = QHBoxLayout()
        self.enable_all_btn = QPushButton("Enable all")
        self.enable_all_btn.clicked.connect(self.enable_all_anime)
        self.disable_all_btn = QPushButton("Disable all")
        self.disable_all_btn.clicked.connect(self.disable_all_anime)
        bulk_row.addWidget(self.enable_all_btn)
        bulk_row.addWidget(self.disable_all_btn)
        selection.addLayout(bulk_row)
        self.reroll_btn = QPushButton("Reroll selection")
        self.reroll_btn.clicked.connect(self.reroll_selection)
        selection.addWidget(self.reroll_btn)
        self.favorites_only_box = QCheckBox("Show favorites only")
        self.favorites_only_box.toggled.connect(self._show_spinner_candidates)
        selection.addWidget(self.favorites_only_box)
        self.anti_repeat_box = QCheckBox("Avoid recently picked anime")
        self.anti_repeat_box.setChecked(self.anti_repeat)
        self.anti_repeat_box.toggled.connect(self.set_anti_repeat)
        selection.addWidget(self.anti_repeat_box)
        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self.open_anime_context_menu)
        self.list_widget.itemChanged.connect(self.spinner_item_changed)
        selection.addWidget(self.list_widget, 1)
        self.selection_page = selection_page
        self.side_tabs.addTab(selection_page, "Selection")

        # Filters tab: moves less frequently used controls out of the main panel.
        filters_page = QWidget()
        filters = QVBoxLayout(filters_page)
        filters.setContentsMargins(8, 8, 8, 8)
        filters.setSpacing(9)
        filters_intro = QLabel("Narrow down which anime can appear on the wheel.")
        filters_intro.setWordWrap(True)
        filters_intro.setObjectName("subtitle")
        filters.addWidget(filters_intro)
        self.genre_btn = QPushButton("Filter genres…")
        self.genre_btn.clicked.connect(self.open_genre_filter)
        filters.addWidget(self.genre_btn)
        self.year_filter = QComboBox()
        self.year_filter.addItem("Any year")
        self.studio_filter = QComboBox()
        self.studio_filter.addItem("Any studio")
        self.status_filter = QComboBox()
        self.status_filter.addItem("Any status")
        for control in (self.year_filter, self.studio_filter, self.status_filter):
            control.currentTextChanged.connect(self._show_spinner_candidates)
        filter_form = QFormLayout()
        filter_form.addRow("Release year", self.year_filter)
        filter_form.addRow("Studio", self.studio_filter)
        filter_form.addRow("Airing status", self.status_filter)
        filters.addLayout(filter_form)
        filters.addStretch(1)
        filters.addWidget(QLabel("Tip: right-click an anime in Selection to favorite or blacklist it."))
        self.side_tabs.addTab(filters_page, "Filters")

        # Result tab: artwork no longer pushes the controls/list off-screen.
        result_page = QWidget()
        result = QVBoxLayout(result_page)
        result.setContentsMargins(8, 8, 8, 8)
        result.setSpacing(10)
        result_heading = QLabel("YOUR RESULT")
        result_heading.setAlignment(Qt.AlignCenter)
        result.addWidget(result_heading)
        self.cover_label = QLabel()
        self.cover_label.setAlignment(Qt.AlignCenter)
        self.cover_label.setMinimumHeight(0)
        self.cover_label.setMaximumHeight(300)
        self.cover_label.hide()
        result.addWidget(self.cover_label, 1)
        self.winner_label = QLabel("✨ Your next anime will appear here.\n\nClick the wheel to spin!")
        self.winner_label.setWordWrap(True)
        self.winner_label.setAlignment(Qt.AlignCenter)
        self.winner_label.setStyleSheet(
            "background:#242642; border-radius:12px; padding:14px; font-size:15px; font-weight:700;"
        )
        result.addWidget(self.winner_label)
        self.open_btn = QPushButton("Open anime page")
        self.open_btn.setEnabled(False)
        self.open_btn.clicked.connect(self.open_winner)
        result.addWidget(self.open_btn)
        self.disable_winner_btn = QPushButton("Disable this anime from the wheel")
        self.disable_winner_btn.setEnabled(False)
        self.disable_winner_btn.clicked.connect(self.disable_current_winner)
        result.addWidget(self.disable_winner_btn)
        tools_row = QHBoxLayout()
        self.stats_btn = QPushButton("Statistics")
        self.stats_btn.clicked.connect(self.show_statistics)
        self.backup_btn = QPushButton("Backup / Restore")
        self.backup_btn.clicked.connect(self.backup_restore)
        tools_row.addWidget(self.stats_btn)
        tools_row.addWidget(self.backup_btn)
        result.addLayout(tools_row)
        result.addStretch(1)
        self.side_tabs.addTab(result_page, "Winner")

        body.addWidget(side, 3)
        root.addLayout(body, 1)

        footer = QLabel("Public-list mode • Your login password is never needed • Click the wheel to spin")
        footer.setObjectName("subtitle")
        root.addWidget(footer)

    def open_help(self):
        HelpDialog(self).exec()

    def change_wheel_style(self, style):
        self.wheel_style = style
        self.settings.setValue("wheel_style", style)
        palettes = {
            "Classic": ["#7c4dff", "#00bcd4", "#e05aa5", "#526dff", "#00a896", "#b45cff", "#e78b45", "#3978c5"],
            "Neon": ["#ff1744", "#f500ff", "#651fff", "#00e5ff", "#76ff03", "#ffea00"],
            "Pastel": ["#f7b7c8", "#b9d8f2", "#c9e8c5", "#f8e6a0", "#d8c7f2", "#f6c9a8"],
            "Retro XP": ["#316ac5", "#5b9bd5", "#82b366", "#f1c232", "#e69138", "#a64d79"],
        }
        self.wheel.set_palette(palettes.get(style, palettes["Classic"]))

    def manage_wheel_profiles(self):
        menu = QMenu(self)
        save_action = menu.addAction("Save current setup as…")
        load_menu = menu.addMenu("Load profile")
        delete_menu = menu.addMenu("Delete profile")
        profile_names = sorted(self.wheel_profiles)
        for name in profile_names:
            load_menu.addAction(name)
            delete_menu.addAction(name)
        load_menu.setEnabled(bool(profile_names))
        delete_menu.setEnabled(bool(profile_names))
        chosen = menu.exec(self.profiles_btn.mapToGlobal(self.profiles_btn.rect().bottomLeft()))
        if chosen == save_action:
            name, ok = QInputDialog.getText(self, "Save wheel profile", "Profile name:")
            name = name.strip()
            if ok and name:
                self.wheel_profiles[name] = self._profile_snapshot()
                self.settings.setValue("wheel_profiles", json.dumps(self.wheel_profiles))
        elif chosen and chosen.parent() == load_menu:
            self._apply_profile(self.wheel_profiles.get(chosen.text(), {}))
        elif chosen and chosen.parent() == delete_menu:
            self.wheel_profiles.pop(chosen.text(), None)
            self.settings.setValue("wheel_profiles", json.dumps(self.wheel_profiles))

    def _profile_snapshot(self):
        return {
            "candidate_keys": sorted(self.candidate_keys),
            "amount": self.amount_box.currentText(),
            "genres": sorted(self.selected_genres),
            "genre_mode": self.genre_mode,
            "year": self.year_filter.currentText(),
            "studio": self.studio_filter.currentText(),
            "status": self.status_filter.currentText(),
            "wheel_style": self.wheel_style,
        }

    def _apply_profile(self, profile):
        if not profile:
            return
        self.candidate_keys = set(profile.get("candidate_keys", []))
        self.selected_genres = set(profile.get("genres", []))
        self.genre_mode = profile.get("genre_mode", "ANY")
        self.amount_box.blockSignals(True)
        self.amount_box.setCurrentText(profile.get("amount", "50"))
        self.amount_box.blockSignals(False)
        for control, key in ((self.year_filter, "year"), (self.studio_filter, "studio"), (self.status_filter, "status")):
            value = profile.get(key)
            if value and control.findText(value) >= 0:
                control.setCurrentText(value)
        style = profile.get("wheel_style", "Classic")
        self.wheel_style_box.setCurrentText(style)
        self.change_wheel_style(style)
        valid = {self._item_key(item) for item in self._genre_items()}
        self.candidate_keys.intersection_update(valid)
        self.wheel.set_items(self._selected_items())
        self._show_spinner_candidates()

    def open_game_modes(self):
        menu = QMenu(self)
        tournament = menu.addAction("Tournament — choose a champion")
        marathon = menu.addAction("Marathon — randomized watch order")
        daily = menu.addAction("Daily Pick")
        survival = menu.addAction("Start / reset Survival mode")
        stop_survival = menu.addAction("Exit Survival mode")
        chosen = menu.exec(self.modes_btn.mapToGlobal(self.modes_btn.rect().bottomLeft()))
        if chosen == tournament:
            self.start_tournament()
        elif chosen == marathon:
            self.start_marathon()
        elif chosen == daily:
            self.daily_pick()
        elif chosen == survival:
            self.start_survival()
        elif chosen == stop_survival:
            self.survival_pool = None
            self.wheel.set_items(self._selected_items())
            self.winner_label.setText("Survival mode ended. Click the wheel for Classic mode.")

    def start_tournament(self):
        pool = list(self._selected_items())
        if len(pool) < 2:
            QMessageBox.information(self, "Tournament", "Put at least two anime on the wheel first.")
            return
        random.shuffle(pool)
        round_number = 1
        while len(pool) > 1:
            next_round = []
            for index in range(0, len(pool), 2):
                if index + 1 >= len(pool):
                    next_round.append(pool[index])
                    continue
                first, second = pool[index], pool[index + 1]
                box = QMessageBox(self)
                box.setWindowTitle(f"Tournament — Round {round_number}")
                box.setText("Choose which anime advances:")
                a = box.addButton(first.get("title", "Anime A"), QMessageBox.AcceptRole)
                b = box.addButton(second.get("title", "Anime B"), QMessageBox.AcceptRole)
                box.addButton(QMessageBox.Cancel)
                box.exec()
                selected = box.clickedButton()
                if selected not in (a, b):
                    return
                next_round.append(first if selected == a else second)
            pool = next_round
            round_number += 1
        champion = pool[0]
        self.show_winner(champion)
        self.winner_label.setText(f"🏆 TOURNAMENT CHAMPION\n\n{champion.get('title', 'Unknown anime')}")

    def start_marathon(self):
        pool = list(self._selected_items())
        if not pool:
            QMessageBox.information(self, "Marathon", "Put at least one anime on the wheel first.")
            return
        random.shuffle(pool)
        lines = [f"{index}. {item.get('title', 'Unknown anime')}" for index, item in enumerate(pool, 1)]
        dialog = QDialog(self)
        dialog.setWindowTitle("Your randomized marathon")
        dialog.resize(420, 520)
        layout = QVBoxLayout(dialog)
        label = QLabel("Your randomized watch order:")
        layout.addWidget(label)
        listing = QListWidget()
        listing.addItems(lines)
        layout.addWidget(listing, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Save).clicked.connect(lambda: self._save_marathon(lines))
        buttons.rejected.connect(dialog.reject)
        buttons.accepted.connect(dialog.accept)
        layout.addWidget(buttons)
        dialog.exec()

    def _save_marathon(self, lines):
        path, _ = QFileDialog.getSaveFileName(self, "Save marathon order", "neko-jig-marathon.txt", "Text files (*.txt)")
        if path:
            try:
                Path(path).write_text("\n".join(lines), encoding="utf-8")
                QMessageBox.information(self, "Marathon saved", "Your watch order was saved.")
            except OSError as exc:
                QMessageBox.warning(self, "Save failed", str(exc))

    def daily_pick(self):
        # Do not apply anti-repeat to Daily Pick: otherwise the same day's pick
        # could change immediately after it is added to watch history.
        pool = [item for item in self._genre_items()
                if item.get("title", "Unknown anime") not in self.excluded_titles
                and self._item_key(item) not in self.blacklist_keys]
        if not pool:
            QMessageBox.information(self, "Daily Pick", "No eligible anime found. Check your filters and blacklist.")
            return
        today = datetime.now().astimezone().strftime("%Y-%m-%d")
        key_string = today + "|" + "|".join(sorted(self._item_key(item) for item in pool))
        index = int(hashlib.sha256(key_string.encode("utf-8")).hexdigest(), 16) % len(pool)
        self.show_winner(pool[index])
        self.winner_label.setText(f"🌟 DAILY PICK — {today}\n\n{pool[index].get('title', 'Unknown anime')}")

    def start_survival(self):
        pool = list(self._selected_items())
        if len(pool) < 2:
            QMessageBox.information(self, "Survival", "Put at least two anime on the wheel first.")
            return
        self.survival_pool = pool
        self.wheel.set_items(pool)
        self.winner_label.setText(f"☠ SURVIVAL MODE\n\n{len(pool)} anime remain. Spin to eliminate one!")

    def survival_elimination(self, item):
        self.list_widget.setEnabled(True)
        self._play_finish_sound()
        self.current_winner = item
        self.open_btn.setEnabled(bool(item.get("url")))
        self._record_winner(item)
        self.survival_pool = [candidate for candidate in self.survival_pool if self._item_key(candidate) != self._item_key(item)]
        if len(self.survival_pool) == 1:
            survivor = self.survival_pool[0]
            self.wheel.set_items(self.survival_pool)
            self.winner_label.setText(f"👑 SURVIVOR\n\n{survivor.get('title', 'Unknown anime')}\n\nIt outlasted every other anime!")
            self.survival_pool = None
            self.wheel.set_items(self._selected_items())
        else:
            self.wheel.set_items(self.survival_pool)
            self.winner_label.setText(f"❌ Eliminated: {item.get('title', 'Unknown anime')}\n\n{len(self.survival_pool)} anime remain. Spin again!")

    def _record_winner(self, item):
        self.watch_history.append({"key": self._item_key(item), "title": item.get("title", "Unknown anime"), "date": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")})
        self._save_collection_settings()
        self._load_winner_cover(item)

    def _load_winner_cover(self, item):
        url = item.get("image")
        self.cover_label.clear()
        self.cover_label.hide()
        if not url:
            return
        self.cover_worker = CoverWorker(url)
        self.cover_worker.loaded.connect(self._display_winner_cover)
        self.cover_worker.start()

    def _display_winner_cover(self, data):
        if not data:
            self.cover_label.hide()
            return
        from PySide6.QtGui import QPixmap
        pixmap = QPixmap()
        if pixmap.loadFromData(data):
            self.cover_label.setPixmap(pixmap.scaled(210, 270, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.cover_label.show()


    def _read_json_setting(self, key, fallback):
        raw = self.settings.value(key, "")
        if not raw:
            return fallback
        try:
            value = json.loads(raw) if isinstance(raw, str) else raw
            return value if isinstance(value, type(fallback)) else fallback
        except (TypeError, ValueError):
            return fallback

    def _save_collection_settings(self):
        self.settings.setValue("watch_history", json.dumps(self.watch_history))
        self.settings.setValue("favorite_keys", json.dumps(sorted(self.favorite_keys)))
        self.settings.setValue("blacklist_keys", json.dumps(sorted(self.blacklist_keys)))
        self.settings.setValue("anti_repeat", str(self.anti_repeat).lower())
        self.settings.sync()

    def set_anti_repeat(self, enabled):
        self.anti_repeat = bool(enabled)
        self._save_collection_settings()

    def open_anime_context_menu(self, position):
        row = self.list_widget.itemAt(position)
        if row is None:
            return
        anime = row.data(Qt.UserRole)
        if not anime:
            return
        key = self._item_key(anime)
        menu = QMenu(self)
        favorite_action = menu.addAction("Remove from favorites" if key in self.favorite_keys else "Add to favorites")
        blacklist_action = menu.addAction("Remove from blacklist" if key in self.blacklist_keys else "Blacklist this anime")
        chosen = menu.exec(self.list_widget.mapToGlobal(position))
        if chosen == favorite_action:
            if key in self.favorite_keys:
                self.favorite_keys.discard(key)
            else:
                self.favorite_keys.add(key)
            self._save_collection_settings()
            self._show_spinner_candidates()
        elif chosen == blacklist_action:
            if key in self.blacklist_keys:
                self.blacklist_keys.discard(key)
            else:
                self.blacklist_keys.add(key)
                self.candidate_keys.discard(key)
            self._save_collection_settings()
            self.wheel.set_items(self._selected_items())
            self._show_spinner_candidates()

    def show_statistics(self):
        total_spins = len(self.watch_history)
        counts = {}
        for entry in self.watch_history:
            title = entry.get("title", "Unknown")
            counts[title] = counts.get(title, 0) + 1
        most_picked = sorted(counts.items(), key=lambda pair: pair[1], reverse=True)[:5]
        recent = self.watch_history[-5:][::-1]
        lines = [
            f"Imported anime: {len(self.items)}",
            f"Anime currently on wheel: {len(self._selected_items())}",
            f"Favorites: {len(self.favorite_keys)}",
            f"Blacklisted: {len(self.blacklist_keys)}",
            f"Total spins: {total_spins}",
            "",
            "Most frequently selected:",
        ]
        lines.extend([f"• {title} — {count} time(s)" for title, count in most_picked] or ["• No spins recorded yet"])
        lines.extend(["", "Recent winners:"])
        lines.extend([f"• {entry.get('title', 'Unknown')} ({entry.get('date', '')})" for entry in recent] or ["• Nothing yet"])
        QMessageBox.information(self, "Neko-Jig statistics", "\\n".join(lines))

    def backup_restore(self):
        menu = QMenu(self)
        export_action = menu.addAction("Export backup…")
        import_action = menu.addAction("Restore backup…")
        chosen = menu.exec(self.backup_btn.mapToGlobal(self.backup_btn.rect().bottomLeft()))
        if chosen == export_action:
            path, _ = QFileDialog.getSaveFileName(self, "Export Neko-Jig backup", "neko-jig-backup.json", "JSON files (*.json)")
            if not path:
                return
            data = {
                "version": 1,
                "watch_history": self.watch_history,
                "favorite_keys": sorted(self.favorite_keys),
                "blacklist_keys": sorted(self.blacklist_keys),
                "anti_repeat": self.anti_repeat,
                "theme": self.theme_name,
                "accent": self.custom_accent,
                "background": self.background_path,
            }
            try:
                Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                QMessageBox.information(self, "Backup exported", "Your Neko-Jig backup was saved.")
            except OSError as exc:
                QMessageBox.warning(self, "Backup failed", str(exc))
        elif chosen == import_action:
            path, _ = QFileDialog.getOpenFileName(self, "Restore Neko-Jig backup", "", "JSON files (*.json)")
            if not path:
                return
            try:
                data = json.loads(Path(path).read_text(encoding="utf-8"))
                if data.get("version") != 1:
                    raise ValueError("This backup version is not supported.")
                self.watch_history = data.get("watch_history", [])
                self.favorite_keys = set(data.get("favorite_keys", []))
                self.blacklist_keys = set(data.get("blacklist_keys", []))
                self.anti_repeat = bool(data.get("anti_repeat", True))
                self.anti_repeat_box.setChecked(self.anti_repeat)
                self.theme_name = data.get("theme", self.theme_name)
                self.custom_accent = data.get("accent", self.custom_accent)
                self.background_path = data.get("background", self.background_path)
                self._save_collection_settings()
                self.apply_appearance()
                self.reroll_selection()
                QMessageBox.information(self, "Backup restored", "Your backup has been restored.")
            except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
                QMessageBox.warning(self, "Restore failed", f"Could not restore this backup: {exc}")

    def open_appearance(self):
        # Refresh the current theme from persistent settings before opening the dialog.
        saved_theme = self.settings.value("theme", self.theme_name)
        self.theme_name = saved_theme if saved_theme in THEMES else "Windows XP Luna"
        dialog = AppearanceDialog(self, self.theme_name, self.custom_accent,
                                  self.background_path, self.background_blur, self.gradient_colors, self.spinner_image)
        if dialog.exec() == QDialog.Accepted:
            (self.theme_name, self.custom_accent, self.background_path, self.background_blur,
             self.corner_style, self.gradient_colors, self.spinner_image) = dialog.values()
            self.settings.setValue("theme", self.theme_name)
            self.settings.sync()
            self.settings.setValue("accent", self.custom_accent)
            self.settings.setValue("background", self.background_path)
            self.settings.setValue("background_blur", self.background_blur)
            self.settings.setValue("corner_style", self.corner_style)
            self.settings.setValue("gradient_colors", self.gradient_colors)
            self.settings.setValue("spinner_image", self.spinner_image)
            self.apply_appearance()

    def apply_appearance(self):
        QApplication.instance().setStyleSheet(make_style(self.theme_name, self.custom_accent, self.corner_style, self.gradient_colors))
        self.wheel.set_center_image(self.spinner_image)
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
        self.music_output = QAudioOutput(self)
        self.music_player = QMediaPlayer(self)
        self.music_player.setAudioOutput(self.music_output)
        self.finish_output = QAudioOutput(self)
        self.finish_player = QMediaPlayer(self)
        self.finish_player.setAudioOutput(self.finish_output)
        self._music_source = None
        self._finish_source = None
        self.builtin_chime = self._create_builtin_chime()
        self._apply_audio_settings()

    def _create_builtin_chime(self):
        config_dir = Path(QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation))
        config_dir.mkdir(parents=True, exist_ok=True)
        path = config_dir / "builtin-chime.wav"
        # Recreate the short WAV each launch so a stale/corrupt file cannot silence it.
        sample_rate, duration = 44100, 0.72
        with wave.open(str(path), "wb") as audio:
            audio.setnchannels(1); audio.setsampwidth(2); audio.setframerate(sample_rate)
            frames = bytearray()
            notes = [(660, 0.0, 0.22), (830, 0.20, 0.23), (990, 0.40, 0.32)]
            for n in range(int(sample_rate * duration)):
                t = n / sample_rate
                value = 0.0
                for freq, start, length in notes:
                    local = t - start
                    if 0 <= local <= length:
                        fade = min(1.0, local * 24, (length-local) * 5)
                        value += 0.24 * fade * math.sin(2 * math.pi * freq * local)
                frames.extend(struct.pack("<h", int(max(-1, min(1, value)) * 32767)))
            audio.writeframes(frames)
        return path

    def _apply_audio_settings(self):
        self.music_output.setVolume(self.music_volume / 100)
        self.music_output.setMuted(self.music_muted)
        if self.music_file and Path(self.music_file).is_file():
            source = QUrl.fromLocalFile(str(Path(self.music_file).resolve()))
            if self._music_source != source:
                self.music_player.stop()
                self.music_player.setSource(source)
                self._music_source = source
                self.music_player.setLoops(QMediaPlayer.Loops.Infinite)
                self.music_player.play()
            elif self.music_player.playbackState() == QMediaPlayer.PlaybackState.StoppedState:
                self.music_player.play()
        else:
            self.music_player.stop()
            self.music_player.setSource(QUrl())
            self._music_source = None

        sound_path = self.finish_sound if self.finish_sound and Path(self.finish_sound).is_file() else str(self.builtin_chime)
        source = QUrl.fromLocalFile(str(Path(sound_path).resolve()))
        self.finish_output.setVolume(self.finish_volume / 100)
        if self._finish_source != source:
            self.finish_player.stop()
            self.finish_player.setSource(source)
            self._finish_source = source

    def _play_finish_sound(self):
        if self.finish_volume <= 0 or self.finish_output.isMuted():
            return
        self.finish_player.stop()
        self.finish_player.setPosition(0)
        self.finish_player.play()

    def open_audio_settings(self):
        dialog = AudioSettingsDialog(self, self.finish_sound, self.music_file,
                                     self.finish_volume, self.music_volume, self.music_muted)
        if dialog.exec() == QDialog.Accepted:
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

    @staticmethod
    def _item_key(item):
        return str(item.get("url") or item.get("title") or "Unknown anime")

    def import_done(self, items):
        self.import_btn.setEnabled(True); self.import_btn.setText("＋  Import watchlist")
        self.items = items
        self._populate_metadata_filters()
        self.excluded_titles.clear(); self.selected_genres.clear()
        self.candidate_keys.clear()
        self._refresh_eligible_count()
        self.reroll_selection()
        self.winner_label.setText("✨ Ready! Click the wheel to spin.")
        self.last_winner_label.setText("Nothing picked yet — click the wheel to spin!")
        self.last_disable_btn.setEnabled(False)
        self.disable_winner_btn.setEnabled(False)
        self.open_btn.setEnabled(False)
        self.current_winner = None
        if not items:
            QMessageBox.information(self, "No anime found", "No Plan to Watch entries were found for that public account.")

    def _populate_metadata_filters(self):
        for control, values, placeholder in (
            (self.year_filter, sorted({str(item.get("year")) for item in self.items if item.get("year")}, reverse=True), "Any year"),
            (self.studio_filter, sorted({studio.strip() for item in self.items for studio in (item.get("studio") or "").split(",") if studio.strip()}), "Any studio"),
            (self.status_filter, sorted({str(item.get("status")).replace("_", " ").title() for item in self.items if item.get("status")}), "Any status"),
        ):
            control.blockSignals(True)
            control.clear()
            control.addItem(placeholder)
            control.addItems(values)
            control.blockSignals(False)

    def _genre_items(self):
        result = []
        for item in self.items:
            genres = set(item.get("genres") or [])
            if self.selected_genres:
                if self.genre_mode == "ALL" and not self.selected_genres.issubset(genres):
                    continue
                if self.genre_mode == "ANY" and not (genres & self.selected_genres):
                    continue
            selected_year = self.year_filter.currentText() if hasattr(self, "year_filter") else "Any year"
            selected_studio = self.studio_filter.currentText() if hasattr(self, "studio_filter") else "Any studio"
            selected_status = self.status_filter.currentText() if hasattr(self, "status_filter") else "Any status"
            if selected_year != "Any year" and str(item.get("year") or "") != selected_year:
                continue
            if selected_studio != "Any studio" and selected_studio not in (item.get("studio") or ""):
                continue
            if selected_status != "Any status" and str(item.get("status") or "").replace("_", " ").title() != selected_status:
                continue
            result.append(item)
        return result

    def _eligible_items(self):
        # Manually unchecked anime stay excluded from future random samples
        # until the user checks them again or chooses Enable all.
        recent_keys = {entry.get("key") for entry in self.watch_history[-5:]} if self.anti_repeat else set()
        return [item for item in self._genre_items()
                if item.get("title", "Unknown anime") not in self.excluded_titles
                and self._item_key(item) not in self.blacklist_keys
                and self._item_key(item) not in recent_keys]

    def _selected_items(self):
        genre_items = self._genre_items()
        return [item for item in genre_items if self._item_key(item) in self.candidate_keys]

    def _refresh_eligible_count(self):
        count = len(self._eligible_items())
        selected = len(self._selected_items()) if hasattr(self, "candidate_keys") else 0
        self.count_label.setText(f"{selected} on wheel / {count} eligible / {len(self.items)} imported")
        mode_label = "ANY" if self.genre_mode == "ANY" else "ALL"
        self.genre_btn.setText(
            f"Genres: {len(self.selected_genres)} selected ({mode_label})"
            if self.selected_genres else "Filter genres…"
        )

    def _on_search_text_changed(self, *_):
        self._show_spinner_candidates()
        # Show the filtered list immediately, without making the user switch tabs.
        if hasattr(self, "selection_page") and self.search_box.text().strip():
            self.side_tabs.setCurrentWidget(self.selection_page)

    def _show_spinner_candidates(self, *_):
        if not hasattr(self, "list_widget"):
            return
        self._updating_list = True
        self.list_widget.clear()
        all_matching = self._genre_items()
        if self.favorites_only_box.isChecked():
            all_matching = [item for item in all_matching if self._item_key(item) in self.favorite_keys]
        blacklisted = [item for item in all_matching if self._item_key(item) in self.blacklist_keys]
        available = [item for item in all_matching if self._item_key(item) not in self.blacklist_keys]
        selected = [item for item in available if self._item_key(item) in self.candidate_keys]
        unselected = [item for item in available if self._item_key(item) not in self.candidate_keys]
        search = self.search_box.text().strip().casefold() if hasattr(self, "search_box") else ""
        for section, entries in (("ON THE WHEEL", selected), ("NOT ON THE WHEEL", unselected), ("BLACKLISTED", blacklisted)):
            visible = [item for item in entries if not search or search in item.get("title", "").casefold()]
            if not visible:
                continue
            heading = QListWidgetItem(section)
            heading.setFlags(Qt.ItemIsEnabled)
            self.list_widget.addItem(heading)
            for item in visible:
                title = item.get("title", "Unknown anime")
                genres = ", ".join(item.get("genres") or [])
                label = ("★ " if self._item_key(item) in self.favorite_keys else "") + title + (f"  ·  {genres}" if genres else "")
                row = QListWidgetItem(label)
                row.setData(Qt.UserRole, item)
                if section == "BLACKLISTED":
                    row.setFlags(row.flags() & ~Qt.ItemIsUserCheckable)
                else:
                    row.setFlags(row.flags() | Qt.ItemIsUserCheckable)
                    row.setCheckState(Qt.Checked if section == "ON THE WHEEL" else Qt.Unchecked)
                self.list_widget.addItem(row)
        self._updating_list = False
        self._refresh_eligible_count()

    def spinner_item_changed(self, row):
        if self._updating_list:
            return
        item = row.data(Qt.UserRole)
        if not item:
            return
        key = self._item_key(item)
        if row.checkState() == Qt.Checked:
            self.candidate_keys.add(key)
            self.excluded_titles.discard(item.get("title", "Unknown anime"))
        else:
            self.candidate_keys.discard(key)
            self.excluded_titles.add(item.get("title", "Unknown anime"))
        self.wheel.set_items(self._selected_items())
        self._show_spinner_candidates()

    def amount_changed(self, *_):
        if self.items:
            self.reroll_selection()

    def reroll_selection(self):
        import random
        eligible = self._eligible_items()
        choice = self.amount_box.currentText()
        limit = len(eligible) if choice == "Entire watchlist" else int(choice)
        selected = random.sample(eligible, min(limit, len(eligible)))
        self.candidate_keys = {self._item_key(item) for item in selected}
        self.wheel.set_items(selected)
        self._show_spinner_candidates()

    def enable_all_anime(self):
        self.excluded_titles.clear()
        self.candidate_keys = {self._item_key(item) for item in self._genre_items()}
        self.amount_box.blockSignals(True)
        self.amount_box.setCurrentText("Entire watchlist")
        self.amount_box.blockSignals(False)
        self.wheel.set_items(self._selected_items())
        self._show_spinner_candidates()

    def disable_all_anime(self):
        self.candidate_keys.clear()
        self.excluded_titles = {item.get("title", "Unknown anime") for item in self._genre_items()}
        self.wheel.set_items([])
        self._show_spinner_candidates()

    def open_genre_filter(self):
        genres = sorted({genre for item in self.items for genre in (item.get("genres") or [])})
        if not genres:
            QMessageBox.information(self, "No genre data", "This watchlist provider did not return genre information for these entries.")
            return
        dialog = GenreDialog(self, genres, self.selected_genres, self.genre_mode)
        if dialog.exec() == QDialog.Accepted:
            self.selected_genres, self.genre_mode = dialog.values()
            self.settings.setValue("genre_mode", self.genre_mode)
            eligible_keys = {self._item_key(item) for item in self._genre_items()}
            self.candidate_keys.intersection_update(eligible_keys)
            self.wheel.set_items(self._selected_items())
            self._show_spinner_candidates()

    def import_failed(self, message):
        self.import_btn.setEnabled(True); self.import_btn.setText("＋  Import watchlist")
        QMessageBox.warning(self, "Could not import list", message)

    def spin(self):
        selected = self._selected_items()
        if not selected:
            QMessageBox.information(self, "No anime selected", "Enable at least one anime to put it on the wheel.")
            return
        self.list_widget.setEnabled(False)
        self.wheel.spin(self.survival_elimination if self.survival_pool is not None else self.show_winner)

    def show_winner(self, item):
        self.list_widget.setEnabled(True)
        self._play_finish_sound()
        self.current_winner = item
        self._record_winner(item)
        episodes = item.get("episodes")
        detail = f"\\n{episodes} episodes" if episodes else ""
        self.winner_label.setText(f"✨ YOUR PICK\\n\\n{item['title']}{detail}")
        self.last_winner_label.setText(f"{item['title']}{detail}")
        self.open_btn.setEnabled(bool(item.get("url")))
        self.last_disable_btn.setEnabled(True)
        self.disable_winner_btn.setEnabled(True)

    def disable_current_winner(self):
        item = getattr(self, "current_winner", None)
        if not item:
            return
        key = self._item_key(item)
        self.candidate_keys.discard(key)
        self.excluded_titles.add(item.get("title", "Unknown anime"))
        self.wheel.set_items(self._selected_items())
        self._show_spinner_candidates()
        self.last_winner_label.setText(
            f"{item.get('title', 'Selected anime')} — disabled from the wheel"
        )
        self.last_disable_btn.setEnabled(False)
        self.disable_winner_btn.setEnabled(False)

    def open_winner(self):
        if getattr(self, "current_winner", None):
            url = self.current_winner.get("url")
            if url:
                webbrowser.open(url)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Neko-Jig")
    app.setStyleSheet(make_style("Windows XP Luna", corner_style="Rounded"))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
