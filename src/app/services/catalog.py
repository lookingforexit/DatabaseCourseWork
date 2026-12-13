from app.core.errors import DomainError
from app.repositories import catalog


def require(row):
    if row is None:
        raise DomainError(404, "not_found", "Запись не найдена")
    return row


def get(engine, table, item_id):
    with engine.connect() as conn:
        return dict(require(catalog.fetch_one(conn, table, item_id)))


def create(engine, table, data):
    with engine.begin() as conn:
        return dict(catalog.insert(conn, table, data))


def replace(engine, table, item_id, data):
    with engine.begin() as conn:
        return dict(require(catalog.update(conn, table, item_id, data)))


def remove(engine, table, item_id):
    with engine.begin() as conn:
        require(catalog.delete(conn, table, item_id))
