import sys
import os
import threading
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPushButton, QLineEdit, QLabel, 
                             QFileDialog, QSlider, QCheckBox, QMessageBox, QStyle)
from PyQt6.QtCore import Qt, QUrl, pyqtSignal, QObject
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget
import yt_dlp
import json
class WorkerSignals(QObject):
    download_finished = pyqtSignal(str)
    download_error = pyqtSignal(str)
    progress = pyqtSignal(str)

class DownloadWorker(threading.Thread):
    def __init__(self, url, download_dir):
        super().__init__()
        self.url = url
        self.download_dir = download_dir
        self.signals = WorkerSignals()

    def run(self):
        ydl_opts = {
            'outtmpl': os.path.join(self.download_dir, '%(title)s.%(ext)s'),
            'format': 'b[ext=mp4]/best',
            'quiet': True,
            'no_warnings': True,
        }
        
        def my_hook(d):
            if d['status'] == 'downloading':
                p = d.get('_percent_str', '0%')
                self.signals.progress.emit(f"ダウンロード中... {p}")
            elif d['status'] == 'finished':
                self.signals.progress.emit("ダウンロード完了、処理中...")

        ydl_opts['progress_hooks'] = [my_hook]

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=True)
                filename = ydl.prepare_filename(info)
                self.signals.download_finished.emit(f"完了: {os.path.basename(filename)}")
        except Exception as e:
            self.signals.download_error.emit(str(e))

class VideoPlayer(QMainWindow):
    def load_history(self):
        if hasattr(self, 'history_file') and os.path.exists(self.history_file):
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                pass
        return {}

    def save_history(self):
        try:
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump(self.history, f)
        except:
            pass

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ダウンロード＆動画プレイヤー")
        self.resize(800, 600)
        self.download_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")
        self.history_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "history.json")
        self.history = self.load_history()
        self.current_file = None
        self._is_new_file = False
        os.makedirs(self.download_dir, exist_ok=True)

        self.media_player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.media_player.setAudioOutput(self.audio_output)
        
        self.video_widget = QVideoWidget()
        self.media_player.setVideoOutput(self.video_widget)

        self.init_ui()

        geom = self.history.get("window_geometry")
        if geom and len(geom) == 4:
            self.setGeometry(*geom)

    def init_ui(self):
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)

        # Download Section
        dl_layout = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("動画のURLを入力...")
        dl_button = QPushButton("ダウンロード")
        dl_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        dl_button.clicked.connect(self.start_download)
        self.dl_status = QLabel("待機中")

        dl_layout.addWidget(QLabel("URL:"))
        dl_layout.addWidget(self.url_input)
        dl_layout.addWidget(dl_button)
        dl_layout.addWidget(self.dl_status)

        layout.addLayout(dl_layout)

        # Video Player Section
        layout.addWidget(self.video_widget, 1)

        # Seek Bar and Time
        seek_layout = QHBoxLayout()
        self.seek_bar = QSlider(Qt.Orientation.Horizontal)
        self.seek_bar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.seek_bar.setRange(0, 0)
        self.seek_bar.sliderMoved.connect(self.set_position)
        
        self.time_label = QLabel("00:00 / 00:00")
        
        seek_layout.addWidget(self.seek_bar)
        seek_layout.addWidget(self.time_label)
        layout.addLayout(seek_layout)

        # Controls Section
        controls_layout = QHBoxLayout()

        self.btn_open = QPushButton("ファイル選択")
        self.btn_open.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_open.clicked.connect(self.open_file)

        self.btn_play_stop = QPushButton("再生/停止")
        self.btn_play_stop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_play_stop.clicked.connect(self.toggle_play)

        self.btn_skip_back = QPushButton("⏪ -1秒")
        self.btn_skip_back.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_skip_back.clicked.connect(lambda: self.skip(-1000))

        self.btn_skip_forward = QPushButton("+1秒 ⏩")
        self.btn_skip_forward.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_skip_forward.clicked.connect(lambda: self.skip(1000))
        
        self.chk_always_on_top = QCheckBox("常に最前面に表示")
        self.chk_always_on_top.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_always_on_top.stateChanged.connect(self.toggle_always_on_top)

        # Volume Section
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(int(self.audio_output.volume() * 100))
        self.volume_slider.setFixedWidth(100)
        self.volume_slider.valueChanged.connect(self.set_volume)

        controls_layout.addWidget(self.btn_open)
        controls_layout.addWidget(self.btn_skip_back)
        controls_layout.addWidget(self.btn_play_stop)
        controls_layout.addWidget(self.btn_skip_forward)
        controls_layout.addWidget(QLabel("音量:"))
        controls_layout.addWidget(self.volume_slider)
        controls_layout.addWidget(self.chk_always_on_top)
        controls_layout.addStretch()

        layout.addLayout(controls_layout)

        # Media Player Connections
        self.media_player.positionChanged.connect(self.position_changed)
        self.media_player.durationChanged.connect(self.duration_changed)
        self.media_player.mediaStatusChanged.connect(self.media_status_changed)
        
        # Set focus to the main window initially
        self.setFocus()

    def start_download(self):
        self.url_input.clearFocus()
        self.setFocus()
        url = self.url_input.text().strip()
        if not url:
            return
        
        self.dl_status.setText("ダウンロード開始...")
        self.worker = DownloadWorker(url, self.download_dir)
        self.worker.signals.progress.connect(self.update_status)
        self.worker.signals.download_finished.connect(self.on_download_finished)
        self.worker.signals.download_error.connect(self.on_download_error)
        self.worker.start()

    def update_status(self, text):
        self.dl_status.setText(text)

    def on_download_finished(self, msg):
        self.dl_status.setText(msg)
        self.url_input.clear()
        self.setFocus()

    def on_download_error(self, err):
        self.dl_status.setText("エラーが発生しました")
        QMessageBox.critical(self, "エラー", f"ダウンロードエラー:\n{err}")

    def open_file(self):
        self.setFocus()
        filename, _ = QFileDialog.getOpenFileName(self, "動画を開く", self.download_dir, "動画ファイル (*.mp4 *.mkv *.webm *.avi)")
        if filename:
            if self.current_file and self.media_player.position() > 0:
                self.history[self.current_file] = self.media_player.position()
            self.current_file = filename
            self._is_new_file = True
            self.media_player.setSource(QUrl.fromLocalFile(filename))
            self.media_player.play()

    def media_status_changed(self, status):
        # MediaStatus = 6 (LoadedMedia) -> wait for this state to seek
        if status == QMediaPlayer.MediaStatus.LoadedMedia:
            if self._is_new_file and self.current_file in self.history:
                self.media_player.setPosition(self.history[self.current_file])
            self._is_new_file = False

    def toggle_play(self):
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
        else:
            self.media_player.play()

    def skip(self, ms):
        new_pos = self.media_player.position() + ms
        self.media_player.setPosition(max(0, min(new_pos, self.media_player.duration())))

    def format_time(self, ms):
        s = ms // 1000
        m = s // 60
        h = m // 60
        s = s % 60
        m = m % 60
        if h > 0:
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

    def update_time_label(self):
        pos = self.format_time(self.media_player.position())
        dur = self.format_time(self.media_player.duration())
        self.time_label.setText(f"{pos} / {dur}")

    def position_changed(self, position):
        self.seek_bar.setValue(position)
        self.update_time_label()

    def duration_changed(self, duration):
        self.seek_bar.setRange(0, duration)
        self.update_time_label()

    def set_position(self, position):
        self.media_player.setPosition(position)

    def set_volume(self, value):
        self.audio_output.setVolume(value / 100.0)

    def mousePressEvent(self, event):
        self.setFocus()
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if self.url_input.hasFocus():
            super().keyPressEvent(event)
            return

        if event.key() == Qt.Key.Key_Space:
            self.toggle_play()
        elif event.key() == Qt.Key.Key_A:
            self.skip(-1000)
        elif event.key() == Qt.Key.Key_D:
            self.skip(1000)
        elif event.key() == Qt.Key.Key_J:
            self.skip(-10000)
        elif event.key() == Qt.Key.Key_L:
            self.skip(10000)
        elif event.key() == Qt.Key.Key_U:
            self.skip(-30000)
        elif event.key() == Qt.Key.Key_O:
            self.skip(30000)
        else:
            super().keyPressEvent(event)

    def toggle_always_on_top(self, state):
        # 0 = Unchecked, 2 = Checked
        if state == 2:
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        else:
            self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowStaysOnTopHint)
        self.show()

    def closeEvent(self, event):
        if self.current_file and self.media_player.position() > 0:
            self.history[self.current_file] = self.media_player.position()
        self.history["window_geometry"] = self.geometry().getRect()
        self.save_history()
        super().closeEvent(event)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    player = VideoPlayer()
    player.show()
    sys.exit(app.exec())
