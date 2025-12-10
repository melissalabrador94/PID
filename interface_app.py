"""
interface_app.py
Interfaz PyQt5 para monitoreo de trazos 3D.
Requisitos: PyQt5, qdarkstyle (opcional), pyqtgraph, opencv-python, numpy
Guardar como: interface_app.py
Ejecutar: python interface_app.py
"""

import sys
import time
import platform
import csv
from collections import deque

import cv2
import numpy as np

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QVBoxLayout,
    QHBoxLayout, QListWidget, QMessageBox, QFileDialog, QStatusBar
)
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QImage, QPixmap, QIcon

# Theme (opcional)
try:
    import qdarkstyle
    QDARK_INSTALLED = True
except Exception:
    QDARK_INSTALLED = False

# Graphs (opcional)
try:
    import pyqtgraph as pg
    PG_INSTALLED = True
except Exception:
    PG_INSTALLED = False

# Sound (simple beep)
if platform.system() == "Windows":
    try:
        import winsound
    except Exception:
        winsound = None
else:
    winsound = None

# Tus módulos (deben existir en la misma carpeta)
import image_processing
import trace_analysis
import error_detection
# NOTA: no usar camera_module.start_camera() en la GUI (evita ventanas separadas)

# -------------------------
# Helper beep (controlado)
# -------------------------
def beep_alert():
    try:
        if platform.system() == "Windows" and winsound is not None:
            winsound.Beep(1000, 200)
        else:
            # terminal bell fallback
            print("\a", end="", flush=True)
    except Exception:
        pass

# -------------------------
# Main window
# -------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Monitoreo de Trazos 3D — GUI")
        self.setGeometry(60, 30, 1280, 780)
        self.setWindowIcon(QIcon())

        # Estado
        self.cap = None
        self.camera_active = False
        self.camera_index = None
        self.timer_interval_ms = 30
        self.timer = QTimer()
        self.timer.timeout.connect(self._update_frame)

        self.log_entries = []
        self.fps_deque = deque(maxlen=30)
        self.last_frame_time = None

        # beep control
        self.last_beep_time = 0.0
        self.prev_warnings = []

        # UI
        self._create_ui()

    def _create_ui(self):
        # Video display
        self.video_label = QLabel("Cámara detenida")
        self.video_label.setFixedSize(880, 660)
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setStyleSheet("background-color: #111; color: #ddd; border: 1px solid #333;")

        # Side widgets
        self.lines_label = QLabel("Líneas detectadas: 0")
        self.status_label = QLabel("Estado: Inactivo")
        self.error_list = QListWidget()
        self.error_list.setFixedWidth(360)

        # Buttons
        self.btn_start = QPushButton("Iniciar Cámara")
        self.btn_start.clicked.connect(self.start_camera)
        self.btn_stop = QPushButton("Detener Cámara")
        self.btn_stop.clicked.connect(self.stop_camera)
        self.btn_capture = QPushButton("Capturar Frame")
        self.btn_capture.clicked.connect(self.capture_frame)
        self.btn_save = QPushButton("Guardar Log")
        self.btn_save.clicked.connect(self.save_log)
        self.btn_exit = QPushButton("Salir")
        self.btn_exit.clicked.connect(self.close)

        # Optional graphs
        if PG_INSTALLED:
            pg.setConfigOptions(antialias=True)
            self.graph_widget = pg.PlotWidget(title="Desviación angular (últimos frames)")
            self.graph_widget.setFixedHeight(180)
            self.graph_curve = self.graph_widget.plot(pen=pg.mkPen('#00FFAA', width=2))
            self.graph_data = deque(maxlen=200)

            self.lines_graph = pg.PlotWidget(title="Líneas detectadas (últimos frames)")
            self.lines_graph.setFixedHeight(120)
            self.lines_curve = self.lines_graph.plot(pen=pg.mkPen('#FFAA00', width=2))
            self.lines_data = deque(maxlen=200)
        else:
            self.graph_widget = None
            self.graph_curve = None
            self.graph_data = deque(maxlen=200)
            self.lines_graph = None
            self.lines_curve = None
            self.lines_data = deque(maxlen=200)

        # Layouts
        right_layout = QVBoxLayout()
        right_layout.addWidget(self.lines_label)
        right_layout.addWidget(self.status_label)
        right_layout.addWidget(self.error_list)
        if self.graph_widget is not None:
            right_layout.addWidget(self.graph_widget)
            right_layout.addWidget(self.lines_graph)

        btn_layout = QHBoxLayout()
        btn_layout.addWidget(self.btn_start)
        btn_layout.addWidget(self.btn_stop)
        btn_layout.addWidget(self.btn_capture)
        btn_layout.addWidget(self.btn_save)
        btn_layout.addWidget(self.btn_exit)
        right_layout.addLayout(btn_layout)

        main_layout = QHBoxLayout()
        main_layout.addWidget(self.video_label)
        main_layout.addLayout(right_layout)

        container = QWidget()
        container.setLayout(main_layout)
        self.setCentralWidget(container)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

    # -------------------------
    # Camera open helper (tries backends)
    # -------------------------
    def _try_open_camera(self, start_index=0, max_index=3):
        backends = []
        if platform.system() == "Windows":
            backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY]
        else:
            backends = [cv2.CAP_ANY]

        for backend in backends:
            for idx in range(start_index, max_index + 1):
                try:
                    cap = cv2.VideoCapture(idx, backend)
                except Exception:
                    cap = cv2.VideoCapture(idx)
                if cap is not None and cap.isOpened():
                    return cap, idx
                else:
                    try:
                        cap.release()
                    except Exception:
                        pass
        return None, None

    # -------------------------
    # Start / stop camera
    # -------------------------
    def start_camera(self):
        if self.camera_active:
            return

        # Try last index first
        if self.camera_index is not None:
            cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW if platform.system()=="Windows" else cv2.CAP_ANY)
            if not (cap is not None and cap.isOpened()):
                try:
                    cap.release()
                except Exception:
                    pass
                cap, idx = self._try_open_camera(0, 3)
            else:
                idx = self.camera_index
        else:
            cap, idx = self._try_open_camera(0, 3)

        if cap is None or not cap.isOpened():
            QMessageBox.critical(self, "Error", "No se pudo acceder a la cámara. Conecta una webcam o prueba otro índice.")
            self.status_bar.showMessage("Error al abrir cámara")
            return

        self.cap = cap
        self.camera_index = idx
        self.camera_active = True
        self.status_label.setText(f"Estado: Activa (cam #{self.camera_index})")
        self.status_label.setStyleSheet("color: #00FF88; font-weight: bold;")
        self.video_label.setText("")
        self.last_frame_time = time.time()
        self.timer.start(self.timer_interval_ms)
        self.status_bar.showMessage(f"Cámara iniciada (index {self.camera_index})")
        print(f"[DEBUG] Cámara abierta en índice {self.camera_index}")

    def stop_camera(self):
        if not self.camera_active:
            return
        self.timer.stop()
        if self.cap:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None
        self.camera_active = False
        self.status_label.setText("Estado: Detenida")
        self.status_label.setStyleSheet("color: #FFA500; font-weight: bold;")
        self.video_label.setText("Cámara detenida")
        self.video_label.setPixmap(QPixmap())
        self.status_bar.showMessage("Cámara detenida")
        print("[DEBUG] Cámara detenida")

    # -------------------------
    # Main per-frame update
    # -------------------------
    def _update_frame(self):
        if not self.camera_active or self.cap is None:
            return

        ret, frame = self.cap.read()
        if not ret or frame is None:
            self.status_bar.showMessage("Frame inválido o cámara desconectada")
            return

        # FPS
        now = time.time()
        if self.last_frame_time:
            dt = now - self.last_frame_time
            self.fps_deque.append(1.0 / dt if dt > 0 else 0)
        self.last_frame_time = now
        fps = float(np.mean(self.fps_deque)) if len(self.fps_deque) > 0 else 0.0
        self.status_bar.showMessage(f"FPS: {fps:.1f}")

        # pipeline: preprocess -> detect -> analyze -> error detect
        try:
            edges = image_processing.preprocess_frame(frame)
            lines = image_processing.detect_lines(edges)
            analysis = trace_analysis.analyze_lines(lines)
        except Exception as e:
            # if processing fails, show message and continue
            self.error_list.addItem(f"Error en procesamiento: {e}")
            lines = None
            analysis = {"count": 0, "angles": []}

        # call error_detection robustly (support both signatures)
        try:
            res = error_detection.detect_trace_errors(lines)
            if isinstance(res, dict):
                errors = res
            else:
                errors = {"warnings": res if res is not None else []}
        except TypeError:
            try:
                res = error_detection.detect_trace_errors(edges, lines)
                if isinstance(res, dict):
                    errors = res
                else:
                    errors = {"warnings": res if res is not None else []}
            except Exception as e2:
                errors = {"warnings": [f"Error en detect_trace_errors: {e2}"]}

        # update UI counters
        count = analysis.get("count", 0)
        angles = analysis.get("angles", [])
        self.lines_label.setText(f"Líneas detectadas: {count}")

        # update errors list
        self.error_list.clear()
        warnings_list = errors.get("warnings", []) if isinstance(errors, dict) else []
        for w in warnings_list:
            self.error_list.addItem(w)

        # log
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        self.log_entries.append({
            "time": timestamp,
            "lines": int(count),
            "warnings": "; ".join(warnings_list)
        })

        # graphs
        deviation = float(np.std([float(a) for a in angles])) if len(angles) > 0 else 0.0
        self.graph_data.append(deviation)
        if self.graph_curve is not None:
            self.graph_curve.setData(list(self.graph_data))

        self.lines_data.append(count)
        if self.lines_curve is not None:
            self.lines_curve.setData(list(self.lines_data))

        # alerts (beep control)
        now = time.time()
        new_warning = any(w not in self.prev_warnings for w in warnings_list)
        if len(warnings_list) > 0:
            self.video_label.setStyleSheet("background-color: #111; border: 3px solid #FF3333;")
            if new_warning or (now - self.last_beep_time > 2.0):
                beep_alert()
                self.last_beep_time = now
            self.prev_warnings = warnings_list.copy()
        else:
            self.video_label.setStyleSheet("background-color: #111; border: 1px solid #333;")
            self.prev_warnings = []

        # draw lines on frame (draw_lines must handle lines=None)
        display_frame = image_processing.draw_lines(frame.copy(), lines)

        # convert BGR->RGB and to QImage safely
        try:
            rgb_frame = cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB)
        except Exception:
            rgb_frame = display_frame

        rgb_frame = np.ascontiguousarray(rgb_frame)
        h, w = rgb_frame.shape[:2]
        bytes_per_line = 3 * w  # robust
        qimg = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
        pix = QPixmap.fromImage(qimg).scaled(self.video_label.width(), self.video_label.height(), Qt.KeepAspectRatio)
        self.video_label.setPixmap(pix)

    # -------------------------
    # Capture frame to file
    # -------------------------
    def capture_frame(self):
        if not self.camera_active or self.cap is None:
            QMessageBox.warning(self, "Captura", "La cámara no está activa.")
            return
        ret, frame = self.cap.read()
        if not ret:
            QMessageBox.warning(self, "Captura", "No se pudo capturar el frame.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Guardar captura", "capture.png", "Images (*.png *.jpg)")
        if not path:
            return
        cv2.imwrite(path, frame)
        QMessageBox.information(self, "Captura", f"Frame guardado en: {path}")

    # -------------------------
    # Save CSV log
    # -------------------------
    def save_log(self):
        if not self.log_entries:
            QMessageBox.information(self, "Guardar log", "No hay datos para guardar.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Guardar log CSV", "log_errores.csv", "CSV Files (*.csv)")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["timestamp", "lines", "warnings"])
                for entry in self.log_entries:
                    writer.writerow([entry["time"], entry["lines"], entry["warnings"]])
            QMessageBox.information(self, "Guardar log", f"Log guardado en: {path}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo guardar el log: {e}")

    # -------------------------
    # Close safely
    # -------------------------
    def closeEvent(self, event):
        try:
            self.stop_camera()
        except Exception:
            pass
        event.accept()

# -------------------------
# Run
# -------------------------
def main():
    app = QApplication(sys.argv)
    if QDARK_INSTALLED:
        try:
            app.setStyleSheet(qdarkstyle.load_stylesheet_pyqt5())
        except Exception:
            pass
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
