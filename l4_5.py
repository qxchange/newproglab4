import sys
import os
import time
from urllib.request import urlopen, Request

from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QLineEdit, QProgressBar, 
                             QPushButton, QMessageBox)
from PyQt6.QtCore import QObject, QThread, pyqtSignal

import matplotlib.pyplot as plt


# =====================================================================
# 1. ПОТОКОВЫЙ ВОРКЕР ЗАГРУЗКИ (Загрузка фрагментами по 4 Кб)
# =====================================================================
class DownloadWorker(QObject):
    # Сигналы для связи с главным GUI-потоком
    progress_changed = pyqtSignal(int, str) # процент, строка с процентом
    finished = pyqtSignal(int, float, int)  # index, время (сек), размер (байт)
    error_occurred = pyqtSignal(int, str)   # index, текст ошибки

    def __init__(self, index, url):
        super().__init__()
        self.index = index
        self.url = url
        self.chunk_size = 4096 # Размер фрагмента: 4 Кб

    def run(self):
        start_time = time.time()
        downloaded_bytes = 0
        
        try:
            # Маскируемся под браузер, чтобы избежать блокировок 403
            req = Request(self.url, headers={'User-Agent': 'Mozilla/5.0'})
            
            with urlopen(req) as response:
                # Пытаемся получить общий размер файла
                content_length = response.getheader('Content-Length')
                total_bytes = int(content_length) if content_length else 0
                
                # Генерируем имя файла на основе URL
                filename = self.url.split('/')[-1] or f"downloaded_file_{self.index + 1}"
                # Убираем недопустимые символы для имени файла
                filename = "".join(c for c in filename if c.isalnum() or c in "._-").rstrip()
                if not filename:
                    filename = f"file_{self.index + 1}.bin"
                
                with open(filename, 'wb') as f:
                    while True:
                        chunk = response.read(self.chunk_size)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded_bytes += len(chunk)
                        
                        # Расчет процента, если известен общий размер
                        if total_bytes > 0:
                            percent = int((downloaded_bytes / total_bytes) * 100)
                            self.progress_changed.emit(percent, f"{percent}%")
                        else:
                            self.progress_changed.emit(0, "Скачивание...")
                
                # Успешное завершение скачивания
                duration = time.time() - start_time
                # Если размер не отдал сервер, берем размер записанного файла
                if total_bytes == 0:
                    total_bytes = downloaded_bytes
                    
                self.progress_changed.emit(100, "100%")
                self.finished.emit(self.index, duration, total_bytes)
                
        except Exception as e:
            self.error_occurred.emit(self.index, str(e))


# =====================================================================
# 2. ГЛАВНОЕ ОКНО ПРИЛОЖЕНИЯ (PyQt6)
# =====================================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.init_ui()
        
        # Переменные для отслеживания состояния потоков
        self.threads = {}
        self.workers = {}
        self.active_downloads = 0
        
        # Словари для сохранения результатов аналитики
        self.download_times = {0: 0.0, 1: 0.0, 2: 0.0}
        self.file_sizes = {0: 0, 1: 0, 2: 0}
        self.download_success = {0: False, 1: False, 2: False}

    def init_ui(self):
        self.setWindowTitle("Многопоточный менеджер загрузок фрагментами по 4 Кб")
        self.setMinimumWidth(650)
        
        main_widget = QWidget()
        main_layout = QVBoxLayout()
        
        # Списки элементов управления для 3 слотов загрузки
        self.url_inputs = []
        self.progress_bars = []
        self.percent_labels = []
        
        # Генерируем 3 одинаковых блока интерфейса
        for i in range(3):
            slot_layout = QVBoxLayout()
            
            # Поле ввода URL
            url_layout = QHBoxLayout()
            url_layout.addWidget(QLabel(f"URL файла #{i+1}:"))
            url_input = QLineEdit()
            # Дефолтные ссылки для удобства тестирования (картинки/файлы)
            if i == 0:
                url_input.setText("https://upload.wikimedia.org/wikipedia/commons/4/47/PNG_transparency_demonstration_1.png")
            elif i == 1:
                url_input.setText("https://upload.wikimedia.org/wikipedia/commons/d/d3/Statue_of_Liberty%2C_NY.jpg")
            elif i == 2:
                url_input.setText("https://python.org/static/img/python-logo.png")
                
            url_layout.addWidget(url_input)
            self.url_inputs.append(url_input)
            slot_layout.addLayout(url_layout)
            
            # Индикаторы прогресса
            progress_layout = QHBoxLayout()
            progress_bar = QProgressBar()
            progress_bar.setValue(0)
            progress_bar.setMaximum(100)
            percent_label = QLabel("0%")
            percent_label.setFixedWidth(50)
            
            progress_layout.addWidget(progress_bar)
            progress_layout.addWidget(percent_label)
            
            self.progress_bars.append(progress_bar)
            self.percent_labels.append(percent_label)
            
            slot_layout.addLayout(progress_layout)
            main_layout.addLayout(slot_layout)
            main_layout.addSpacing(10)
            
        # Главная кнопка запуска
        self.btn_start = QPushButton("Start downloading!")
        self.btn_start.setStyleSheet("font-weight: bold; font-size: 14px; padding: 8px;")
        self.btn_start.clicked.connect(self.start_downloading)
        main_layout.addWidget(self.btn_start)
        
        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)

    def start_downloading(self):
        # Собираем непустые URL
        urls_to_download = []
        for i in range(3):
            url = self.url_inputs[i].text().strip()
            if url:
                urls_to_download.append((i, url))
                
        if not urls_to_download:
            QMessageBox.warning(self, "Предупреждение", "Пожалуйста, введите хотя бы один URL для загрузки.")
            return
            
        # Сброс интерфейса и внутренних структур
        self.btn_start.setEnabled(False)
        self.active_downloads = len(urls_to_download)
        self.download_success = {0: False, 1: False, 2: False}
        
        for i in range(3):
            self.progress_bars[i].setValue(0)
            self.percent_labels[i].setText("0%")
            
        # Инициализация и запуск параллельных потоков
        for index, url in urls_to_download:
            thread = QThread()
            worker = DownloadWorker(index, url)
            worker.moveToThread(thread)
            
            # Связываем сигналы воркера с методами главного окна
            thread.started.connect(worker.run)
            worker.progress_changed.connect(self.update_progress)
            worker.finished.connect(self.download_finished)
            worker.error_occurred.connect(self.download_error)
            
            # Механизм автоматического удаления объектов из памяти по завершении
            worker.finished.connect(thread.quit)
            worker.error_occurred.connect(thread.quit)
            worker.finished.connect(worker.deleteLater)
            worker.error_occurred.connect(worker.deleteLater)
            thread.finished.connect(thread.deleteLater)
            
            # Сохраняем ссылки на потоки, чтобы сборщик мусора их не удалил
            self.threads[index] = thread
            self.workers[index] = worker
            
            thread.start()

    def update_progress(self, percent, text):
        # Находим отправителя сигнала, чтобы точно сопоставить индекс слота
        worker = self.sender()
        if worker:
            self.progress_bars[worker.index].setValue(percent)
            self.percent_labels[worker.index].setText(text)

    def download_error(self, index, error_msg):
        self.progress_bars[index].setValue(0)
        self.percent_labels[index].setText("Ошибка")
        QMessageBox.critical(self, "Ошибка загрузки", f"Файл #{index + 1} завершился с ошибкой:\n{error_msg}")
        self.decrement_active_downloads()

    def download_finished(self, index, duration, size_bytes):
        self.download_times[index] = duration
        self.file_sizes[index] = size_bytes
        self.download_success[index] = True
        self.decrement_active_downloads()

    def decrement_active_downloads(self):
        self.active_downloads -= 1
        if self.active_downloads == 0:
            self.btn_start.setEnabled(True)
            self.threads.clear()
            self.workers.clear()
            # Запускаем построение диаграммы matplotlib
            self.show_analytics_chart()

    # =====================================================================
    # 3. ПОСТРОЕНИЕ СТОЛБЧАТОЙ ДИАГРАММЫ (Matplotlib)
    # =====================================================================
    def format_duration(self, seconds):
        """Вспомогательная функция форматирования времени в формат «2s 322ms»"""
        s = int(seconds)
        ms = int((seconds - s) * 1000)
        return f"{s}s {ms}ms"

    def format_size(self, size_bytes):
        """Форматирование размера в читаемый вид"""
        if size_bytes >= 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.2f} MB"
        elif size_bytes >= 1024:
            return f"{size_bytes / 1024:.2f} KB"
        return f"{size_bytes} B"

    def show_analytics_chart(self):
        labels = []
        times = []
        sizes_text = []
        
        # Формируем выборку только по тем файлам, которые успешно скачались
        for i in range(3):
            if self.download_success[i]:
                labels.append(f"Файл #{i+1}")
                times.append(self.download_times[i])
                sizes_text.append(self.format_size(self.file_sizes[i]))
                
        if not times:
            QMessageBox.information(self, "Аналитика", "Нет данных для построения диаграммы (все загрузки завершились ошибкой).")
            return

        # Инициализируем окно Matplotlib
        plt.figure(figsize=(8, 5))
        bars = plt.bar(labels, times, color=['#2ca02c', '#1f77b4', '#ff7f0e'][:len(times)], width=0.5)
        
        plt.ylabel('Время загрузки (секунды)')
        plt.title('Статистика времени загрузки и размеров файлов')
        
        # Добавляем текстовые аннотации сверху каждого столбца
        for bar, t, size_str in zip(bars, times, sizes_text):
            yval = bar.get_height()
            formatted_time = self.format_duration(t)
            # Отображаем в две строки: «2s 322ms» и размер файла
            plt.text(bar.get_x() + bar.get_width()/2.0, yval + (max(times)*0.02), 
                     f"{formatted_time}\n({size_str})", 
                     ha='center', va='bottom', fontsize=10, fontweight='bold')

        # Немного расширяем лимит по оси Y, чтобы аннотации не вылезали за границы холста
        plt.ylim(0, max(times) * 1.2)
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        plt.tight_layout()
        plt.show()


# =====================================================================
# ТОЧКА ВХОДА
# =====================================================================
if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

