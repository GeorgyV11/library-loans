-- Схема сервиса выдачи книг. В ДЗ 1 индексов сверх первичных ключей не было,
-- в ДЗ 3 добавлен индекс под сортировку списка выдач.
DROP SCHEMA IF EXISTS {schema} CASCADE;
CREATE SCHEMA {schema};
SET search_path TO {schema};

CREATE TABLE app_user (
    id            serial PRIMARY KEY,
    login         text NOT NULL,
    password_hash text NOT NULL,
    full_name     text NOT NULL
);

CREATE TABLE reader (
    id            serial PRIMARY KEY,
    full_name     text NOT NULL,
    email         text,
    phone         text,
    registered_on date NOT NULL
);

CREATE TABLE book (
    id     serial PRIMARY KEY,
    title  text NOT NULL,
    author text NOT NULL,
    year   integer,
    isbn   text
);

CREATE TABLE copy (
    id           serial PRIMARY KEY,
    book_id      integer NOT NULL REFERENCES book (id),
    inventory_no text NOT NULL,
    shelf        text
);

CREATE TABLE loan (
    id          serial PRIMARY KEY,
    copy_id     integer NOT NULL REFERENCES copy (id),
    reader_id   integer NOT NULL REFERENCES reader (id),
    issued_on   date NOT NULL,
    due_on      date NOT NULL,
    returned_on date,
    issued_by   integer REFERENCES app_user (id)
);

-- Файлы книг: обложки и сканы (ДЗ 3). Байты лежат либо в базе (content),
-- либо в объектном хранилище, тогда в object_key ключ объекта.
CREATE TABLE book_file (
    id           serial PRIMARY KEY,
    book_id      integer NOT NULL REFERENCES book (id),
    kind         text NOT NULL CHECK (kind IN ('cover', 'scan')),
    filename     text NOT NULL,
    content_type text NOT NULL,
    size         integer NOT NULL,
    sha256       text NOT NULL,
    content      bytea,
    object_key   text,
    CHECK (content IS NOT NULL OR object_key IS NOT NULL)
);
CREATE INDEX book_file_book_idx ON book_file (book_id);

-- ДЗ 3: список выдач сортируется по дате выдачи и номеру. С этим индексом база
-- читает первые строки по порядку, а не сортирует всю таблицу.
CREATE INDEX loan_issued_on_id_idx ON loan (issued_on DESC, id DESC);
