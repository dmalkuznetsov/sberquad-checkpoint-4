import os
from datetime import datetime

from sqlalchemy import URL, ForeignKey, UniqueConstraint, create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


def database_url():
    if "DATABASE_URL" in os.environ:
        return os.environ["DATABASE_URL"]
    return URL.create(
        "postgresql+psycopg",
        username="questions",
        password=os.environ["POSTGRES_PASSWORD"],
        host="db",
        database="questions",
    )


engine = create_engine(database_url(), pool_pre_ping=True)


class Base(DeclarativeBase):
    pass


class Experiment(Base):
    __tablename__ = "experiments"
    __table_args__ = (UniqueConstraint("method", "c", name="unique_config"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    method: Mapped[str]
    c: Mapped[float]
    dataset_version: Mapped[str] = mapped_column(default="SberQuAD-2000-v1")
    status: Mapped[str] = mapped_column(default="done")
    macro_f1: Mapped[float]
    accuracy: Mapped[float]
    weighted_f1: Mapped[float]


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(primary_key=True)
    experiment_id: Mapped[int] = mapped_column(ForeignKey("experiments.id"))
    question: Mapped[str]
    label: Mapped[str]
    confidence: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


def get_db():
    with Session(engine) as db:
        yield db
