from typing import TypeVar

from sqlalchemy.exc import IntegrityError
from sqlmodel import SQLModel, Session, select

from app.schemas.records import Item, ItemCreate, Run, RunCreate


Record = TypeVar("Record", bound=SQLModel)


class ItemInUse(Exception):
    pass


class SourceConflict(Exception):
    pass


def list_records(session: Session, model: type[Record], offset: int, limit: int) -> list[Record]:
    query = select(model).order_by(model.id).offset(offset).limit(limit)
    return list(session.exec(query).all())


def save(session: Session, row: Record) -> Record:
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def upsert_item(session: Session, data: ItemCreate, row: Item | None = None) -> Item:
    fields = data.model_dump()
    return save(session, Item(**fields) if row is None else row.sqlmodel_update(fields))


def upsert_run(session: Session, data: RunCreate, row: Run | None = None) -> Run:
    fields = data.model_dump()
    return save(session, Run(**fields) if row is None else row.sqlmodel_update(fields))


def register_run(session: Session, data: RunCreate) -> tuple[Run, bool]:
    if data.source_key is None:
        return upsert_run(session, data), True
    query = select(Run).where(Run.source_key == data.source_key)
    existing = session.exec(query).first()
    if existing is None:
        try:
            return upsert_run(session, data), True
        except IntegrityError:
            session.rollback()
            existing = session.exec(query).first()
            if existing is None:
                raise
    if any(getattr(existing, key) != value for key, value in data.model_dump().items()):
        raise SourceConflict()
    return existing, False


def delete_record(session: Session, row: Item | Run) -> None:
    if isinstance(row, Item):
        related = select(Run.id).where(Run.item_id == row.id).limit(1)
        if session.exec(related).first() is not None:
            raise ItemInUse()
    session.delete(row)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ItemInUse() from exc
