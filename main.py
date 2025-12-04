import sys
import os
import time
import shutil
from PIL import Image
import pytesseract
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# Importiamo i moduli di Qt (PySide6)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                               QPushButton, QTextEdit, QLabel, QSystemTrayIcon, QMenu, QMessageBox)
from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QAction, QIcon

# --- 1. CONFIGURAZIONE ---
USER_HOME = os.path.expanduser("~")

# Percorsi Cartelle
WATCH_FOLDER = os.path.join(USER_HOME, "Pictures", "Screenshots")
DEST_BASE = os.path.join(USER_HOME, "Documents", "SmartScreenshots")

# Percorso Tesseract (VERIFICA CHE SIA CORRETTO SUL TUO PC)
TESSERACT_CMD = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Collega Tesseract
pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

# Categorie e Parole Chiave
CATEGORIES = {
    "Finanza": ["euro", "eur", "$", "pagamento", "totale", "banca", "paypal", "fattura", "scontrino", "price"],
    "Codice": ["def ", "import ", "class ", "function", "java", "python", "error", "console", "return", "var "],
    "Social": ["instagram", "facebook", "tiktok", "chat", "messaggio", "profilo", "whatsapp", "telegram"],
    "Lavoro": ["meeting", "zoom", "teams", "progetto", "deadline", "mail", "cliente", "report"],
}

# --- 2. IL WORKER (IL MOTORE IN BACKGROUND) ---
class WorkerThread(QThread):
    log_signal = Signal(str) # Canale per inviare messaggi alla GUI

    def __init__(self):
        super().__init__()
        self.is_running = True
        self.observer = None

    def run(self):
        # Crea le cartelle se non esistono
        if not os.path.exists(WATCH_FOLDER): os.makedirs(WATCH_FOLDER)
        if not os.path.exists(DEST_BASE): os.makedirs(DEST_BASE)

        self.observer = Observer()
        event_handler = ScreenHandler(self.log_signal)
        self.observer.schedule(event_handler, WATCH_FOLDER, recursive=False)
        self.observer.start()
        
        self.log_signal.emit(f"[STARTED] Monitoraggio attivo su: {WATCH_FOLDER}")
        
        # Mantieni il thread vivo finché non viene fermato
        while self.is_running:
            time.sleep(1)
        
        self.observer.stop()
        self.observer.join()
        self.log_signal.emit("[STOPPED] Monitoraggio fermato.")

    def stop(self):
        self.is_running = False

# --- 3. GESTORE EVENTI FILE ---
class ScreenHandler(FileSystemEventHandler):
    def __init__(self, signal):
        self.signal = signal

    def on_created(self, event):
        if event.is_directory: return
        
        # Aspetta che il file sia scritto completamente
        time.sleep(1)
        
        filename = event.src_path
        if filename.lower().endswith(('.png', '.jpg', '.jpeg')):
            self.signal.emit(f"[+] Rilevato: {os.path.basename(filename)}")
            self.process_image(filename)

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
        
        # Gestione duplicati (rinomina se esiste già)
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
        
        # Stile CSS "Dark Mode"
        self.setStyleSheet("""
            QMainWindow { background-color: #2b2b2b; }
            QLabel { color: #ffffff; font-size: 16px; font-weight: bold; margin: 10px; }
            QTextEdit { background-color: #1e1e1e; color: #00ff00; font-family: Consolas; border: 1px solid #444; font-size: 12px; }
            QPushButton { background-color: #007acc; color: white; padding: 12px; border-radius: 6px; font-weight: bold; font-size: 14px; }
            QPushButton:hover { background-color: #005f9e; }
            QPushButton#StopBtn { background-color: #cc0000; }
            QPushButton#StopBtn:hover { background-color: #9e0000; }
        """)

        # Layout
        central_widget = QWidget()
        layout = QVBoxLayout()
        
        self.label = QLabel("ScreenSift Organizer - OCR Attivo")
        self.label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.label)

        # Log Box
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.append("Benvenuto. Premi AVVIA per iniziare.")
        layout.addWidget(self.log_box)

        # Pulsante Avvio/Stop
        self.btn_action = QPushButton("AVVIA MONITORAGGIO")
        self.btn_action.clicked.connect(self.toggle_monitoring)
        layout.addWidget(self.btn_action)

        # Pulsante Cartella
        self.btn_folder = QPushButton("APRI CARTELLA OUTPUT")
        self.btn_folder.clicked.connect(self.open_output_folder)
        layout.addWidget(self.btn_folder)

        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)

        # Inizializzazione variabili
        self.worker = None

        # Configurazione System Tray Icon
        self.init_tray_icon()

    def init_tray_icon(self):
        self.tray_icon = QSystemTrayIcon(self)
        # Usa icona di sistema standard
        self.tray_icon.setIcon(self.style().standardIcon(self.style().StandardPixmap.SP_ComputerIcon))
        
        # Menu tasto destro icona
        tray_menu = QMenu()
        show_action = QAction("Apri ScreenSift", self)
        show_action.triggered.connect(self.show)
        
        quit_action = QAction("Esci definitivamente", self)
        quit_action.triggered.connect(self.force_quit)
        
        tray_menu.addAction(show_action)
        tray_menu.addAction(quit_action)
        
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.show()
        
        # Se clicchi due volte l'icona, riapri la finestra
        self.tray_icon.activated.connect(self.on_tray_click)

    def on_tray_click(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.show()

    def toggle_monitoring(self):
        if self.worker is None:
            # START
            self.worker = WorkerThread()
            self.worker.log_signal.connect(self.update_log)
            self.worker.start()
            
            # Cambio grafica bottone
            self.btn_action.setText("FERMA MONITORAGGIO")
            self.btn_action.setObjectName("StopBtn") 
            self.btn_action.setStyleSheet(self.btn_action.styleSheet()) 
        else:
            # STOP
            self.worker.stop()
            # Non aspettiamo .wait() qui per non freezare la UI, il thread morirà da solo
            self.worker = None
            
            self.btn_action.setText("AVVIA MONITORAGGIO")
            self.btn_action.setObjectName("")
            self.btn_action.setStyleSheet(self.btn_action.styleSheet())
            self.log_box.append("[INFO] Arresto richiesto...")

    def update_log(self, text):
        self.log_box.append(text)

    def open_output_folder(self):
        if os.path.exists(DEST_BASE):
            os.startfile(DEST_BASE)
        else:
            self.log_box.append("[-] Cartella output non ancora creata.")

    # --- LOGICA DI CHIUSURA (La parte che hai chiesto) ---
    def closeEvent(self, event):
        if self.worker is not None:
            # Se sta lavorando, nascondi nella tray
            event.ignore()
            self.hide()
            self.tray_icon.showMessage(
                "ScreenSift",
                "L'app è ancora attiva qui sotto!",
                QSystemTrayIcon.Information,
                2000
            )
        else:
            # Se è fermo, chiudi tutto
            event.accept()

    def force_quit(self):
        # Chiamato dal menu della tray icon "Esci"
        if self.worker:
            self.worker.stop()
        QApplication.instance().quit()

# --- 5. MAIN ---
if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # Imposta icona applicazione (opzionale, usa quella di sistema per ora)
    app.setWindowIcon(app.style().standardIcon(app.style().StandardPixmap.SP_ComputerIcon))
    
    window = MainWindow()
    window.show()
    sys.exit(app.exec())