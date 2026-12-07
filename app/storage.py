"""Объектное хранилище для обложек и сканов (ДЗ 3).

Хранилище совместимо с S3 (образ silo, это форк MinIO), работаем через клиент minio.
Байты файла лежат в бакете, в таблице book_file остаётся ключ объекта.
Скачивает файл браузер прямо из хранилища по подписанной ссылке, сервис её только выдаёт.
"""
import io
from datetime import timedelta

from minio import Minio

from .config import settings

REGION = "us-east-1"   # регион задан явно, иначе клиент перед подписью ходит его узнавать

# inner - адрес внутри сети Docker, через него сервис кладёт и читает объекты;
# outer - адрес, который видит браузер, им подписываются ссылки
inner = Minio(settings.s3_endpoint, settings.s3_access_key, settings.s3_secret_key,
              secure=False, region=REGION)
outer = Minio(settings.s3_public_endpoint, settings.s3_access_key, settings.s3_secret_key,
              secure=False, region=REGION)

_bucket_ready = False


def ensure_bucket():
    global _bucket_ready
    if not _bucket_ready:
        if not inner.bucket_exists(settings.s3_bucket):
            inner.make_bucket(settings.s3_bucket)
        _bucket_ready = True


def object_key(book_id, file_id, filename):
    return f"books/{book_id}/{file_id}-{filename}"


def put(key, data, content_type):
    ensure_bucket()
    inner.put_object(settings.s3_bucket, key, io.BytesIO(data), len(data), content_type=content_type)


def read(key):
    resp = inner.get_object(settings.s3_bucket, key)
    try:
        return resp.read()
    finally:
        resp.close()
        resp.release_conn()


def link(key):
    """Ссылка живёт 60 секунд, бакет закрыт, так что без входа в сервис файл не получить."""
    return outer.presigned_get_object(settings.s3_bucket, key, expires=timedelta(seconds=60))


def bucket_stats():
    count = total = 0
    for obj in inner.list_objects(settings.s3_bucket, recursive=True):
        count += 1
        total += obj.size
    return count, total
