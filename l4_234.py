import os
import sys
import re
import json
import struct
import hashlib
from datetime import datetime
from abc import ABC, abstractmethod
from xml.etree import ElementTree as ET

# Импорты для работы с базами данных
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey, func
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

# Импорты интерфейса
from PyQt6.QtWidgets import (QApplication, QMainWindow, QTabWidget, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QLineEdit, QCheckBox, QPushButton, 
                             QListWidget, QFileDialog, QMessageBox, QStatusBar, QComboBox, 
                             QTableWidget, QTableWidgetItem)
from PyQt6.QtGui import QAction

Base = declarative_base()

# =====================================================================
# ЧАСТЬ 1: ЛАБОРАТОРНЫЕ КЛАССЫ И СТРУКТУРЫ ДАННЫХ
# =====================================================================

class Fraction:
    def __init__(self, num, den):
        self.__num = num
        self.__den = den
        self.reduce()

    def __str__(self):
        return f"{self.__num}/{self.__den}"

    def reduce(self):
        g = Fraction.gcd(self.__num, self.__den)
        self.__num //= g
        self.__den //= g

    @staticmethod
    def gcd(n, m):
        return n if m == 0 else Fraction.gcd(m, n % m)

    def __neg__(self): return Fraction(-self.__num, self.__den)
    def __invert__(self): return Fraction(self.__den, self.__num)
    def __pow__(self, power): return Fraction(self.__num ** power, self.__den ** power)
    def __float__(self): return self.__num / self.__den
    def __int__(self): return self.__num // self.__den


class Taggable(ABC):
    @abstractmethod
    def tag(self): pass


class Book(Taggable):
    _current_id = 1
    def __init__(self, author, title):
        if not title or not title.strip():
            raise ValueError("Название книги не может быть пустым!")
        self.author = author
        self.title = title
        self.code = None

    def tag(self):
        words = self.title.split()
        return [word.strip(".,!?;:()\"'") for word in words if word and word[0].isupper()]

    def __str__(self):
        author_parts = self.author.split()
        short_author = f"{author_parts[0][0]}.{author_parts[1]}" if len(author_parts) >= 2 else self.author
        return f"[{self.code}] {short_author} ‘{self.title}’"


class Library:
    def __init__(self, number, address):
        self.number = number
        self.address = address
        self.books = []
        self._iter_index = 0

    def __iadd__(self, other):
        if isinstance(other, Book):
            other.code = Book._current_id
            Book._current_id += 1
            self.books.append(other)
            return self
        return NotImplemented

    def __iter__(self):
        self._iter_index = 0
        return self

    def __next__(self):
        if self._iter_index < len(self.books):
            book = self.books[self._iter_index]
            self._iter_index += 1
            return book
        raise StopIteration


# =====================================================================
# ЧАСТЬ 2: СЛУЖЕБНЫЕ КЛАССЫ СТРОКОВОЙ АНАЛИТИКИ
# =====================================================================

class StringFormatter:
    def __init__(self, text, separators=" "):
        self.text = text
        self.separators = separators if separators else " "
        self._sep_pattern = f"[{re.escape(self.separators)}]+"

    def remove_short_words(self, n):
        words = re.split(self._sep_pattern, self.text)
        return self.separators[0].join([w for w in words if len(w) >= n or w == ""])

    def replace_digits(self): return re.sub(r'\d', '*', self.text)
    def insert_spaces(self): return " ".join(list(self.text))
    
    def sort_by_size(self):
        words = [w for w in re.split(self._sep_pattern, self.text) if w]
        return self.separators[0].join(sorted(words, key=len))

    def sort_lexicographically(self):
        words = [w for w in re.split(self._sep_pattern, self.text) if w]
        return self.separators[0].join(sorted(words))


# =====================================================================
# ЧАСТЬ 3: МОДЕЛИ ДАННЫХ И ДВИЖОК СУБД (SQLAlchemy + MongoDB)
# =====================================================================

class UserSQL(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    login = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)


class AuthorSQL(Base):
    __tablename__ = 'authors'
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    country = Column(String)
    years = Column(String)
    books = relationship("BookSQL", back_populates="author", cascade="all, delete-orphan")


class BookSQL(Base):
    __tablename__ = 'books'
    id = Column(Integer, primary_key=True)
    author_id = Column(Integer, ForeignKey('authors.id'), nullable=False)
    title = Column(String, nullable=False)
    pages = Column(Integer)
    publisher = Column(String)
    year = Column(Integer)
    author = relationship("AuthorSQL", back_populates="books")


class LibraryDatabaseEngine:
    def __init__(self, mode='sql'):
        self.mode = mode
        if self.mode == 'sql':
            self.engine = create_engine('sqlite:///library_standalone.db')
            Base.metadata.create_all(self.engine)
            self.Session = sessionmaker(bind=self.engine)
            self.session = self.Session()
            self._init_admin_sql()
        else:
            from pymongo import MongoClient
            self.client = MongoClient('mongodb://localhost:27017/')
            self.db = self.client['library_standalone_nosql']
            self._init_admin_mongo()

    def _init_admin_sql(self):
        if not self.session.query(UserSQL).filter_by(login='admin').first():
            h = hashlib.sha256('admin123'.encode()).hexdigest()
            self.session.add(UserSQL(login='admin', password_hash=h))
            self.session.commit()

    def _init_admin_mongo(self):
        if not self.db.users.find_one({'login': 'admin'}):
            h = hashlib.sha256('admin123'.encode()).hexdigest()
            self.db.users.insert_one({'login': 'admin', 'password_hash': h})

    def authenticate(self, username, password):
        h = hashlib.sha256(password.encode()).hexdigest()
        if self.mode == 'sql':
            return self.session.query(UserSQL).filter_by(login=username, password_hash=h).first() is not None
        return self.db.users.find_one({'login': username, 'password_hash': h}) is not None

    def add_author(self, name, country, years):
        if self.mode == 'sql':
            self.session.add(AuthorSQL(name=name, country=country, years=years))
            self.session.commit()
        else:
            last = self.db.authors.find_one(sort=[("id", -1)])
            new_id = (last['id'] + 1) if last else 1
            self.db.authors.insert_one({'id': new_id, 'name': name, 'country': country, 'years': years})

    def add_book(self, author_id, title, pages, publisher, year):
        if self.mode == 'sql':
            self.session.add(BookSQL(author_id=author_id, title=title, pages=pages, publisher=publisher, year=year))
            self.session.commit()
        else:
            self.db.books.insert_one({
                'author_id': int(author_id), 'title': title, 
                'pages': int(pages), 'publisher': publisher, 'year': int(year)
            })


# =====================================================================
# ЧАСТЬ 4: ГРАФИЧЕСКАЯ ОБОЛОЧКА (PyQt6)
# =====================================================================

class MainApplication(QMainWindow):
    def __init__(self):
        super().__init__()
        self.log_filename = "script18.log"
        self.dir_pattern = r'[a-zA-Z]:\\[^\\/:*?"<>|\r\n]+(?:\\[^\\/:*?"<>|\r\n]+)*'
        self.db_engine = LibraryDatabaseEngine(mode='sql')
        
        self.init_ui()
        self.check_log_file()

    def init_ui(self):
        self.setWindowTitle("Информационная система автоматизации и анализа")
        self.setGeometry(100, 100, 950, 650)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.init_regex_log_tab()
        self.init_formatter_tab()
        self.init_audio_tab()
        self.init_library_db_tab()

        self.create_menu_bar()
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.update_status("Система полностью готова", "")

    def create_menu_bar(self):
        menubar = self.menuBar()
        file_menu = menubar.addMenu("Файл")
        open_action = QAction("Открыть для регулярных выражений...", self)
        open_action.triggered.connect(self.open_file_for_regex)
        file_menu.addAction(open_action)

        log_menu = menubar.addMenu("Лог-файл")
        export_action = QAction("Экспортировать текущий список...", self)
        export_action.triggered.connect(self.export_log_list)
        add_log_action = QAction("Записать сессию в лог", self)
        add_log_action.triggered.connect(self.append_to_log_file)
        view_log_action = QAction("Прочитать историю из лога", self)
        view_log_action.triggered.connect(self.view_log_file)
        log_menu.addActions([export_action, add_log_action, view_log_action])

    def check_log_file(self):
        if not os.path.exists(self.log_filename):
            with open(self.log_filename, 'w', encoding='utf-8') as f: pass

    def update_status(self, action_text, size_str):
        if size_str:
            self.status_bar.showMessage(f"{action_text:<110} | {size_str}")
        else:
            self.status_bar.showMessage(action_text)

    def format_size(self, size_bytes):
        return f"{size_bytes:,} байт".replace(",", " ")

    # Вкладка 1: Логи
    def init_regex_log_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()
        layout.addWidget(QLabel("История операций и захваченные Windows-пути (Regex):"))
        self.regex_list_widget = QListWidget()
        layout.addWidget(self.regex_list_widget)
        tab.setLayout(layout)
        self.tabs.addTab(tab, "Логи и Пути")

    def open_file_for_regex(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Открыть файл", "", "Текстовые файлы (*.txt);;Все файлы (*)")
        if file_path:
            file_size = os.path.getsize(file_path)
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    curr_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    for line_num, line in enumerate(f, 1):
                        for match in re.finditer(self.dir_pattern, line):
                            pos = match.start() + 1
                            res = f"[{curr_time}] Файл {os.path.basename(file_path)} | Стр {line_num}, Поз {pos}: '{match.group()}'"
                            self.regex_list_widget.addItem(res)
                self.update_status(f"Просканирован файл {os.path.basename(file_path)}", self.format_size(file_size))
            except Exception as e:
                QMessageBox.critical(self, "Ошибка чтения", str(e))

    def export_log_list(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Сохранить список", "", "Текстовые файлы (*.txt)")
        if file_path:
            with open(file_path, 'w', encoding='utf-8') as f:
                for i in range(self.regex_list_widget.count()):
                    f.write(self.regex_list_widget.item(i).text() + '\n')

    def append_to_log_file(self):
        with open(self.log_filename, 'a', encoding='utf-8') as f:
            for i in range(self.regex_list_widget.count()):
                f.write(self.regex_list_widget.item(i).text() + '\n')
        QMessageBox.information(self, "Логирование", "Данные добавлены в файл script18.log")

    def view_log_file(self):
        rep = QMessageBox.question(self, "Внимание", "Загрузить данные из файла? Текущее дерево логов в окне обнулится.", 
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if rep == QMessageBox.StandardButton.Yes:
            self.regex_list_widget.clear()
            if os.path.exists(self.log_filename):
                with open(self.log_filename, 'r', encoding='utf-8') as f:
                    for line in f:
                        if line.strip(): self.regex_list_widget.addItem(line.strip())
                self.update_status("Прочитан глобальный лог", self.format_size(os.path.getsize(self.log_filename)))

    # Вкладка 2: Форматирование
    def init_formatter_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()
        
        layout.addWidget(QLabel("Входная строка для анализа:"))
        self.fmt_input = QLineEdit("Пример строки с 123 числами и разделителями.")
        layout.addWidget(self.fmt_input)
        
        sep_layout = QHBoxLayout()
        sep_layout.addWidget(QLabel("Кастомные разделители слов:"))
        self.fmt_sep = QLineEdit(" ")
        self.fmt_sep.setFixedWidth(50)
        sep_layout.addWidget(self.fmt_sep)
        sep_layout.addStretch()
        layout.addLayout(sep_layout)

        self.cb_digits = QCheckBox("Маскировать цифры символом «*»")
        
        short_layout = QHBoxLayout()
        self.cb_short = QCheckBox("Исключить слова короче чем: n = ")
        self.fmt_n = QLineEdit("4")
        self.fmt_n.setFixedWidth(40)
        short_layout.addWidget(self.cb_short)
        short_layout.addWidget(self.fmt_n)
        short_layout.addStretch()

        self.cb_spaces = QCheckBox("Разредить символы пробелами (Посимвольно)")
        self.cb_size = QCheckBox("Сортировка слов по возрастанию длины")
        self.cb_lex = QCheckBox("Лексикографическая сортировка слов")

        layout.addWidget(self.cb_digits)
        layout.addLayout(short_layout)
        layout.addWidget(self.cb_spaces)
        layout.addWidget(self.cb_size)
        layout.addWidget(self.cb_lex)

        btn = QPushButton("Преобразовать текст")
        btn.clicked.connect(self.run_string_formatter)
        layout.addWidget(btn)

        layout.addWidget(QLabel("Выходной поток:"))
        self.fmt_output = QLineEdit()
        self.fmt_output.setReadOnly(True)
        layout.addWidget(self.fmt_output)
        
        tab.setLayout(layout)
        self.tabs.addTab(tab, "Парсинг Строк")

    def run_string_formatter(self):
        text = self.fmt_input.text()
        seps = self.fmt_sep.text()

        if self.cb_digits.isChecked(): text = StringFormatter(text, seps).replace_digits()
        if self.cb_short.isChecked():
            try: n = int(self.fmt_n.text())
            except ValueError: n = 0
            text = StringFormatter(text, seps).remove_short_words(n)
        if self.cb_size.isChecked(): text = StringFormatter(text, seps).sort_by_size()
        if self.cb_lex.isChecked(): text = StringFormatter(text, seps).sort_lexicographically()
        if self.cb_spaces.isChecked(): text = StringFormatter(text, seps).insert_spaces()

        self.fmt_output.setText(text)

    # Вкладка 3: Аудио
    def init_audio_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()

        src_layout = QHBoxLayout()
        self.audio_src_input = QLineEdit()
        btn_browse = QPushButton("Выбрать директорию MP3")
        btn_browse.clicked.connect(self.browse_audio_folder)
        src_layout.addWidget(self.audio_src_input)
        src_layout.addWidget(btn_browse)
        layout.addLayout(src_layout)

        self.cb_dump = QCheckBox("Отображать Hex-дамп фрейма ID3v1")
        layout.addWidget(self.cb_dump)

        genre_layout = QHBoxLayout()
        genre_layout.addWidget(QLabel("Код автозамены жанра (0-255):"))
        self.audio_genre_input = QLineEdit("12")
        self.audio_genre_input.setFixedWidth(50)
        genre_layout.addWidget(self.audio_genre_input)
        genre_layout.addStretch()
        layout.addLayout(genre_layout)

        btn_run = QPushButton("Выполнить сканирование и инъекцию тегов")
        btn_run.clicked.connect(self.process_audio_tags)
        layout.addWidget(btn_run)

        self.audio_output_widget = QListWidget()
        layout.addWidget(self.audio_output_widget)

        tab.setLayout(layout)
        self.tabs.addTab(tab, "ID3v1 Парсер")

    def browse_audio_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Выбрать каталог с музыкой")
        if folder: self.audio_src_input.setText(folder)

    def process_audio_tags(self):
        folder = self.audio_src_input.text()
        if not folder or not os.path.exists(folder):
            QMessageBox.warning(self, "Ошибка", "Указана неверная директория!")
            return

        self.audio_output_widget.clear()
        files = [f for f in os.listdir(folder) if f.lower().endswith('.mp3')]
        ID3_FORMAT = "3s30s30s30s4s28sBBB"
        TAG_SIZE = 128

        try: g_id = int(self.audio_genre_input.text())
        except ValueError: g_id = 255

        for idx, filename in enumerate(files, 1):
            file_path = os.path.join(folder, filename)
            try:
                with open(file_path, 'r+b') as f:
                    f.seek(-TAG_SIZE, os.SEEK_END)
                    tag_bytes = f.read(TAG_SIZE)
                    
                    if len(tag_bytes) == TAG_SIZE and tag_bytes[:3] == b'TAG':
                        fields = struct.unpack(ID3_FORMAT, tag_bytes)
                        has_tag = True
                    else:
                        fields = (b'TAG', b'', b'', b'', b'', b'', 0, 0, 255)
                        has_tag = False
                    
                    header, title, artist, album, year, comment, zero, track, genre = fields
                    s_art = artist.strip(b'\x00').decode('cp1251', errors='replace').strip() or "Unknown Artist"
                    s_ttl = title.strip(b'\x00').decode('cp1251', errors='replace').strip() or filename
                    s_alb = album.strip(b'\x00').decode('cp1251', errors='replace').strip() or "Unknown Album"

                    self.audio_output_widget.addItem(f"Файл: {filename} -> [{s_art}] - '{s_ttl}'")

                    if self.cb_dump.isChecked() and has_tag:
                        for i in range(0, TAG_SIZE, 16):
                            chunk = tag_bytes[i:i+16]
                            hx = " ".join(f"{b:02X}" for b in chunk)
                            self.audio_output_widget.addItem(f"   HEX {i:03d}: {hx}")

                    modified = False
                    if zero != 0 or track == 0:
                        zero, track, modified = 0, idx & 0xFF, True
                    if genre == 255 and g_id != 255:
                        genre, modified = g_id & 0xFF, True

                    if modified:
                        new_tag = struct.pack(ID3_FORMAT, header, title, artist, album, year, comment, zero, track, genre)
                        f.seek(-TAG_SIZE if has_tag else 0, os.SEEK_END)
                        f.write(new_tag)
            except Exception as e:
                self.audio_output_widget.addItem(f"Критический сбой {filename}: {str(e)}")

    # Вкладка 4: Базы Данных библиотеки
    def init_library_db_tab(self):
        tab = QWidget()
        layout = QVBoxLayout()

        db_mode_layout = QHBoxLayout()
        db_mode_layout.addWidget(QLabel("Выбор СУБД для подключения:"))
        self.db_mode_combo = QComboBox()
        self.db_mode_combo.addItems(["SQL (SQLAlchemy + SQLite)", "NoSQL (PyMongo + MongoDB)"])
        self.db_mode_combo.currentTextChanged.connect(self.change_db_engine_mode)
        db_mode_layout.addWidget(self.db_mode_combo)
        db_mode_layout.addStretch()
        layout.addLayout(db_mode_layout)

        self.db_table = QTableWidget(0, 4)
        self.db_table.setHorizontalHeaderLabels(["Сущность", "Ключевое поле / Название", "Метаданные", "Спецификация"])
        self.db_table.setColumnWidth(0, 100)
        self.db_table.setColumnWidth(1, 250)
        self.db_table.setColumnWidth(2, 250)
        self.db_table.setColumnWidth(3, 200)
        layout.addWidget(self.db_table)

        btn_layout = QHBoxLayout()
        btn_refresh = QPushButton("Обновить данные")
        btn_refresh.clicked.connect(self.refresh_database_view)
        btn_add_author = QPushButton("+ Запарсить автора")
        btn_add_author.clicked.connect(self.ui_add_author_file)
        
        btn_layout.addWidget(btn_refresh)
        btn_layout.addWidget(btn_add_author)
        layout.addLayout(btn_layout)

        tab.setLayout(layout)
        self.tabs.addTab(tab, "Информационная система Книг")

    def change_db_engine_mode(self, mode_text):
        mode_key = 'sql' if "SQL" in mode_text else 'mongo'
        try:
            self.db_engine = LibraryDatabaseEngine(mode=mode_key)
            self.refresh_database_view()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка соединения СУБД", f"Убедитесь, что служба базы данных запущена:\n{str(e)}")

    def refresh_database_view(self):
        self.db_table.setRowCount(0)
        if self.db_engine.mode == 'sql':
            authors = self.db_engine.session.query(AuthorSQL).all()
            for a in authors:
                row = self.db_table.rowCount()
                self.db_table.insertRow(row)
                self.db_table.setItem(row, 0, QTableWidgetItem("Автор"))
                self.db_table.setItem(row, 1, QTableWidgetItem(a.name))
                self.db_table.setItem(row, 2, QTableWidgetItem(f"Страна: {a.country}"))
                self.db_table.setItem(row, 3, QTableWidgetItem(f"Годы: {a.years} (ID: {a.id})"))
                
                for b in a.books:
                    brow = self.db_table.rowCount()
                    self.db_table.insertRow(brow)
                    self.db_table.setItem(brow, 0, QTableWidgetItem("   ↪ Книга"))
                    self.db_table.setItem(brow, 1, QTableWidgetItem(b.title))
                    self.db_table.setItem(brow, 2, QTableWidgetItem(f"Страниц: {b.pages} | Изд: {b.publisher}"))
                    self.db_table.setItem(brow, 3, QTableWidgetItem(f"Год: {b.year}"))
        else:
            authors = self.db_engine.db.authors.find()
            for a in authors:
                row = self.db_table.rowCount()
                self.db_table.insertRow(row)
                self.db_table.setItem(row, 0, QTableWidgetItem("Автор"))
                self.db_table.setItem(row, 1, QTableWidgetItem(a['name']))
                self.db_table.setItem(row, 2, QTableWidgetItem(f"Страна: {a['country']}"))
                self.db_table.setItem(row, 3, QTableWidgetItem(f"Годы: {a['years']} (ID: {a['id']})"))
                
                books = self.db_engine.db.books.find({'author_id': a['id']})
                for b in books:
                    brow = self.db_table.rowCount()
                    self.db_table.insertRow(brow)
                    self.db_table.setItem(brow, 0, QTableWidgetItem("   ↪ Книга"))
                    self.db_table.setItem(brow, 1, QTableWidgetItem(b['title']))
                    self.db_table.setItem(brow, 2, QTableWidgetItem(f"Страниц: {b['pages']} | Изд: {b['publisher']}"))
                    self.db_table.setItem(brow, 3, QTableWidgetItem(f"Год: {b['year']}"))

    def ui_add_author_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Импорт структуры автора из файла", "", "Конфигурация (*.json *.xml)")
        if file_path:
            try:
                if file_path.endswith('.json'):
                    with open(file_path, 'r', encoding='utf-8') as f:
                        d = json.load(f)
                        years_str = f"{d['years'][0]}-{d['years'][1]}" if 'years' in d else "Неизвестно"
                        self.db_engine.add_author(d['name'], d['country'], years_str)
                elif file_path.endswith('.xml'):
                    tree = ET.parse(file_path)
                    root = tree.getroot()
                    name = root.find('name').text
                    country = root.find('country').text
                    b = root.find('years/birth').text
                    d = root.find('years/death').text
                    self.db_engine.add_author(name, country, f"{b}-{d}")
                
                self.refresh_database_view()
                QMessageBox.information(self, "Импорт", "Новый автор успешно распарсен и добавлен!")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка парсинга", f"Не удалось прочитать структуру: {str(e)}")


# =====================================================================
# ТОЧКА ВХОДА В СИСТЕМУ
# =====================================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainApplication()
    window.show()
    sys.exit(app.exec())