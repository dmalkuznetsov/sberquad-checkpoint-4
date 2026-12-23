# Какой тип у вопроса?

Индивидуальный проект для чекпоинта 4, группа BASE.

Сервис определяет, что хочет узнать автор вопроса. Он относит вопрос
к одному из пяти классов. Это время, место, количество, участник или другое. Например, для вопроса
«Где умер Рафаэль Санти?» модель выберет «Место».

## Запуск

Нужны Git, Docker с Compose и Python 3 для создания файла с паролями.

```bash
git clone --branch checkpoint-4 https://github.com/dmalkuznetsov/sberquad-checkpoint-4.git
cd sberquad-checkpoint-4
python3 init_env.py
docker compose up --build -d --wait
```

Скрипт один раз создаёт `.env`. Можно заполнить его вручную по образцу
`.env.example`. При запуске Alembic создаёт таблицы в PostgreSQL, а сервис обучает модели.

Откройте [Swagger UI](http://localhost:8000/docs). Для проверки готовности есть
[GET /health](http://localhost:8000/health), для описания сервиса — [GET /info](http://localhost:8000/info).

## Пример

```bash
curl -X POST http://localhost:8000/forward \
  -H "Content-Type: application/json" \
  -d '{"question":"Где умер Рафаэль Санти?"}'
```

В ответе будут `"label": "Место"`, `"confidence": 0.8321`, номер и время записи.
История общая. Не отправляйте личные данные.

```bash
curl -G http://localhost:8000/history --data-urlencode "label=Место" -d "limit=5" -d "offset=0"
```

`limit` задаёт размер страницы, `offset` — сколько записей пропустить.
Одну запись можно открыть по её номеру, например `GET /history/1`.

## Модели

В `questions.csv` есть 2 000 вопросов SberQuAD с разметкой из чекпоинта 3.
Вопросы из одного контекста попали в одну часть выборки. Для обучения взято
1 429 вопросов, для проверки — 285, для итогового теста — 286.

Обе модели используют логистическую регрессию. Первая считает слова (BoW),
вторая учитывает их редкость (TF-IDF). На проверке Macro-F1 составил 0,758 и 0,701.
По умолчанию выбран BoW. На тесте он верно определил тип 243 из 286 вопросов.

| Запрос | Что покажет |
| --- | --- |
| `GET /experiments` | Номера моделей, параметры и версию данных |
| `GET /experiments/1/metrics` | Метрики первой модели на проверочной выборке |
| `GET /models/compare?metric=accuracy` | Сравнение моделей по доле верных ответов |

Чтобы попробовать TF-IDF, добавьте в JSON для `/forward` поле `"experiment_id": 2`.

## Действия с токеном

1. В [Swagger UI](http://localhost:8000/docs) откройте `POST /token` и нажмите **Try it out**.
2. Введите в `username` и `password` значения `ADMIN_USER` и `ADMIN_PASSWORD` из `.env`. Нажмите **Execute**.
3. Скопируйте значение `access_token` без кавычек в **Authorize**. Токен действует 30 минут.

Теперь `POST /experiments` с телом `{"method":"BoW","c":0.5}` обучит новую модель.
Её номер можно использовать в `/forward`. Запрос `DELETE /history` удалит всю историю вопросов.

## Тесты и остановка

```bash
docker compose exec api python -m pytest -q -p no:cacheprovider
docker compose down
```

Тесты используют отдельную временную базу. При остановке контейнеров история сохраняется.

В основе API — примеры из лекции BASE от 1 декабря 2026 года по FastAPI.
Проверка данных разобрана на 37-й минуте, зависимости — на 59-й, фильтры — на 71-й.
