"""Перенос файлов книг из базы в объектное хранилище: python -m app.move_files

Файл кладётся в бакет, читается обратно и сверяется по SHA-256 с суммой из таблицы.
Только если сумма совпала, в строку пишется ключ объекта, а байты в базе очищаются.
Если перенос прервался, повторный запуск доделает оставшиеся файлы.
"""
import hashlib

import psycopg

from . import storage
from .config import settings


def main():
    storage.ensure_bucket()
    moved = moved_bytes = 0
    with psycopg.connect(settings.database_url) as conn:
        conn.execute(f"SET search_path TO {settings.db_schema}")
        ids = [r[0] for r in conn.execute("SELECT id FROM book_file WHERE object_key IS NULL ORDER BY id")]
        for file_id in ids:
            book_id, filename, ctype, sha, content = conn.execute(
                "SELECT book_id, filename, content_type, sha256, content FROM book_file WHERE id = %s",
                (file_id,),
            ).fetchone()
            data = bytes(content)
            key = storage.object_key(book_id, file_id, filename)
            storage.put(key, data, ctype)
            if hashlib.sha256(storage.read(key)).hexdigest() != sha:
                raise SystemExit(f"файл {file_id}: сумма после записи не совпала, перенос остановлен")
            conn.execute("UPDATE book_file SET object_key = %s, content = NULL WHERE id = %s", (key, file_id))
            conn.commit()
            moved += 1
            moved_bytes += len(data)
        left, left_bytes = conn.execute(
            "SELECT count(content), coalesce(sum(octet_length(content)), 0) FROM book_file"
        ).fetchone()
    count, total = storage.bucket_stats()
    print(f"перенесено файлов: {moved}, байт: {moved_bytes}")
    print(f"осталось в базе файлов: {left}, байт: {left_bytes}")
    print(f"в бакете {settings.s3_bucket}: объектов {count}, байт {total}")


if __name__ == "__main__":
    main()
