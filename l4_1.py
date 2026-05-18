import os
import struct
import argparse

ID3_FORMAT = "3s30s30s30s4s28sBBB"
TAG_SIZE = 128

def decode_str(bytes_data):
    """Декодирую бинарную строку, убирая хвостовые нули."""
    return bytes_data.strip(b'\x00').decode('cp1251', errors='replace').strip()

def encode_str(text, length):
    """Кодирую текст в байты заданной длины с заполнением нулями."""
    return text.encode('cp1251', errors='replace')[:length].ljust(length, b'\x00')

def process_mp3_files(source_dir, default_genre, show_dump):
    # Ищу все mp3 файлы в папке
    files = [f for f in os.listdir(source_dir) if f.lower().endswith('.mp3')]
    
    if not files:
        print("В указанной директории файлы MP3 не найдены.")
        return

    for idx, filename in enumerate(files, 1):
        file_path = os.path.join(source_dir, filename)
        
        try:
            # Открываю файл в режиме чтения и записи бинарных данных (r+b)
            with open(file_path, 'r+b') as f:
                # Перемещаю указатель на последние 128 байт файла
                f.seek(-TAG_SIZE, os.SEEK_END)
                tag_bytes = f.read(TAG_SIZE)
                
                # Проверяю, есть ли вообще тег "TAG" на конце
                if len(tag_bytes) == TAG_SIZE and tag_bytes[:3] == b'TAG':
                    # Распаковываю байты по нашей структуре
                    header, title, artist, album, year, comment, zero_byte, track, genre = struct.unpack(ID3_FORMAT, tag_bytes)
                    has_tag = True
                else:
                    # Если тега нет, инициализирую пустые поля для создания новой структуры
                    header, title, artist, album, year, comment, zero_byte, track, genre = (b'TAG', b'', b'', b'', b'', b'', 0, 0, 255)
                    has_tag = False
                
                # Вывожу базовую информацию по файлу
                s_artist = decode_str(artist) if decode_str(artist) else "Unknown Artist"
                s_title = decode_str(title) if decode_str(title) else os.path.splitext(filename)[0]
                s_album = decode_str(album) if decode_str(album) else "Unknown Album"
                
                print(f"\n[{s_artist}] - [{s_title}] - [{s_album}]")
                
                # Если передан флаг -d, вывожу шестнадцатеричный дамп (по 16 байт на строку)
                if show_dump and has_tag:
                    print("--- HEX DUMP ---")
                    for i in range(0, TAG_SIZE, 16):
                        chunk = tag_bytes[i:i+16]
                        hex_str = " ".join(f"{b:02X}" for b in chunk)
                        print(f"{i:03d}: {hex_str}")
                
                # Автоматическая простановка отсутствующих данных
                modified = False
                
                # 1. Если номер трека не проставлен (равен 0), ставим его порядковый номер в папке
                if zero_byte != 0 or track == 0:
                    zero_byte = 0
                    track = idx & 0xFF  # Ограничиваем рамками 1 байта
                    modified = True
                    print(f"  -> Проставлен номер трека: {track}")
                
                # 2. Если жанр пустой/неизвестный (255), ставим переданный из консоли жанр
                if (genre == 255 or genre == 0) and default_genre is not None:
                    genre = default_genre & 0xFF
                    modified = True
                    print(f"  -> Проставлен жанр (ID): {genre}")
                
                # Если данные изменились, запаковываю структуру обратно и перезаписываю
                if modified:
                    new_tag_bytes = struct.pack(
                        ID3_FORMAT, 
                        header, title, artist, album, year, comment, zero_byte, track, genre
                    )
                    # Если тег уже был — перезаписываю последние 128 байт. 
                    # Если тега не было — дописываю 128 байт в самый конец файла.
                    if has_tag:
                        f.seek(-TAG_SIZE, os.SEEK_END)
                    else:
                        f.seek(0, os.SEEK_END)
                        
                    f.write(new_tag_bytes)
                    
        except Exception as e:
            print(f"Ошибка при обработке файла {filename}: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Парсер и редактор ID3v1 тегов.")
    parser.add_argument("--source", "-s", required=True, help="Путь к папке с mp3 файлами")
    parser.add_argument("-d", action="store_true", help="Выводить 16-ричный дамп тега")
    parser.add_argument("--genre", "-g", type=int, help="Номер жанра для автоматической простановки")

    args = parser.parse_args()
    process_mp3_files(args.source, args.genre, args.d)
