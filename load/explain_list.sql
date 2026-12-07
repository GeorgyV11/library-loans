-- План запроса первой страницы списка выдач (ДЗ 3), те же параметры, что у API
SET search_path TO georgii_valiaikin;
EXPLAIN (ANALYZE, BUFFERS)
SELECT l.id, l.issued_on, l.due_on, l.returned_on,
       r.id AS reader_id, r.full_name AS reader_name,
       c.id AS copy_id, c.inventory_no,
       b.id AS book_id, b.title, b.author
FROM loan l
JOIN copy c ON c.id = l.copy_id
JOIN book b ON b.id = c.book_id
JOIN reader r ON r.id = l.reader_id
WHERE TRUE
ORDER BY l.issued_on DESC, l.id DESC
LIMIT 20 OFFSET 0;
