# Сервис бронирования авиабилетов

Первый логический блок: запуск через Docker Compose, первоначальная схема БД,
CRUD и бронирование одного места с защитой от конкурентной покупки.
Проверено после оптимизации: 69 тестов прошли в Compose на PostgreSQL 17.
Второй блок: миграция `0002` добавляет оплату и выпуск билетов одной транзакцией.
Повтор оплаты с тем же ключом возвращает прежний результат.
Третий блок: миграция `0003` добавляет отмену, аннулирование билета
и полный возврат оплаты. Четвёртый блок: миграция `0004` добавляет проверки
статусов и выпуска билетов, а также аудит бронирований и билетов.
Миграция `0005` добавляет два VIEW и MATERIALIZED VIEW; реализованы восемь SQL-отчётов.
Генератор и пакетный импорт описаны в [docs/DATA_LOADING.md](docs/DATA_LOADING.md),
аналитика — в [docs/ANALYTICS.md](docs/ANALYTICS.md).
Миграция `0006` добавляет два индекса. Измерения трёх запросов и стоимости записи —
[docs/performance/README.md](docs/performance/README.md).

Часть участника 2: Python API, CRUD, транзакционные адаптеры,
Swagger, обработка ошибок, Docker Compose и автоматические проверки.

Подробный пошаговый план для каждого участника: [docs/TEAM_GUIDE.md](docs/TEAM_GUIDE.md).

## Запуск

Нужны Docker и Docker Compose. Команды из корня проекта.
Локальный `.env` уже создан и исключён из Git. В новом клоне создайте его:

```bash
python3 - <<'PY'
from pathlib import Path
import secrets
p = Path('.env')
if p.exists():
    raise SystemExit('.env уже существует — сохраняем его')
p.write_text('DB_PASSWORD='+secrets.token_hex(24)+'\n'
             +'APP_DB_PASSWORD='+secrets.token_hex(24)+'\n')
p.chmod(0o600)
PY
docker compose up --build -d api
docker compose run --rm seed
```

Swagger: http://localhost:8000/docs. OpenAPI: http://localhost:8000/openapi.json.
API доступен только на 127.0.0.1:8000. Секреты не включаются в Docker-образ.
Порядок запуска: готовность PostgreSQL → миграции и права → API.

```bash
docker compose logs --tail=100 api migrate
docker compose down
```

`down` сохраняет volume с данными. Для существующего volume пароль владельца
не меняется заменой `.env`: сохраните исходный пароль или измените его в БД.
После изменения SQL-функций пересоздайте migrate для повторной настройки прав:

```bash
docker compose run --build --rm migrate
docker compose up --build -d api
```

## Что реализовано

- CRUD `/airports`, `/airlines`, `/aircraft`, `/seats`, `/flights`, `/customers`, `/passengers`.
- Для каждой сущности: POST, GET коллекции, GET/PUT/DELETE по id. PUT — полная замена.
- Поиск q, разрешённая сортировка sort/direction, limit/offset.
- Поиск рейсов по аэропортам и дате UTC.
- GET/POST `/flights/{id}/seats`, PUT/DELETE `/flights/{id}/seats/{seat_id}`.
- POST/GET `/bookings`, GET `/bookings/{id}`.
- POST `/bookings/{id}/payment` и `/bookings/{id}/cancel`: адаптеры SQL-функций.
- GET `/reports` и GET `/reports/{name}`: адаптеры восьми SQL-отчётов.
- Понятные ошибки БД, транзакции с откатом, ограниченная роль приложения.

Оплата реализована функцией `pay_booking` из миграции `0002`.
Отмена реализована функцией `cancel_booking` из миграции `0003`.
До вылета разрешена отмена с полным возвратом; после вылета новый запрос отмены
отклоняется. Повтор успешной отмены возвращает прежний результат.
Все восемь SQL-отчётов реализованы. После загрузки данных обновите месячный снимок:
`docker compose run --rm migrate python scripts/seed/refresh_reports.py`.
Точный контракт и задачи интеграции: [docs/contracts/integration.md](docs/contracts/integration.md).

## Пример работы

```bash
curl 'http://localhost:8000/flights?origin=SVO&destination=LED&sort=departure_at&direction=asc&limit=20&offset=0'
curl 'http://localhost:8000/flights/1/seats?available=true'
curl -X POST http://localhost:8000/customers \
  -H 'Content-Type: application/json' -d '{"email":"student@example.test"}'
curl -X POST http://localhost:8000/passengers \
  -H 'Content-Type: application/json' \
  -d '{"full_name":"Иван Иванов","document_number":"TEST-001"}'
curl -X POST http://localhost:8000/bookings \
  -H 'Content-Type: application/json' \
  -d '{"customer_id":1,"flight_id":1,"passenger_id":1,"seat_id":1}'
curl http://localhost:8000/bookings/1
```

Используйте идентификаторы из ответов, а не предполагаемые единицы.
Первое бронирование — 201, повтор того же места — 409. Пример успешного ответа:

```json
{"booking_id":1,"status":"pending","total_amount":"5000.00"}
```

Коллекции возвращают объект, а не массив:

```json
{"items":[],"total":0,"limit":20,"offset":0}
```

Оплата и отмена после применения миграций:

```bash
curl -X POST http://localhost:8000/bookings/1/payment \
  -H 'Content-Type: application/json' -d '{"payment_reference":"demo-payment-001"}'
curl -X POST http://localhost:8000/bookings/1/cancel
```

Отчёты:

```bash
curl http://localhost:8000/reports
curl 'http://localhost:8000/reports/occupancy?date_from=2026-01-01&date_to=2026-12-31&limit=20'
```

## Автоматическая демонстрация

```bash
docker compose exec api python scripts/demo/api.py
# Полный сценарий: бронирование → оплата → отмена:
docker compose exec api python scripts/demo/api.py --full
```

Скрипт выбирает свободное место DEMO-рейса, создаёт покупателя и пассажира,
бронирует место и читает результат. Данные сохраняются. DEMO содержит два места;
повторный запуск seed не снимает существующие брони. Добавьте места/рейсы через API,
если демо-места закончились. Генератор не переносит дату существующего рейса.

## Тесты

```bash
docker compose --project-name flight-coursework-check run --build --rm test
docker compose --project-name flight-coursework-check down
```

Используйте отдельное имя проекта: тесты создают данные, временные ограничения и отдельные БД.
Не запускайте их на рабочей БД. Тесты включают CRUD, пагинацию, поиск, валидацию,
конфликты, откат, бронирование двумя подключениями, безопасные ошибки и OpenAPI.
Оплата проверяется на настоящей функции PostgreSQL: успех, повтор, конфликт,
откат при ошибке выпуска билета и конкурентные запросы. Отдельный тест создаёт
временную БД, применяет 0001, сохраняет бронь и проверяет её после обновления
до 0002. Для этого тестовая роль должна иметь право CREATE DATABASE.
Отмена проверяется для неоплаченной и оплаченной брони: освобождение места,
полный возврат, повтор, откат всех изменений и конфликт с оплатой.
Отдельный тест проверяет сохранение оплаченной брони и билета при обновлении 0002 → 0003.

Без Docker нужны PostgreSQL, Python 3.12 и переменные PGHOST, PGPORT, PGDATABASE,
PGUSER, PGPASSWORD (владелец тестовой БД), APP_DB_PASSWORD (роль приложения):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
export PYTHONPATH=src:.
.venv/bin/alembic upgrade head
.venv/bin/python scripts/setup_role.py
.venv/bin/python -m pytest -q
```

Для локального запуска API укажите PGUSER=flight_app и соответствующий PGPASSWORD,
затем `.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000`.
Переменные `.env` автоматически читает Compose; Python их сам не загружает.

Все зависимости с точными версиями перечислены в `requirements.txt`.
Этот файл используется и локально, и при сборке Docker. Проверка стиля:

```bash
.venv/bin/ruff check src tests/api tests/unit scripts/setup_role.py scripts/demo
.venv/bin/ruff format --check src tests/api tests/unit scripts/setup_role.py scripts/demo
```

## Как устроена ваша часть

- `src/app/main.py` — сборка приложения, запуск/закрытие пула подключений.
- `api/routes/` — HTTP, параметры и response models.
- `schemas/` — Pydantic: формат, длины, часовые пояса, денежные значения.
- `services/` — границы транзакций и проверка результатов SQL-функций.
- `repositories/` — параметризованные SQL-запросы; commit здесь запрещён.
- `analytics/reports.py` — реестр отчётов и чтение доверенных SQL-файлов.
- `core/errors.py` — единые ошибки без SQL, секретов и паспортных данных.
- `db/` — подключение и внедрение engine в обработчики.

`with engine.begin()` фиксирует успешную операцию и откатывает ошибочную.
Имена сортируемых колонок выбираются из серверного списка, значения передаются
параметрами. Бизнес-инварианты защищает БД. Статусы бронирования нельзя произвольно
изменять через CRUD. Для учебного локального API аутентификация не реализована.

## Триггеры и аудит

Миграция `0004_triggers_audit.py` устанавливает два бизнес-триггера:

- `booking_status_guard`: новая бронь имеет статус pending; разрешены переходы
  pending → paid/cancelled и paid → cancelled. Для paid требуется платёж,
  для cancelled — освобождённые места, аннулированные билеты и полный возврат,
  если была оплата.
- `ticket_issue_guard`: выпуск билета требует оплаты и активной позиции брони.
  Переназначение билета другой позиции и восстановление void → valid запрещены.

Проверки действуют и при прямой записи в таблицы. Они не заменяют транзакционные
функции: функции выполняют несколько действий и обрабатывают повторные запросы.
Билет создаётся после записи платежа, но до установки статуса paid — триггер
учитывает этот порядок. Статус cancelled устанавливается последним.

Триггеры `bookings_audit` и `tickets_audit` записывают INSERT/UPDATE/DELETE в
`audit_log`: сущность, id, операция, время, old_data и new_data в JSONB.
Для INSERT old_data=NULL, для DELETE new_data=NULL. Обновление без фактического
изменения данных не записывается. Аудит участвует в той же транзакции и откатывается
вместе с ней. Удаление сущности не удаляет её историю. Роль API не может менять журнал.
Аудит начинается с установки миграции; прошлые события не восстанавливаются.

Посмотреть журнал через роль владельца:

```bash
docker compose exec db psql -U owner -d flights -c \
  "SELECT id, entity, entity_id, operation, changed_at, old_data, new_data FROM audit_log ORDER BY id DESC LIMIT 20;"
```

## Следующие действия команды

Участник 1: ER-диаграмма, обоснование модели и дальнейшие проверки целостности.
Измерения трёх запросов выполнены и сохранены в docs/performance/. Участник 2: после поставки этих компонентов
выполнить демонстрацию `--full` и общие интеграционные проверки.
