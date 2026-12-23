from contextlib import asynccontextmanager
from typing import get_args

from fastapi import Depends, FastAPI, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from auth import issue_token, require_admin
from database import Experiment, Prediction, engine, get_db
from model import predict, run_experiment, train
from schemas import (
    Deleted, Error, ExperimentIn, ExperimentOut, Health, Info, Label, Login,
    Metric, Metrics, PredictionOut, Question, Token,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    with Session(engine) as db:
        if db.get(Experiment, 1) is None:
            db.add(run_experiment("BoW", 1.0))
            db.add(run_experiment("TF-IDF", 1.0))
            db.commit()
        train("BoW", 1.0)
    yield


app = FastAPI(
    title="Тип вопроса SberQuAD",
    description=(
        "Отправьте вопрос в POST /forward. Результат появится в GET /history. "
        "Для удаления истории и запуска эксперимента получите токен в POST /token "
        "и вставьте его в Authorize."
    ),
    lifespan=lifespan,
)

AUTH_ERRORS = {
    401: {"model": Error, "description": "Нет токена, он неверный или истёк"},
    403: {"model": Error, "description": "Нет прав администратора"},
}
NOT_FOUND = {404: {"model": Error, "description": "Эксперимент не найден"}}


def find_experiment(experiment_id: int, db: Session = Depends(get_db)):
    experiment = db.get(Experiment, experiment_id)
    if experiment is None:
        raise HTTPException(404, "Эксперимент не найден")
    return experiment


@app.get("/info", response_model=Info, tags=["Сервис"], summary="Что делает сервис")
def info():
    return Info(
        description="Определяет по тексту вопроса, что хочет узнать автор.",
        model="Логистическая регрессия с BoW или TF-IDF",
        labels=list(get_args(Label)),
        default_experiment_id=1,
    )


@app.get("/health", response_model=Health, tags=["Сервис"], summary="Проверить готовность",
         responses={503: {"model": Error, "description": "База или модель недоступна"}})
def health(db: Session = Depends(get_db)):
    try:
        db.scalar(select(Prediction.id).limit(1))
        if db.get(Experiment, 1) is None:
            raise HTTPException(503, "Основная модель недоступна")
    except SQLAlchemyError:
        raise HTTPException(503, "База данных недоступна")
    return Health(status="ok")


@app.post("/token", response_model=Token, tags=["Сервис"], summary="Получить JWT на 30 минут",
          responses={401: {"model": Error, "description": "Неверный логин или пароль"}})
def login(data: Login):
    """Введите ADMIN_USER и ADMIN_PASSWORD из вашего файла .env."""
    return issue_token(data)


@app.post("/forward", response_model=PredictionOut, tags=["Вопросы"],
          summary="Определить тип вопроса и сохранить результат",
          responses={**NOT_FOUND, 400: {"model": Error, "description": "Текст без букв и цифр"}})
def forward(data: Question, db: Session = Depends(get_db)):
    if not any(char.isalnum() for char in data.question):
        raise HTTPException(400, "Введите вопрос с буквами или цифрами")
    experiment = find_experiment(data.experiment_id, db)
    label, confidence = predict(data.question, experiment)
    result = Prediction(
        question=data.question, experiment_id=experiment.id, label=label, confidence=confidence
    )
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


@app.get("/history", response_model=list[PredictionOut], tags=["Вопросы"],
         summary="Показать историю от новых записей к старым")
def history(
    label: Label | None = Query(None, description="Тип вопроса"),
    limit: int = Query(10, ge=1, le=100, description="Сколько записей вернуть"),
    offset: int = Query(0, ge=0, description="Сколько записей пропустить"),
    db: Session = Depends(get_db),
):
    query = select(Prediction).order_by(Prediction.id.desc())
    if label is not None:
        query = query.where(Prediction.label == label)
    return db.scalars(query.offset(offset).limit(limit)).all()


@app.get("/history/{prediction_id}", response_model=PredictionOut, tags=["Вопросы"],
         summary="Найти запись по номеру",
         responses={404: {"model": Error, "description": "Запись не найдена"}})
def history_item(prediction_id: int, db: Session = Depends(get_db)):
    item = db.get(Prediction, prediction_id)
    if item is None:
        raise HTTPException(404, "Запись не найдена")
    return item


@app.delete("/history", response_model=Deleted, tags=["Вопросы"], summary="Очистить всю историю",
            dependencies=[Depends(require_admin)], responses=AUTH_ERRORS)
def clear_history(db: Session = Depends(get_db)):
    result = db.execute(delete(Prediction))
    db.commit()
    return Deleted(deleted=result.rowcount)


@app.get("/experiments", response_model=list[ExperimentOut], tags=["Эксперименты"],
         summary="Посмотреть параметры моделей и версию данных")
def experiments(db: Session = Depends(get_db)):
    return db.scalars(select(Experiment).order_by(Experiment.id)).all()


@app.get("/experiments/{experiment_id}/metrics", response_model=Metrics, tags=["Эксперименты"],
         summary="Посмотреть метрики на 285 проверочных вопросах", responses=NOT_FOUND)
def metrics(experiment: Experiment = Depends(find_experiment)):
    return experiment


@app.get("/models/compare", response_model=list[Metrics], tags=["Эксперименты"],
         summary="Сравнить модели от лучшей к худшей по выбранной метрике")
def compare(metric: Metric = "macro_f1", db: Session = Depends(get_db)):
    column = getattr(Experiment, metric)
    return db.scalars(select(Experiment).order_by(column.desc(), Experiment.id)).all()


@app.post("/experiments", status_code=201, response_model=Metrics, tags=["Эксперименты"],
          summary="Обучить модель с новыми параметрами", dependencies=[Depends(require_admin)],
          responses={**AUTH_ERRORS, 400: {"model": Error, "description": "Параметры уже есть"}})
def create_experiment(data: ExperimentIn, db: Session = Depends(get_db)):
    """Выберите BoW или TF-IDF и значение C. Полученный id можно передать в /forward."""
    experiment = run_experiment(data.method, data.c)
    db.add(experiment)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, "Эксперимент с такими параметрами уже есть")
    db.refresh(experiment)
    return experiment
