from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Label = Literal["Время", "Место", "Количество", "Участник", "Другое"]
Method = Literal["BoW", "TF-IDF"]
Metric = Literal["macro_f1", "accuracy", "weighted_f1"]


class Info(BaseModel):
    description: str
    model: str
    labels: list[Label]
    default_experiment_id: int


class Health(BaseModel):
    status: str


class Error(BaseModel):
    detail: str


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=256, json_schema_extra={"format": "password"})


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=500, examples=["Где умер Рафаэль Санти?"])
    experiment_id: int = Field(default=1, ge=1, description="Номер модели из GET /experiments")


class PredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    question: str
    experiment_id: int
    label: Label
    confidence: float = Field(ge=0, le=1, description="Вероятность выбранного класса")
    created_at: datetime


class Deleted(BaseModel):
    deleted: int


class ExperimentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: Method
    c: float = Field(ge=0.01, le=10, examples=[0.5], description="Параметр C логистической регрессии")


class ExperimentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    method: Method
    c: float
    status: str
    dataset_version: str


class Metrics(ExperimentOut):
    split: str = "validation"
    macro_f1: float
    accuracy: float
    weighted_f1: float
