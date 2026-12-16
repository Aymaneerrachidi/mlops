from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(settings().database_url, pool_pre_ping=True, hide_parameters=True)
SessionLocal = sessionmaker(engine, autoflush=False, expire_on_commit=False)


def get_db():
    with SessionLocal() as db:
        yield db


from sqlalchemy import event


@event.listens_for(SessionLocal, "before_flush")
def record_actions(db, context, instances):
    from .models import Audit, PricingParameters, FuelReading, Vehicle, Ticket, User
    if "actor" not in db.info:
        return
    for item in list(db.new) + list(db.dirty):
        if isinstance(item, (PricingParameters, FuelReading, Vehicle, Ticket, User)) and db.is_modified(item):
            if isinstance(item, User) and not db.is_modified(item, include_collections=False):
                continue
            import uuid
            if not isinstance(item, PricingParameters) and not item.id:
                item.id = uuid.uuid4()
            key = item.version if isinstance(item, PricingParameters) else item.id
            action = "Création" if item in db.new else "Modification"
            db.add(Audit(actor=db.info["actor"], action=f"{action} {item.__tablename__} {key}"))
