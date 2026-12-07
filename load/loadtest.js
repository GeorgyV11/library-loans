// Нагрузочный тест сервиса выдачи книг (ДЗ 2, префикс georgii_valiaikin).
//
// Запуск:
//   k6 run -e SCENARIO=mixed -e RATE=10 -e DURATION=30s load/loadtest.js
//   k6 run -e SCENARIO=heavy -e RATE=5  -e DURATION=30s load/loadtest.js
//
// SCENARIO  mixed - операции по весам профиля, heavy - только список выдач (стр. 1)
// RATE      запросов в секунду (открытая модель, constant-arrival-rate)
// DURATION  длительность ступени
// BASE_URL  адрес сервиса, по умолчанию http://localhost:8080

import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://localhost:8080';
const SCENARIO = __ENV.SCENARIO || 'mixed';
const RATE = Number(__ENV.RATE || 2);
const DURATION = __ENV.DURATION || '30s';

// Профиль нагрузки (сумма весов 100), обоснование - в отчёте и README
const PROFILE = [
  ['loans_list', 25],     // главный экран библиотекаря, открывается после каждого действия
  ['loans_filter', 15],   // поиск выдач читателя по фамилии и просроченных
  ['loan_card', 20],      // карточку открывают перед возвратом и при вопросах читателя
  ['reader_card', 16],    // проверка читателя перед выдачей
  ['issue', 11],          // выдача книги
  ['return', 11],         // возврат: книги возвращают примерно так же часто, как берут
  ['summary', 2],         // сводку смотрит заведующий пару раз за день
];

const SURNAMES = ['Иванов', 'Смирнов', 'Кузнецов', 'Попов', 'Васильев', 'Петров', 'Соколов',
  'Михайлов', 'Новиков', 'Фёдоров', 'Морозов', 'Волков', 'Алексеев', 'Лебедев'];

const N_READERS = 3000;
const N_COPIES = 30000;
const N_LOANS = 100000;

export const options = {
  scenarios: {
    [SCENARIO]: {
      executor: 'constant-arrival-rate',
      rate: RATE,
      timeUnit: '1s',
      duration: DURATION,
      preAllocatedVUs: Math.max(10, RATE * 2),
      maxVUs: Math.max(50, RATE * 20),
    },
  },
  // порог из методички: p95 < 500 мс и ошибок < 1 %; вход в setup сюда не попадает
  thresholds: {
    'http_req_duration{phase:load}': ['p(95)<500'],
    'http_req_failed{phase:load}': ['rate<0.01'],
    // разбивка по операциям - только чтобы k6 показал время каждой, порогом не является
    ...Object.fromEntries(PROFILE.map(([op]) => [`http_req_duration{op:${op}}`, ['max>=0']])),
  },
  summaryTrendStats: ['med', 'p(95)', 'max', 'avg'],
};

// 409 - отказ по правилам варианта (экземпляр на руках, у читателя просрочка,
// выдача уже закрыта). Это нормальный ответ, а не ошибка.
http.setResponseCallback(http.expectedStatuses({ min: 200, max: 299 }, 409));

function pick(list) {
  return list[Math.floor(Math.random() * list.length)];
}

function rnd(n) {
  return 1 + Math.floor(Math.random() * n);
}

export function setup() {
  const r = http.post(`${BASE}/api/login`, JSON.stringify({ login: 'librarian', password: 'library' }),
    { headers: { 'Content-Type': 'application/json' }, tags: { phase: 'setup' } });
  if (r.status !== 200) {
    throw new Error(`вход не удался: ${r.status}`);
  }
  const cookie = `library_session=${r.cookies.library_session[0].value}`;

  // номера выдач на руках - для возвратов (берём первые 20 страниц по 100)
  const active = [];
  for (let page = 1; page <= 20; page++) {
    const res = http.get(`${BASE}/api/loans?status=active&size=100&page=${page}`,
      { headers: { Cookie: cookie }, tags: { phase: 'setup' } });
    const items = res.json('items');
    if (!items || items.length === 0) break;
    items.forEach((l) => active.push(l.id));
  }
  return { cookie, active };
}

function call(name, data) {
  const params = { headers: { Cookie: data.cookie, 'Content-Type': 'application/json' },
    tags: { phase: 'load', op: name } };
  switch (name) {
    case 'loans_list':
      return http.get(`${BASE}/api/loans?page=1&size=20`, params);
    case 'loans_filter':
      return http.get(`${BASE}/api/loans?status=${pick(['active', 'overdue'])}&reader=${encodeURIComponent(pick(SURNAMES))}&size=20`, params);
    case 'loan_card':
      return http.get(`${BASE}/api/loans/${rnd(N_LOANS)}`, params);
    case 'reader_card':
      return http.get(`${BASE}/api/readers/${rnd(N_READERS)}`, params);
    case 'issue':
      return http.post(`${BASE}/api/loans`, JSON.stringify({ reader_id: rnd(N_READERS), copy_id: rnd(N_COPIES) }), params);
    case 'return':
      return http.post(`${BASE}/api/loans/${pick(data.active)}/return`, '{}', params);
    case 'summary':
      return http.get(`${BASE}/api/summary`, params);
  }
  throw new Error(`нет операции ${name}`);
}

function chooseOp() {
  let x = Math.random() * 100;
  for (const [name, w] of PROFILE) {
    if (x < w) return name;
    x -= w;
  }
  return PROFILE[0][0];
}

export default function (data) {
  const name = SCENARIO === 'heavy' ? 'loans_list' : chooseOp();
  const res = call(name, data);
  check(res, { 'ответ по контракту': (r) => (r.status >= 200 && r.status < 300) || r.status === 409 });
}
