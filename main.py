import sys
import os
import time
import shutil
from PIL import Image
import pytesseract
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import threading

# Importiamo i moduli di Qt (PySide6)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                               QPushButton, QTextEdit, QLabel, QSystemTrayIcon, QMenu, QMessageBox)
from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QAction, QIcon

# --- 1. CONFIGURAZIONE GENERALE ---
USER_HOME = os.path.expanduser("~")

# Percorsi Cartelle
WATCH_FOLDER = os.path.join(USER_HOME, "Pictures", "Screenshots")
DEST_BASE = os.path.join(USER_HOME, "Documents", "SmartScreenshots")

# Percorso Tesseract (VERIFICA CHE SIA CORRETTO!)
TESSERACT_CMD = r'C:\Program Files\Tesseract-OCR\tesseract.exe' 

# Collega Tesseract
try:
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
except Exception as e:
    print(f"ATTENZIONE: Tesseract non è configurato correttamente! Errore: {e}")

# Categorie e Parole Chiave
CATEGORIES = {
    "Finanza": ["euro", "eur", "$", "pagamento", "totale", "banca", "paypal", "fattura", "scontrino", "price"],
    "Codice": ["def ", "import ", "class ", "function", "java", "python", "error", "console", "return", "var "],
    "Social": ["instagram", "facebook", "tiktok", "chat", "messaggio", "profilo", "whatsapp", "telegram"],
    "Lavoro": ["meeting", "zoom", "teams", "progetto", "deadline", "mail", "cliente", "report"],
}

# --- 2. LOGICA DI AVVIO AUTOMATICO (Windows Registry) ---
def toggle_autostart(enable, log_callback=None):
    try:
        import winreg
        
        KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
        APP_NAME = "ScreenSiftPro"

        # Determina il percorso dell'eseguibile (o dello script)
        if getattr(sys, 'frozen', False):
            app_path = sys.executable  # Percorso se compilato (.exe)
        else:
            app_path = os.path.abspath(__file__) # Percorso se lanciato da main.py

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enable:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, app_path)
                if log_callback: log_callback(f"[CONFIG] Avvio automatico ABILITATO: {app_path}")
                return True
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                    if log_callback: log_callback("[CONFIG] Avvio automatico DISABILITATO.")
                    return True
                except FileNotFoundError:
                    # La chiave non c'è, quindi è già disabilitato
                    return True
    except ImportError:
        # winreg non esiste su Linux/macOS
        if log_callback: log_callback("[-] Modulo 'winreg' non trovato (Solo Windows).")
        return False
    except Exception as e:
        if log_callback: log_callback(f"[-] Errore Registro: {e}")
        return False

# --- 3. WORKER & HANDLER (Logica Watchdog/OCR) ---

class WorkerThread(QThread):
    log_signal = Signal(str)
    
    # ... (Il resto della classe WorkerThread è identica)
    # ... (Il resto della classe ScreenHandler è identica)
    # ...

    def __init__(self):
        super().__init__()
        self.is_running = True
        self.observer = None

    def run(self):
        if not os.path.exists(WATCH_FOLDER): os.makedirs(WATCH_FOLDER)
        if not os.path.exists(DEST_BASE): os.makedirs(DEST_BASE)

        self.observer = Observer()
        event_handler = ScreenHandler(self.log_signal)
        self.observer.schedule(event_handler, WATCH_FOLDER, recursive=False)
        self.observer.start()
        
        self.log_signal.emit(f"[STARTED] Monitoraggio attivo su: {WATCH_FOLDER}")
        
        while self.is_running:
            time.sleep(1)
        
        self.observer.stop()
        self.observer.join()
        self.log_signal.emit("[STOPPED] Monitoraggio fermato.")

    def stop(self):
        self.is_running = False

class ScreenHandler(FileSystemEventHandler):
    def __init__(self, signal):
        self.signal = signal

    def on_created(self, event):
        if event.is_directory: return
        time.sleep(1)
        if event.src_path.lower().endswith(('.png', '.jpg', '.jpeg')):
            self.signal.emit(f"[+] Rilevato: {os.path.basename(event.src_path)}")
            self.process_image(event.src_path)

    def process_image(self, filepath):
        try:
            self.signal.emit("    > Analisi OCR in corso...")
            text = pytesseract.image_to_string(Image.open(filepath)).lower()
            
            moved = False
            for category, keywords in CATEGORIES.items():
                if any(k in text for k in keywords):
                    self.move_file(filepath, category)
                    moved = True
                    break
            if not moved:
                self.move_file(filepath, "Unsorted")
        except Exception as e:
            self.signal.emit(f"[-] Errore OCR: {e}")

    def move_file(self, src, category):
        dest_dir = os.path.join(DEST_BASE, category)
        if not os.path.exists(dest_dir): os.makedirs(dest_dir)
        
        filename = os.path.basename(src)
        dest_path = os.path.join(dest_dir, filename)
        
        counter = 1
        base, ext = os.path.splitext(filename)
        while os.path.exists(dest_path):
            dest_path = os.path.join(dest_dir, f"{base}_{counter}{ext}")
            counter += 1
            
        shutil.move(src, dest_path)
        self.signal.emit(f"    --> SPOSTATO IN: {category}")


# --- 4. INTERFACCIA GRAFICA (GUI) ---
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ScreenSift Pro")
        self.resize(650, 500)
        
        self.setStyleSheet("""
            /* Ometto CSS per brevità, usa lo stile Dark Mode fornito precedentemente */
        """)

        central_widget = QWidget()
        layout = QVBoxLayout()
        self.label = QLabel("ScreenSift Organizer - OCR Attivo")
        self.label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.label)
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.append("Benvenuto. Premi AVVIA per iniziare.")
        layout.addWidget(self.log_box)

        # Contenitore per i bottoni
        btn_container = QWidget()
        btn_layout = QVBoxLayout(btn_container)
        
        # Bottone Avvio/Stop
        self.btn_action = QPushButton("AVVIA MONITORAGGIO")
        self.btn_action.clicked.connect(self.toggle_monitoring)
        btn_layout.addWidget(self.btn_action)

        # Bottone Avvio Automatico (NUOVO)
        self.btn_autostart = QPushButton("Abilita Avvio Automatico (Windows)")
        self.btn_autostart.clicked.connect(self.handle_autostart)
        btn_layout.addWidget(self.btn_autostart)

        # Bottone Cartella
        self.btn_folder = QPushButton("APRI CARTELLA OUTPUT")
        self.btn_folder.clicked.connect(self.open_output_folder)
        btn_layout.addWidget(self.btn_folder)

        layout.addWidget(btn_container)
        
        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)
        self.worker = None

        self.init_tray_icon()
        
    def init_tray_icon(self):
        # Ometto la logica completa della tray per brevità, è identica alla versione precedente.
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(self.style().standardIcon(self.style().StandardPixmap.SP_ComputerIcon))
        tray_menu = QMenu()
        show_action = QAction("Apri ScreenSift", self)
        show_action.triggered.connect(self.show)
        quit_action = QAction("Esci definitivamente", self)
        quit_action.triggered.connect(self.force_quit)
        tray_menu.addAction(show_action)
        tray_menu.addAction(quit_action)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.show()
        self.tray_icon.activated.connect(self.on_tray_click)

    # --- NUOVO METODO PER AVVIO AUTOMATICO ---
    def handle_autostart(self):
        # Controlliamo lo stato attuale della chiave (semplificato)
        if toggle_autostart(True, self.log_box.append):
            QMessageBox.information(self, "Successo", "Avvio automatico abilitato! Riavvia il PC per testare.")
        else:
            QMessageBox.warning(self, "Errore", "Impossibile scrivere nel Registro. Controlla i permessi o il sistema operativo.")


    # --- METODI ESISTENTI (Invariati) ---
    def toggle_monitoring(self):
        if self.worker is None:
            self.worker = WorkerThread()
            self.worker.log_signal.connect(self.update_log)
            self.worker.start()
            self.btn_action.setText("FERMA MONITORAGGIO")
            self.btn_action.setObjectName("StopBtn") 
            self.btn_action.setStyleSheet(self.btn_action.styleSheet()) 
        else:
            self.worker.stop()
            self.worker.wait()
            self.worker = None
            self.btn_action.setText("AVVIA MONITORAGGIO")
            self.btn_action.setObjectName("")
            self.btn_action.setStyleSheet(self.btn_action.styleSheet())

    def update_log(self, text):
        self.log_box.append(text)
    
    def open_output_folder(self):
        if os.path.exists(DEST_BASE):
            os.startfile(DEST_BASE)
        else:
            self.log_box.append("[-] Cartella output non ancora creata.")

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
            self.hide()
            self.tray_icon.showMessage("ScreenSift", "L'app è ancora attiva qui sotto!", QSystemTrayIcon.Information, 2000)
        else:
            event.accept()

    def force_quit(self):
        if self.worker:
            self.worker.stop()
        QApplication.instance().quit()

    def on_tray_click(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.show()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setWindowIcon(app.style().standardIcon(app.style().StandardPixmap.SP_ComputerIcon))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())