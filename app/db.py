"""Доступ к PostgreSQL через psycopg 3 и пул соединений.

Каждый запрос к базе проходит через Db.execute: там считается число запросов
и суммарное время в базе за HTTP-запрос (контекст requests_stats). Middleware в
main.py отдаёт эти числа заголовками X-DB-Queries и X-DB-Time-ms.
"""
import asyncio
import contextvars
import time

from psycopg.rows import dict_row
from starlette.concurrency import run_in_threadpool
from psycopg_pool import ConnectionPool

from .config import settings

request_stats: contextvars.ContextVar[dict | None] = contextvars.ContextVar(
    "request_stats", default=None
)

pool = ConnectionPool(
    settings.database_url,
    min_size=1,
    max_size=settings.db_pool_size,
    kwargs={"options": f"-c search_path={settings.db_schema}"},
    open=False,
)


class Db:
    def __init__(self, conn):
        self.conn = conn

    def execute(self, sql, params=None):
        stats = request_stats.get()
        started = time.perf_counter()
        with self.conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall() if cur.description else []
        if stats is not None:
            stats["queries"] += 1
            stats["db_seconds"] += time.perf_counter() - started
        return rows

    def one(self, sql, params=None):
        rows = self.execute(sql, params)
        return rows[0] if rows else None

    def scalar(self, sql, params=None):
        row = self.one(sql, params)
        return next(iter(row.values())) if row else None


# Очередь за соединением - в цикле событий, а не в потоках (см. get_db).
_slots = asyncio.Semaphore(settings.db_pool_size)


async def get_db():
    """Зависимость FastAPI: одно соединение и одна транзакция на HTTP-запрос.

    Раньше было `with pool.connection()` в обычной (синхронной) зависимости.
    FastAPI выполняет её в общем пуле потоков (40 потоков), как и сами
    обработчики. Под потоком запросов все 40 потоков вставали в ожидание
    соединения, а запросы, которые соединение уже получили, не могли ни
    выполнить обработчик, ни вернуть соединение - им тоже нужен поток.
    Сервис зависал намертво (ДЗ 2, ступень 256 запр/с).

    Теперь запросы ждут свободное соединение на семафоре в цикле событий,
    поток берётся только когда соединение точно есть, а возвращается
    соединение без потока.
    """
    async with _slots:
        conn = await run_in_threadpool(pool.getconn)
        try:
            yield Db(conn)
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            pool.putconn(conn)
