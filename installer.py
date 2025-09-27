import sys
import os
import json
import threading
import time
import webbrowser
import shutil
import zipfile
from urllib.request import urlopen, Request, urlretrieve
from urllib.error import URLError

from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QFrame, QLabel, QPushButton, QProgressBar,
                            QScrollArea, QStackedWidget, QLineEdit, QMessageBox,
                            QGraphicsDropShadowEffect, QGraphicsBlurEffect, QSizePolicy, QGridLayout)
from PyQt6.QtCore import (Qt, QThread, pyqtSignal, QPropertyAnimation, 
                         QEasingCurve, QRect, QTimer, QUrl, QSize)
from PyQt6.QtGui import (QPixmap, QPalette, QColor, QFont, QIcon, 
                        QPainter, QBrush, QLinearGradient, QDesktopServices)
import os
import sys

# Helper: resolve asset path for dev and PyInstaller (sys._MEIPASS), return normalized local path
def asset_url(relative_path: str) -> str:
    try:
        base_path = sys._MEIPASS  # type: ignore[attr-defined]
    except Exception:
        base_path = os.path.dirname(os.path.abspath(__file__))
    absolute_path = os.path.join(base_path, relative_path)
    # Qt stylesheet expects forward slashes
    return os.path.normpath(absolute_path).replace('\\', '/')

class CobblemonDownloadThread(QThread):
    """Thread xử lý download Cobblemon thực tế"""
    progress_updated = pyqtSignal(int)
    status_updated = pyqtSignal(str)
    finished = pyqtSignal(bool)
    
    def __init__(self, modpack_url):
        super().__init__()
        self.modpack_url = modpack_url
        self.is_running = True
    
    def run(self):
        """Cài đặt Cobblemon modpack thực tế"""
        try:
            self.status_updated.emit("Đang chuẩn bị cài đặt...")
            
            # Chuẩn bị đường dẫn
            appdata = os.getenv("APPDATA")
            if not appdata:
                raise Exception("Không tìm thấy thư mục APPDATA")
            
            minecraft_dir = os.path.join(appdata, ".minecraft", "versions")
            install_dir = os.path.join(minecraft_dir, "Harry Cobblemon")
            
            # Tạo thư mục nếu cần
            os.makedirs(minecraft_dir, exist_ok=True)
            self.progress_updated.emit(5)
            
            # Xóa bản cũ nếu có
            if os.path.exists(install_dir):
                self.status_updated.emit("Đang xóa bản cũ...")
                shutil.rmtree(install_dir)
            
            self.progress_updated.emit(10)
            
            # Tải modpack
            self.status_updated.emit("Đang tải modpack...")
            modpack_zip = os.path.join(minecraft_dir, "modpack.zip")
            
            # Download với headers
            headers = {'User-Agent': 'Mozilla/5.0'}
            req = Request(self.modpack_url, headers=headers)
            
            with urlopen(req) as response:
                total_size = int(response.headers.get('content-length', 0))
                downloaded = 0
                
                with open(modpack_zip, 'wb') as f:
                    while True:
                        if not self.is_running:
                            break
                        chunk = response.read(8192)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        if total_size > 0:
                            progress = min(10 + int(downloaded * 60 / total_size), 70)
                            percent = int(downloaded * 100 / total_size)
                            self.progress_updated.emit(progress)
                            self.status_updated.emit(f"Đang tải... {percent}%")
            
            if not self.is_running:
                return
            
            # Giải nén modpack
            self.progress_updated.emit(75)
            self.status_updated.emit("Đang cài đặt modpack...")
            
            with zipfile.ZipFile(modpack_zip, 'r') as zip_ref:
                total_files = len(zip_ref.namelist())
                for i, file in enumerate(zip_ref.namelist()):
                    if not self.is_running:
                        break
                    zip_ref.extract(file, install_dir)
                    progress = 75 + int((i + 1) / total_files * 20)
                    self.progress_updated.emit(progress)
                    self.status_updated.emit(f"Đang cài đặt... {i+1}/{total_files}")
            
            if not self.is_running:
                return
            
            # Dọn dẹp
            os.remove(modpack_zip)
            self.progress_updated.emit(100)
            self.status_updated.emit("✅ Cài đặt hoàn tất!")
            self.finished.emit(True)
            
        except Exception as e:
            self.status_updated.emit(f"❌ Cài đặt thất bại: {str(e)}")
            self.finished.emit(False)
    
    def stop(self):
        """Dừng download"""
        self.is_running = False

class GenericDownloadThread(QThread):
    """Thread tải và cài đặt game chung"""
    progress_updated = pyqtSignal(int)
    status_updated = pyqtSignal(str)
    finished = pyqtSignal(bool)
    
    def __init__(self, url, install_dir, zip_name):
        super().__init__()
        self.url = url
        self.install_dir = install_dir
        self.zip_name = zip_name
        self.is_running = False
    
    def run(self):
        """Tải và cài đặt game"""
        try:
            self.is_running = True
            
            # Tạo thư mục cài đặt
            os.makedirs(self.install_dir, exist_ok=True)
            
            # Tải file
            self.status_updated.emit("Đang tải xuống...")
            temp_file = os.path.join(self.install_dir, self.zip_name)
            
            def progress_callback(block_num, block_size, total_size):
                if total_size > 0:
                    progress = int((block_num * block_size * 100) / total_size)
                    self.progress_updated.emit(min(progress, 90))
            
            urlretrieve(self.url, temp_file, progress_callback)
            
            if not self.is_running:
                return
            
            # Giải nén
            self.status_updated.emit("Đang giải nén...")
            self.progress_updated.emit(95)
            
            with zipfile.ZipFile(temp_file, 'r') as zip_ref:
                zip_ref.extractall(self.install_dir)
            
            # Xóa file zip tạm
            os.remove(temp_file)
            
            if self.is_running:
                self.status_updated.emit("✅ Cài đặt hoàn tất!")
                self.progress_updated.emit(100)
                self.finished.emit(True)
            else:
                self.finished.emit(False)
                
        except Exception as e:
            self.status_updated.emit(f"❌ Lỗi: {str(e)}")
            self.finished.emit(False)
    
    def stop(self):
        """Dừng download"""
        self.is_running = False

class PixelmonDownloadThread(QThread):
    """Thread giả lập download Pixelmon"""
    progress_updated = pyqtSignal(int)
    status_updated = pyqtSignal(str)
    finished = pyqtSignal(bool)
    
    def __init__(self):
        super().__init__()
        self.is_running = True
    
    def run(self):
        """Giả lập quá trình download Pixelmon"""
        try:
            phases = [
                ("Đang kết nối server...", 0, 10),
                ("Đang tải files game...", 10, 70),
                ("Đang giải nén files...", 70, 90),
                ("Đang cài đặt dependencies...", 90, 95),
                ("Hoàn tất cài đặt...", 95, 100)
            ]
            
            for phase_name, start_progress, end_progress in phases:
                if not self.is_running:
                    break
                    
                self.status_updated.emit(phase_name)
                
                for i in range(start_progress, end_progress + 1):
                    if not self.is_running:
                        break
                    self.progress_updated.emit(i)
                    time.sleep(0.05)
            
            if self.is_running:
                self.status_updated.emit("✅ Pixelmon cài đặt thành công!")
                self.finished.emit(True)
            else:
                self.finished.emit(False)
                
        except Exception as e:
            self.status_updated.emit(f"❌ Cài đặt thất bại: {str(e)}")
            self.finished.emit(False)
    
    def stop(self):
        self.is_running = False

class UpdateCheckThread(QThread):
    """Thread kiểm tra cập nhật"""
    update_available = pyqtSignal(str)
    no_update = pyqtSignal()
    error_occurred = pyqtSignal(str)
    
    def run(self):
        try:
            time.sleep(2)
            
            fake_version_data = {
                "latest_version": "2.1.0",
                "current_version": "2.0.5",
                "download_url": "https://example.com/launcher-2.1.0.exe",
                "changelog": "- Thêm game mới\n- Cải thiện hiệu suất\n- Sửa lỗi"
            }
            
            if fake_version_data["latest_version"] != fake_version_data["current_version"]:
                self.update_available.emit(fake_version_data["latest_version"])
            else:
                self.no_update.emit()
                
        except Exception as e:
            self.error_occurred.emit(str(e))

class GameCard(QFrame):
    """Card game với background image"""
    install_clicked = pyqtSignal(str)
    
    def __init__(self, title, tags, price, bg_gradient=None, bg_image=None, installed=False):
        super().__init__()
        self.title = title
        self.installed = installed
        self.bg_gradient = bg_gradient or ["#3498db", "#2c3e50"]
        self.bg_image = bg_image
        self.setupUI(title, tags, price)
        self.setupAnimation()
    
    def setupUI(self, title, tags, price):
        """Thiết lập UI cho card"""
        self.setFixedSize(300, 180)
        
        # Tạo stylesheet với background
        if self.bg_image:
            # Dùng background-image thay vì border-image để tránh méo và artefacts
            self.setStyleSheet(f"""
                QFrame {{
                    background-image: url(\"{self.bg_image}\");
                    background-position: center;
                    background-repeat: no-repeat;
                    border-radius: 15px;
                    border: 1px solid rgba(255, 255, 255, 0.08);
                }}
                QFrame:hover {{
                    border: 1px solid rgba(255, 255, 255, 0.18);
                }}
            """)
        else:
            gradient_style = f"""
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, 
                    stop:0 {self.bg_gradient[0]}, 
                    stop:0.7 rgba(44, 62, 80, 0.8), 
                    stop:1 {self.bg_gradient[1]});
            """
            self.setStyleSheet(f"""
                QFrame {{
                    {gradient_style}
                    border-radius: 15px;
                    border: 1px solid rgba(255, 255, 255, 0.08);
                }}
                QFrame:hover {{
                    border: 1px solid rgba(255, 255, 255, 0.18);
                }}
            """)
        
        # Overlay tối để text dễ đọc
        overlay = QWidget(self)
        overlay.setGeometry(0, 0, 300, 180)
        # Giảm độ tối nếu có ảnh nền để chữ rõ hơn nhưng không quá đen
        overlay_opacity = 0.35 if self.bg_image else 0.4
        overlay.setStyleSheet(f"""
            QWidget {{
                background-color: rgba(0, 0, 0, {overlay_opacity});
                border-radius: 15px;
            }}
        """)
        
        layout = QVBoxLayout(overlay)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        
        # Title
        title_label = QLabel(title)
        title_label.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 18px;
                font-weight: bold;
                background: transparent;
            }
        """)
        # Thêm shadow nhẹ để chữ nổi trên ảnh
        title_shadow = QGraphicsDropShadowEffect()
        title_shadow.setBlurRadius(12)
        title_shadow.setColor(QColor(0, 0, 0, 180))
        title_shadow.setOffset(0, 2)
        title_label.setGraphicsEffect(title_shadow)
        layout.addWidget(title_label)
        
        # Tags
        tags_label = QLabel(tags)
        tags_label.setStyleSheet("""
            QLabel {
                color: rgba(255, 255, 255, 0.8);
                font-size: 12px;
                background: transparent;
            }
        """)
        tags_shadow = QGraphicsDropShadowEffect()
        tags_shadow.setBlurRadius(8)
        tags_shadow.setColor(QColor(0, 0, 0, 160))
        tags_shadow.setOffset(0, 1)
        tags_label.setGraphicsEffect(tags_shadow)
        layout.addWidget(tags_label)
        
        layout.addStretch()
        
        # Bottom section
        bottom_layout = QHBoxLayout()
        
        # Price
        price_label = QLabel(price)
        price_label.setStyleSheet("""
            QLabel {
                color: #27ae60;
                font-size: 16px;
                font-weight: bold;
                background: transparent;
            }
        """)
        bottom_layout.addWidget(price_label)
        
        bottom_layout.addStretch()
        
        # Install/Play button
        button_text = "▶️ Chơi" if self.installed else "⬇️ Cài đặt"
        self.install_btn = QPushButton(button_text)
        self.install_btn.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #2ecc71;
            }
            QPushButton:disabled {
                background-color: #95a5a6;
            }
        """)
        self.install_btn.clicked.connect(lambda: self.install_clicked.emit(self.title))
        bottom_layout.addWidget(self.install_btn)
        
        layout.addLayout(bottom_layout)
        
        # Shadow effect
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 100))
        shadow.setOffset(0, 5)
        self.setGraphicsEffect(shadow)
        self._card_shadow = shadow
    
    def setupAnimation(self):
        """Thiết lập animation hover"""
        self.animation = QPropertyAnimation(self, b"geometry")
        self.animation.setDuration(200)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
    
    def enterEvent(self, event):
        """Animation hover vào"""
        current_geo = self.geometry()
        new_geo = QRect(current_geo.x(), current_geo.y() - 3, 
                       current_geo.width(), current_geo.height())
        if hasattr(self, '_card_shadow') and self._card_shadow:
            self._card_shadow.setBlurRadius(30)
        self.animation.setStartValue(current_geo)
        self.animation.setEndValue(new_geo)
        self.animation.start()
        super().enterEvent(event)
    
    def leaveEvent(self, event):
        """Animation hover ra"""
        current_geo = self.geometry()
        new_geo = QRect(current_geo.x(), current_geo.y() + 3, 
                       current_geo.width(), current_geo.height())
        if hasattr(self, '_card_shadow') and self._card_shadow:
            self._card_shadow.setBlurRadius(20)
        self.animation.setStartValue(current_geo)
        self.animation.setEndValue(new_geo)
        self.animation.start()
        super().leaveEvent(event)
    
    def setInstalled(self, installed):
        """Cập nhật trạng thái đã cài đặt"""
        self.installed = installed
        self.install_btn.setText("▶️ Chơi" if installed else "⬇️ Cài đặt")
    
    def apply_state(self, state: str):
        """Áp dụng trạng thái nút thông minh"""
        if state == "install":
            self.install_btn.setText("⬇️  Cài đặt")
            self.install_btn.setStyleSheet("""
                QPushButton {
                    background-color: #2196F3;
                    color: white;
                    border: none;
                    border-radius: 8px;
                    padding: 8px 16px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #42A5F5;
                }
            """)
        elif state == "update":
            self.install_btn.setText("⬆️  Cập nhật")
            self.install_btn.setStyleSheet("""
                QPushButton {
                    background-color: #2ecc71;
                    color: white;
                    border: none;
                    border-radius: 8px;
                    padding: 8px 16px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #27ae60;
                }
            """)
        elif state == "installed":
            self.install_btn.setText("🗑️  Xóa game")
            self.install_btn.setStyleSheet("""
                QPushButton {
                    background-color: #e74c3c;
                    color: white;
                    border: none;
                    border-radius: 8px;
                    padding: 8px 16px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #c0392b;
                }
            """)

class SidebarButton(QPushButton):
    """Button sidebar"""
    def __init__(self, text, icon=""):
        super().__init__()
        self.setText(f"{icon}  {text}")
        self.setFixedHeight(50)
        self.setStyleSheet("""
            QPushButton {
                text-align: left;
                padding-left: 20px;
                border: none;
                background-color: transparent;
                color: rgba(255, 255, 255, 0.8);
                font-size: 14px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.1);
                color: white;
            }
        """)

class NotificationPopup(QWidget):
    """Popup thông báo dropdown giống notification center"""
    def __init__(self, parent=None, messages=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setStyleSheet("""
            QWidget {
                background-color: rgba(40, 40, 40, 0.95);
                border: 1px solid rgba(255, 255, 255, 0.2);
                border-radius: 8px;
            }
            QLabel {
                color: white;
                padding: 6px 10px;
                background: transparent;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(5)

        for msg in (messages or ["Không có thông báo."]):
            label = QLabel(msg)
            layout.addWidget(label)

        self.adjustSize()

class ProgressDialog(QWidget):
    """Dialog hiển thị tiến trình tải"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(500, 200)
        self.setWindowTitle("Đang tải xuống...")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        
        # Center trên parent
        if parent:
            parent_geo = parent.geometry()
            x = parent_geo.x() + (parent_geo.width() - 500) // 2
            y = parent_geo.y() + (parent_geo.height() - 200) // 2
            self.move(x, y)
        
        self.setStyleSheet("""
            QWidget {
                background-color: rgba(30, 30, 30, 0.95);
                border-radius: 10px;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)
        
        # Status label
        self.status_label = QLabel("Đang chuẩn bị...")
        self.status_label.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 14px;
                background: transparent;
            }
        """)
        layout.addWidget(self.status_label)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(25)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 2px solid rgba(255, 255, 255, 0.2);
                border-radius: 12px;
                text-align: center;
                color: white;
                background-color: rgba(255, 255, 255, 0.1);
            }
            QProgressBar::chunk {
                background-color: #3498db;
                border-radius: 10px;
            }
        """)
        layout.addWidget(self.progress_bar)
        
        # Cancel button
        self.cancel_btn = QPushButton("Hủy")
        self.cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #e74c3c;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #c0392b;
            }
        """)
        layout.addWidget(self.cancel_btn)
    
    def update_progress(self, value):
        self.progress_bar.setValue(value)
    
    def update_status(self, text):
        self.status_label.setText(text)

class QHOFGameLauncher(QMainWindow):
    """Main QHOF game launcher"""
    
    def __init__(self):
        super().__init__()
        self.current_downloads = {}
        self.cobblemon_url = "https://mineahihi.net/download/CobblemonPC.zip"
        self.pixelmon_url = "https://s3.cloudfly.vn/cobblemon/Pixelmon.zip"   # link giả định
        self.cobbleverse_url = "https://example.com/cobbleverse.zip"   # link giả định
        self.progress_dialog = None
        self.download_thread = None
        # Prepare game cards list for filtering (must exist before building content)
        self.all_game_cards = []
        
        # Game configuration mapping
        self.game_configs = {
            "Harry Cobblemon": {
                "url": self.cobblemon_url,
                "install_dir": os.path.join(os.getenv("APPDATA", ""), ".minecraft", "versions", "Harry Cobblemon"),
                "zip_name": "CobblemonPC.zip"
            },
            "Harry Pixelmon": {
                "url": self.pixelmon_url,
                "install_dir": os.path.join(os.getenv("APPDATA", ""), ".minecraft", "versions", "Harry Pixelmon"),
                "zip_name": "PixelmonPC.zip"
            },
            "Harry Cobbleverse": {
                "url": self.cobbleverse_url,
                "install_dir": os.path.join(os.getenv("APPDATA", ""), ".minecraft", "versions", "Harry Cobbleverse"),
                "zip_name": "CobbleversePC.zip"
            }
        }
        
        self.setupUI()
        self.setupAnimations()
        
    def setupUI(self):
        """Thiết lập giao diện chính"""
        self.setWindowTitle("HarryMC")
        self.setFixedSize(1400, 900)
        
        # Set background image style
        bg_path = asset_url("assets/background.png")
        self.setStyleSheet(f"""
            QMainWindow {{
                background-image: url(\"{bg_path}\");
                background-position: center;
                background-repeat: no-repeat;
                background-attachment: fixed;
                background-size: cover;
            }}
        """)
        
        # Widget chính với overlay
        main_widget = QWidget()
        main_widget.setStyleSheet("""
            QWidget {
                background-color: rgba(26, 26, 26, 0.9);
            }
        """)
        self.setCentralWidget(main_widget)
        
        # Layout chính
        main_layout = QHBoxLayout(main_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Sidebar
        self.createSidebar(main_layout)
        
        # Content area
        self.createContentArea(main_layout)
        
        # Center window
        self.centerWindow()
        
        # Slideshow timer (auto-rotate featured slides)
        self.banner_timer = QTimer(self)
        self.banner_timer.setInterval(4000)
        self.banner_timer.timeout.connect(self.nextBannerSlide)
        self.banner_timer.start()
        
        # Prepare game cards list for filtering
        self.all_game_cards = []
    
    def centerWindow(self):
        """Căn giữa cửa sổ"""
        screen = QApplication.primaryScreen().geometry()
        x = (screen.width() - self.width()) // 2
        y = (screen.height() - self.height()) // 2
        self.move(x, y)
    
    def createSidebar(self, parent_layout):
        """Tạo sidebar với hiệu ứng blur"""
        sidebar = QFrame()
        sidebar.setFixedWidth(280)
        sidebar.setStyleSheet("""
            QFrame {
                background-color: rgba(20, 20, 20, 0.6);
                border-right: 1px solid rgba(255, 255, 255, 0.1);
            }
        """)
        
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 30, 0, 30)
        sidebar_layout.setSpacing(0)
        
        # Logo QHOF
        logo_label = QLabel("HarryMC")
        logo_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        logo_label.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 32px;
                font-weight: bold;
                padding: 20px;
                background: transparent;
            }
        """)
        sidebar_layout.addWidget(logo_label)
        
        sidebar_layout.addSpacing(20)
        
        # Menu items mới (icon ảnh + mở link)
        custom_menu = [
            ("assets/wiki.png", "Wiki", "https://harrycobblemon.vercel.app/"),
            ("assets/guide.png", "Hướng dẫn chơi", "https://www.youtube.com/@harrypokee"),
            ("assets/napthe.png", "Nạp tiền", "https://mineahihi.net/nap-the/"),
            ("assets/discord.png", "Discord", "https://mineahihi.net/discord"),
        ]
        
        for icon_path, text, url in custom_menu:
            btn = QPushButton(text)
            btn.setFixedHeight(50)
            btn.setIcon(QIcon(asset_url(icon_path)))
            btn.setIconSize(QSize(20, 20))
            btn.setStyleSheet("""
                QPushButton {
                    text-align: left;
                    padding-left: 20px;
                    border: none;
                    background-color: transparent;
                    color: rgba(255, 255, 255, 0.8);
                    font-size: 14px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: rgba(255, 255, 255, 0.1);
                    color: white;
                }
            """)
            btn.clicked.connect(lambda _, link=url: QDesktopServices.openUrl(QUrl(link)))
            sidebar_layout.addWidget(btn)
        
        sidebar_layout.addStretch()
        
        parent_layout.addWidget(sidebar)
    
    def createContentArea(self, parent_layout):
        """Tạo khu vực nội dung chính"""
        content_widget = QWidget()
        content_widget.setStyleSheet("background-color: transparent;")
        
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        
        # Header
        self.createHeader(content_layout)
        
        # Main content
        self.createMainContent(content_layout)
        
        parent_layout.addWidget(content_widget)
    
    def createHeader(self, parent_layout):
        """Tạo header"""
        header = QFrame()
        header.setFixedHeight(80)
        header.setStyleSheet("""
            QFrame {
                background-color: rgba(30, 30, 30, 0.5);
                border-bottom: 1px solid rgba(255, 255, 255, 0.1);
            }
        """)
        
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(30, 15, 30, 15)
        
        
        header_layout.addStretch()
        
        # Icons
        icons_layout = QHBoxLayout()
        icons_layout.setSpacing(15)
        
        
        # Notifications với badge số đỏ
        self.notify_btn = QPushButton("🔔")
        self.notify_btn.setFixedSize(40, 40)
        self.notify_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.notify_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(255, 255, 255, 0.1);
                border: none;
                border-radius: 20px;
                font-size: 18px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.2);
                color: yellow;
            }
        """)
        
        # Badge số đỏ
        self.notify_badge = QLabel("", self.notify_btn)
        self.notify_badge.setStyleSheet("""
            QLabel {
                background-color: red;
                color: white;
                border-radius: 8px;
                font-size: 10px;
                padding: 1px 4px;
                font-weight: bold;
            }
        """)
        self.notify_badge.move(22, 0)   # vị trí góc trên phải của nút chuông
        self.notify_badge.hide()        # mặc định ẩn
        
        self.notify_btn.clicked.connect(self.show_notifications)
        icons_layout.addWidget(self.notify_btn)
        
        
        
        header_layout.addLayout(icons_layout)
        parent_layout.addWidget(header)
    
    def createMainContent(self, parent_layout):
        """Tạo nội dung chính"""
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QScrollBar:vertical {
                background-color: rgba(255, 255, 255, 0.1);
                width: 12px;
                border-radius: 6px;
            }
            QScrollBar::handle:vertical {
                background-color: rgba(255, 255, 255, 0.3);
                border-radius: 6px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: rgba(255, 255, 255, 0.5);
            }
        """)
        
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setContentsMargins(30, 30, 30, 30)
        scroll_layout.setSpacing(30)
        
        # Featured Game Banner
        self.createFeaturedBanner(scroll_layout)
        
        # Recommended Games
        self.createRecommendedSection(scroll_layout)
        
        scroll_area.setWidget(scroll_widget)
        parent_layout.addWidget(scroll_area)
    
    def createFeaturedBanner(self, parent_layout):
        """Tạo banner game featured"""
        banner = QFrame()
        banner.setFixedHeight(350)
        banner.setStyleSheet("""
            QFrame {
                background-color: rgba(0,0,0,0.25);
                border-radius: 20px;
                border: 2px solid rgba(255, 255, 255, 0.1);
            }
        """)
        
        banner_layout = QVBoxLayout(banner)
        banner_layout.setContentsMargins(0, 0, 0, 0)
        
        # Paths cho ảnh slide
        base_dir = os.path.dirname(os.path.abspath(__file__))
        cobble_img = os.path.join(base_dir, "assets", "cobblemon.png")
        pixel_candidate = os.path.join(base_dir, "assets", "pixelmon.png")
        pixel_img = pixel_candidate if os.path.exists(pixel_candidate) else cobble_img
        cobbleverse_img = os.path.join(base_dir, "assets", "cobbleverse.png")
        
        # Stack các slide
        self.banner_stack = QStackedWidget()
        self.banner_stack.setStyleSheet("QStackedWidget { border-radius: 18px; }")
        
        # Helper tạo slide
        def build_slide(title_text, tag_list, image_path):
            slide = QFrame()
            slide.setStyleSheet("""
                QFrame {
                    border-radius: 18px;
                    border: 1px solid rgba(255, 255, 255, 0.1);
                }
            """)
            
            slide_layout = QVBoxLayout(slide)
            slide_layout.setContentsMargins(40, 30, 40, 30)
            slide_layout.setSpacing(10)
            
            # Background image bằng stylesheet
            if os.path.exists(image_path):
                url_path = image_path.replace('\\', '/')
                slide.setStyleSheet(f"""
                    QFrame {{
                        background-image: url('{url_path}');
                        background-position: center;
                        background-repeat: no-repeat;
                        background-origin: content;
                        border-radius: 18px;
                        border: 1px solid rgba(255, 255, 255, 0.1);
                    }}
                """)
            else:
                slide.setStyleSheet("""
                    QFrame {
                        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                            stop:0 rgba(44, 62, 80, 0.9),
                            stop:0.5 rgba(52, 152, 219, 0.7),
                            stop:1 rgba(155, 89, 182, 0.8));
                        border-radius: 18px;
                        border: 1px solid rgba(255, 255, 255, 0.1);
                    }
                """)
            
            # Overlay tối để chữ nổi bật
            overlay = QWidget()
            overlay.setStyleSheet("background-color: rgba(0,0,0,0.25); border-radius: 18px;")
            overlay_layout = QVBoxLayout(overlay)
            overlay_layout.setContentsMargins(40, 30, 40, 30)
            overlay_layout.setSpacing(12)
            
            title_label = QLabel(title_text)
            title_label.setStyleSheet("""
                QLabel {
                    color: white;
                    font-size: 36px;
                    font-weight: bold;
                    background: transparent;
                }
            """)
            overlay_layout.addWidget(title_label)
            
            tags_layout = QHBoxLayout()
            for tag in tag_list:
                tag_btn = QPushButton(tag)
                tag_btn.setStyleSheet("""
                    QPushButton {
                        background-color: rgba(255, 255, 255, 0.2);
                        color: white;
                        border: 1px solid rgba(255, 255, 255, 0.3);
                        border-radius: 15px;
                        padding: 8px 16px;
                        font-size: 12px;
                        margin-right: 10px;
                    }
                    QPushButton:hover {
                        background-color: rgba(255, 255, 255, 0.3);
                    }
                """)
                tag_btn.setFixedHeight(30)
                tags_layout.addWidget(tag_btn)
            tags_layout.addStretch()
            overlay_layout.addLayout(tags_layout)
            overlay_layout.addStretch()

            # Gradient footer để text/nút nổi bật
            footer = QFrame()
            footer.setStyleSheet("""
                QFrame {
                    border-radius: 0px 0px 18px 18px;
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 rgba(0,0,0,0.0),
                        stop:1 rgba(0,0,0,0.6));
                }
            """)
            footer_layout = QHBoxLayout(footer)
            footer_layout.setContentsMargins(24, 12, 24, 16)
            footer_layout.setSpacing(12)
            footer_layout.addStretch()
            price_btn = QPushButton("Online")
            price_btn.setStyleSheet("""
                QPushButton {
                    background-color: #2ecc71;
                    color: white;
                    border: none;
                    border-radius: 12px;
                    padding: 6px 14px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #27ae60;
                }
            """)
            footer_layout.addWidget(price_btn)
            overlay_layout.addWidget(footer)
            
            container = QVBoxLayout()
            container.setContentsMargins(0, 0, 0, 0)
            container.setSpacing(0)
            
            # đặt overlay lên slide
            base = QVBoxLayout()
            base.setContentsMargins(0, 0, 0, 0)
            base.setSpacing(0)
            base.addWidget(overlay)
            slide.setLayout(base)
            
            return slide
        
        # Tạo hai slide: Cobblemon và Pixelmon
        cobble_slide = build_slide("Harry Cobblemon 2.0",
                                   ["Phiêu lưu", "Chơi online", "Nhập vai"],
                                   cobble_img)
        pixel_slide = build_slide("Pixelmon Reforged",
                                  ["Pokemon", "Mod", "Adventure", "Survival"],
                                  pixel_img)
        
        self.banner_stack.addWidget(cobble_slide)
        self.banner_stack.addWidget(pixel_slide)
        cobbleverse_slide = build_slide("Harry Cobbleverse",
                                        ["Phiêu lưu", "Pokemon", "Multiplayer"],
                                        cobbleverse_img)
        self.banner_stack.addWidget(cobbleverse_slide)
        
        # Khu vực chứa stack và thanh dưới (dots)
        outer = QVBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self.banner_stack)
        
        # Hàng dưới: chấm điều hướng căn trái, nhãn giá căn phải
        bottom_bar = QHBoxLayout()
        bottom_bar.setContentsMargins(40, 10, 40, 20)
        
        self.banner_dots = []
        dots_wrap = QHBoxLayout()
        dots_wrap.setSpacing(10)
        total = self.banner_stack.count()
        for i in range(total):
            dot = QLabel()
            size = 12 if i != 0 else 14
            color = "rgba(255,255,255,0.6)" if i != 0 else "#00ffcc"
            dot.setFixedSize(size, size)
            dot.setStyleSheet(f"""
                QLabel {{
                    background-color: {color};
                    border-radius: {size//2}px;
                }}
            """)
            self.banner_dots.append(dot)
            dots_wrap.addWidget(dot)
        bottom_bar.addLayout(dots_wrap)
        bottom_bar.addStretch()
        
        # Nhãn giá chung
        price_label_global = QLabel("Online")
        price_label_global.setStyleSheet("""
            QLabel {
                color: #27ae60;
                font-size: 24px;
                font-weight: bold;
                background: transparent;
            }
        """)
        bottom_bar.addWidget(price_label_global)
        
        outer.addLayout(bottom_bar)
        
        banner_layout.addLayout(outer)
        parent_layout.addWidget(banner)
        
        # Khi chuyển slide, cập nhật chấm
        self.banner_stack.currentChanged.connect(self.updateBannerDots)
        
        # Lưu số slide
        self._banner_total = total
    
    def createRecommendedSection(self, parent_layout):
        """Tạo phần đề xuất games"""
        # Section header
        header_layout = QHBoxLayout()
        
        section_title = QLabel("ĐỀ XUẤT CHO BẠN ")
        section_title.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 20px;
                font-weight: bold;
                background: transparent;
            }
        """)
        header_layout.addWidget(section_title)
        
        header_layout.addStretch()
        
        view_all_btn = QPushButton("Xem tất cả")
        view_all_btn.setStyleSheet("""
            QPushButton {
                color: rgba(255, 255, 255, 0.7);
                background: transparent;
                border: none;
                font-size: 14px;
            }
            QPushButton:hover {
                color: white;
            }
        """)
        header_layout.addWidget(view_all_btn)
        
        parent_layout.addLayout(header_layout)
        
        # Games row in a horizontal scroll area (keeps cards on one row)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        games_container = QWidget()
        games_container.setStyleSheet("background-color: transparent;")
        games_layout = QHBoxLayout(games_container)
        games_layout.setSpacing(20)
        games_layout.setContentsMargins(10, 20, 10, 0)
        
        # Cobblemon card với background ảnh
        cobblemon_card = GameCard(
            "Harry Cobblemon", 
            "Phiêu lưu • Pokemon • RPG • Multiplayer",
            "1.21.1",
            bg_image=asset_url("assets/cobblemonsmall.png")
        )
        cobblemon_card.install_clicked.connect(self.installGame)
        self.all_game_cards.append(cobblemon_card)
        games_layout.addWidget(cobblemon_card)
        
        # Pixelmon card với background ảnh
        pixelmon_card = GameCard(
            "Harry Pixelmon",
            "Pokemon • Mod • Adventure • Survival", 
            "1.16.5",
            bg_image=asset_url("assets/pixelmonsmall.png")
        )
        pixelmon_card.install_clicked.connect(self.installGame)
        self.all_game_cards.append(pixelmon_card)
        games_layout.addWidget(pixelmon_card)

        # Cobbleverse card với background ảnh
        cobbleverse_card = GameCard(
            "Harry Cobbleverse",
            "Phiêu lưu • Pokemon • Multiplayer",
            "1.21.1",
            bg_image=asset_url("assets/cobbleversesmall.png")
        )
        cobbleverse_card.install_clicked.connect(self.installGame)
        self.all_game_cards.append(cobbleverse_card)
        games_layout.addWidget(cobbleverse_card)
        
        # Áp dụng trạng thái thông minh cho tất cả card
        self.refresh_all_card_states()

        games_layout.addStretch()
        scroll.setWidget(games_container)
        parent_layout.addWidget(scroll)
    
    def setupAnimations(self):
        """Thiết lập animations"""
        pass
    
    def _db_path(self):
        """Đường dẫn file database local - lưu vào AppData để persistent"""
        appdata = os.getenv("APPDATA") or os.path.expanduser("~")
        base = os.path.join(appdata, "CobblemonInstaller")
        os.makedirs(base, exist_ok=True)
        return os.path.join(base, "installed_games.json")

    def load_install_db(self) -> dict:
        """Load database từ file JSON"""
        p = self._db_path()
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def save_install_db(self, data: dict):
        """Lưu database vào file JSON"""
        with open(self._db_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def fetch_remote_metadata(self, url: str, timeout: int = 7):
        """
        Trả về tuple (ok, size:int|0, last_modified:str|""), dùng HEAD.
        Nếu server không hỗ trợ HEAD, thử GET với Range: bytes=0-0 để tránh tải toàn bộ.
        """
        try:
            # Thử HEAD trước
            req = Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0", "Cache-Control": "no-cache"})
            with urlopen(req, timeout=timeout) as r:
                size = int(r.headers.get("Content-Length", 0))
                lm = r.headers.get("Last-Modified", "") or ""
                return True, size, lm
        except Exception:
            # fallback Range GET 1 byte
            try:
                req = Request(url, headers={"User-Agent": "Mozilla/5.0", "Range": "bytes=0-0", "Cache-Control": "no-cache"})
                with urlopen(req, timeout=timeout) as r:
                    size = int(r.headers.get("Content-Length", 0))
                    lm = r.headers.get("Last-Modified", "") or ""
                    return True, size, lm
            except Exception:
                return False, 0, ""

    def get_game_state(self, game_name: str) -> str:
        """
        Trả về: "install" | "installed" | "update"
        - install: chưa cài (thiếu thư mục install_dir)
        - update: đã cài và metadata server khác DB local
        - installed: đã cài và metadata trùng
        """
        cfg = self.game_configs[game_name]
        if not os.path.exists(cfg["install_dir"]):
            return "install"

        db = self.load_install_db()
        local = db.get(game_name, {})
        ok, size, _ = self.fetch_remote_metadata(cfg["url"])

        if not ok:
            # Không kiểm tra được — coi như "installed" để không khóa người dùng
            return "installed"

        # Chỉ so sánh size - đáng tin cậy nhất
        if local.get("size") != size:
            return "update"

        return "installed"

    def validate_url(self, url: str) -> bool:
        """Kiểm tra link tải có hoạt động không"""
        try:
            req = Request(url, headers={'User-Agent': 'Mozilla/5.0'}, method="HEAD")
            with urlopen(req) as resp:
                return resp.status == 200
        except Exception:
            return False
    
    
    # Removed handleSearch: search is now only for in-launcher filtering
    
    def nextBannerSlide(self):
        """Chuyển sang slide tiếp theo của banner"""
        if not hasattr(self, 'banner_stack'):
            return
        idx = self.banner_stack.currentIndex()
        nxt = (idx + 1) % self.banner_stack.count()
        self.banner_stack.setCurrentIndex(nxt)
    
    def updateBannerDots(self, index):
        """Cập nhật trạng thái chấm điều hướng theo slide hiện tại"""
        if not hasattr(self, 'banner_dots'):
            return
        for i, dot in enumerate(self.banner_dots):
            size = 14 if i == index else 12
            color = "#00ffcc" if i == index else "rgba(255,255,255,0.6)"
            dot.setFixedSize(size, size)
            dot.setStyleSheet(f"""
                QLabel {{
                    background-color: {color};
                    border-radius: {size//2}px;
                }}
            """)
    
    def installGame(self, game_name):
        """Xử lý cài đặt game thông minh"""
        if self.download_thread and self.download_thread.isRunning():
            QMessageBox.information(self, "Thông báo", "Đang có một game khác đang được tải xuống!")
            return
        
        state = self.get_game_state(game_name)
        
        if state == "install":
            self.start_download_and_install(game_name)
        elif state == "update":
            reply = QMessageBox.question(self, "Xác nhận", 
                f"Bạn có muốn cập nhật {game_name}?\n\n"
                "Bản cũ sẽ được xóa và thay thế bằng bản mới.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                # Xóa folder cũ
                cfg = self.game_configs[game_name]
                if os.path.exists(cfg["install_dir"]):
                    shutil.rmtree(cfg["install_dir"], ignore_errors=True)
                self.start_download_and_install(game_name)
        elif state == "installed":
            reply = QMessageBox.question(self, "Xác nhận", 
                f"Bạn có muốn xóa {game_name}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.uninstall_game(game_name)
    
    def start_download_and_install(self, game_name: str):
        """Bắt đầu tải và cài đặt game"""
        cfg = self.game_configs[game_name]
        ok, size, lm = self.fetch_remote_metadata(cfg["url"])
        if not ok or size == 0:
            QMessageBox.warning(self, "Thông báo", f"Link tải {game_name} chưa khả dụng.\nVui lòng chờ admin cập nhật!")
            return
        
        # Mở ProgressDialog + chạy thread tải/giải nén
        self.progress_dialog = ProgressDialog(self)
        self.progress_dialog.show()
        self.download_thread = GenericDownloadThread(cfg["url"], cfg["install_dir"], cfg["zip_name"])
        self.download_thread.progress_updated.connect(self.progress_dialog.update_progress)
        self.download_thread.status_updated.connect(self.progress_dialog.update_status)
        self.download_thread.finished.connect(lambda ok2: self.on_install_finished(game_name, ok2, size, lm))
        self.progress_dialog.cancel_btn.clicked.connect(self.cancelDownload)
        self.download_thread.start()
    
    def on_install_finished(self, game_name: str, success: bool, size: int, lm: str):
        """Xử lý khi cài đặt hoàn thành"""
        if self.progress_dialog:
            self.progress_dialog.close()
        if not success:
            QMessageBox.critical(self, "Lỗi", f"Cài đặt {game_name} thất bại!")
            return
        
        # Lưu DB chỉ với size - đáng tin cậy nhất
        db = self.load_install_db()
        cfg = self.game_configs[game_name]
        db[game_name] = {
            "url": cfg["url"],   # link tải
            "size": size         # Content-Length zip
        }
        self.save_install_db(db)
        
        # 🔥 Refresh nút ngay lập tức
        self.refresh_all_card_states()
        QApplication.processEvents()   # ép Qt redraw UI
        
        QMessageBox.information(self, "Hoàn tất", f"{game_name} đã cài đặt xong.")
    
    def uninstall_game(self, game_name: str):
        """Xóa game"""
        cfg = self.game_configs[game_name]
        if os.path.exists(cfg["install_dir"]):
            shutil.rmtree(cfg["install_dir"], ignore_errors=True)
        db = self.load_install_db()
        if game_name in db:
            del db[game_name]
            self.save_install_db(db)
        
        # 🔥 Refresh nút ngay lập tức
        self.refresh_all_card_states()
        QApplication.processEvents()   # ép Qt redraw UI
        
        QMessageBox.information(self, "Đã xóa", f"Đã xóa {game_name}.")
    
    def refresh_all_card_states(self):
        """Cập nhật trạng thái tất cả card và báo nếu có cập nhật"""
        updates = 0
        for card in getattr(self, "all_game_cards", []):
            state = self.get_game_state(card.title)
            card.apply_state(state)
            if state == "update":
                updates += 1

        # Cập nhật badge số đỏ
        if updates > 0:
            self.notify_badge.setText(str(updates))
            self.notify_badge.show()
        else:
            self.notify_badge.hide()

        QApplication.processEvents()
    
    def show_notifications(self):
        """Hiển thị dropdown dưới chuông với thông tin cập nhật thực sự"""
        updates = []
        for card in getattr(self, "all_game_cards", []):
            state = self.get_game_state(card.title)
            if state == "update":
                updates.append(f"{card.title} có bản cập nhật mới!")

        # Nếu không có update, nhưng có game đã cài → báo đã up-to-date
        if not updates:
            db = self.load_install_db()
            if db:
                updates = ["Tất cả game đã cập nhật mới nhất 🎉"]
            else:
                updates = ["Bạn chưa cài game nào."]

        # Tạo popup
        popup = NotificationPopup(self, updates)
        btn_pos = self.notify_btn.mapToGlobal(self.notify_btn.rect().bottomRight())
        popup.move(btn_pos.x() - popup.width(), btn_pos.y() + 5)
        popup.show()
        self._notif_popup = popup
    
    def installCobblemon(self):
        """Cài đặt Cobblemon thực tế"""
        cfg = self.game_configs["Harry Cobblemon"]
        ok, size, lm = self.fetch_remote_metadata(cfg["url"])
        if not ok or size == 0:
            QMessageBox.warning(self, "Lỗi", "Link tải Harry Cobblemon chưa khả dụng.\nVui lòng chờ admin cập nhật!")
            return

        reply = QMessageBox.question(self, "Xác nhận", 
            "Bạn có muốn cài đặt Harry Cobblemon?\n\n"
            "Game sẽ được cài đặt vào thư mục Minecraft của bạn.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            # Tạo dialog tiến trình
            self.progress_dialog = ProgressDialog(self)
            self.progress_dialog.show()
            
            # Tạo thread download
            self.download_thread = GenericDownloadThread(cfg["url"], cfg["install_dir"], cfg["zip_name"])
            self.download_thread.progress_updated.connect(self.progress_dialog.update_progress)
            self.download_thread.status_updated.connect(self.progress_dialog.update_status)
            self.download_thread.finished.connect(lambda ok: self.on_install_finished("Harry Cobblemon", ok, size, lm))
            self.progress_dialog.cancel_btn.clicked.connect(self.cancelDownload)
            
            self.download_thread.start()
    
    def installPixelmon(self):
        """Cài đặt Pixelmon thực tế"""
        cfg = self.game_configs["Harry Pixelmon"]
        ok, size, lm = self.fetch_remote_metadata(cfg["url"])
        if not ok or size == 0:
            QMessageBox.warning(self, "Lỗi", "Link tải Harry Pixelmon chưa khả dụng.\nVui lòng chờ admin cập nhật!")
            return

        reply = QMessageBox.question(self, "Xác nhận",
            "Bạn có muốn cài đặt Harry Pixelmon?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            self.progress_dialog = ProgressDialog(self)
            self.progress_dialog.show()
            
            self.download_thread = GenericDownloadThread(cfg["url"], cfg["install_dir"], cfg["zip_name"])
            self.download_thread.progress_updated.connect(self.progress_dialog.update_progress)
            self.download_thread.status_updated.connect(self.progress_dialog.update_status)
            self.download_thread.finished.connect(lambda ok: self.on_install_finished("Harry Pixelmon", ok, size, lm))
            self.progress_dialog.cancel_btn.clicked.connect(self.cancelDownload)
            
            self.download_thread.start()
    
    def installCobbleverse(self):
        """Cài đặt Cobbleverse thực tế"""
        cfg = self.game_configs["Harry Cobbleverse"]
        ok, size, lm = self.fetch_remote_metadata(cfg["url"])
        if not ok or size == 0:
            QMessageBox.warning(self, "Lỗi", "Link tải Harry Cobbleverse chưa khả dụng.\nVui lòng chờ admin cập nhật!")
            return

        reply = QMessageBox.question(self, "Xác nhận",
            "Bạn có muốn cài đặt Harry Cobbleverse?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            self.progress_dialog = ProgressDialog(self)
            self.progress_dialog.show()
            
            self.download_thread = GenericDownloadThread(cfg["url"], cfg["install_dir"], cfg["zip_name"])
            self.download_thread.progress_updated.connect(self.progress_dialog.update_progress)
            self.download_thread.status_updated.connect(self.progress_dialog.update_status)
            self.download_thread.finished.connect(lambda ok: self.on_install_finished("Harry Cobbleverse", ok, size, lm))
            self.progress_dialog.cancel_btn.clicked.connect(self.cancelDownload)
            
            self.download_thread.start()
    
    def cancelDownload(self):
        """Hủy download"""
        if self.download_thread:
            self.download_thread.stop()
            self.download_thread.quit()
            self.download_thread.wait()
        
        if self.progress_dialog:
            self.progress_dialog.close()
            self.progress_dialog = None
    
    def onDownloadFinished(self, success):
        """Xử lý khi download hoàn thành"""
        if self.progress_dialog:
            if success:
                # Delay 2 giây để user đọc thông báo
                QTimer.singleShot(2000, self.progress_dialog.close)
                QMessageBox.information(self, "Thành công", 
                    "Cài đặt hoàn tất!\n\n"
                    "Bạn có thể khởi động game từ Tlauncher Minecraft.")
            else:
                self.progress_dialog.close()
                QMessageBox.critical(self, "Lỗi", "Cài đặt thất bại! Vui lòng thử lại.")
            
        self.download_thread = None
    
    def checkForUpdates(self):
        """Kiểm tra cập nhật"""
        QMessageBox.information(self, "Cập nhật", 
            "Đang chạy phiên bản mới nhất!\n\nPhiên bản: 2.0.5")
    
    def openDiscord(self):
        """Mở Discord"""
        QDesktopServices.openUrl(QUrl("https://mineahihi.net/discord"))

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    # Dark theme
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(53, 53, 53))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.Base, QColor(25, 25, 25))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(53, 53, 53))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(0, 0, 0))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.Text, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.Button, QColor(53, 53, 53))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(255, 0, 0))
    palette.setColor(QPalette.ColorRole.Link, QColor(42, 130, 218))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(42, 130, 218))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(0, 0, 0))
    app.setPalette(palette)
    
    launcher = QHOFGameLauncher()
    launcher.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()