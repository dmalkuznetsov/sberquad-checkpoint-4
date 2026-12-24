# Чекпоинт 4 - Сервис на FastAPI

Индивидуальная работа, группа BASE.

Сервис определяет тип вопроса. Например, «Где умер Рафаэль Санти?» — это «Место»,
а «Сколько дней в году?» — «Количество».

## Запуск

Нужны Git, Python 3 и Docker с Compose. Запустите Docker и откройте терминал.
Если вы уже в папке проекта, начните с `python3 init_env.py`.

```bash
git clone https://github.com/dmalkuznetsov/sberquad-checkpoint-4.git
cd sberquad-checkpoint-4
python3 init_env.py
docker compose up --build -d --wait
```

`init_env.py` создаст файл `.env` с логином и паролями.
При первом запуске Alembic создаст таблицы в PostgreSQL, а сервис обучит две модели.

Откройте [GET /health](http://localhost:8000/health). Ответ `{"status":"ok"}` означает, что сервис готов.
Все пять типов вопросов есть в [GET /info](http://localhost:8000/info).

## Как отправить вопрос

1. Откройте [Swagger UI](http://localhost:8000/docs) в браузере. Вход не нужен.
2. Откройте `POST /forward` → **Try it out** и замените содержимое **Request body** на этот пример.

   ```json
   {"question":"Где умер Рафаэль Санти?"}
   ```

3. Нажмите **Execute**. Ответ появится ниже в разделе **Server response**.

`label` покажет тип вопроса («Место»), `confidence` — уверенность модели (около 0,83),
`id` — номер записи в истории. Замените вопрос на «Когда родился Пушкин?» и снова нажмите **Execute**. Теперь в `label` будет «Время».

### Запрос через терминал

```bash
curl -X POST http://localhost:8000/forward \
  -H "Content-Type: application/json" \
  -d '{"question":"Где умер Рафаэль Санти?"}'
```

## История вопросов

[GET /history](http://localhost:8000/history) покажет последние 10 запросов.
Если в ответе было `"id": 1`, откройте [GET /history/1](http://localhost:8000/history/1).

Эта команда покажет до пяти последних вопросов с меткой «Место».

```bash
curl -G http://localhost:8000/history --data-urlencode "label=Место" -d "limit=5" -d "offset=0"
```

`limit` задаёт число записей, `offset` — сколько пропустить.
Для следующих пяти записей замените `offset=0` на `offset=5`.

## Модели

В `questions.csv` собрано 2 000 вопросов SberQuAD из чекпоинта 3.
Для обучения взяли 1 429 вопросов, для проверки — 285, для итогового теста — 286.
Вопросы к одному тексту всегда попадают в одну группу.

Обе модели используют логистическую регрессию. Первая считает слова (BoW),
вторая учитывает их редкость (TF-IDF). При локальной проверке Macro-F1 составил
0,758 для BoW и 0,701 для TF-IDF.
По умолчанию выбран BoW. На тесте он верно определил тип 243 из 286 вопросов.

| Запрос | Что покажет |
| --- | --- |
| [GET /experiments](http://localhost:8000/experiments) | Номера моделей, параметры и версию данных |
| [GET /experiments/1/metrics](http://localhost:8000/experiments/1/metrics) | Результаты первой модели на 285 проверочных вопросах |
| [GET /models/compare?metric=accuracy](http://localhost:8000/models/compare?metric=accuracy) | Сравнение моделей по доле верных ответов |

Для проверки второй модели (TF-IDF) добавьте в `POST /forward` поле `experiment_id`.

```json
{"question":"Где умер Рафаэль Санти?","experiment_id":2}
```

## Как получить токен

Токен нужен для обучения новой модели и очистки истории.

1. В [Swagger UI](http://localhost:8000/docs) откройте `POST /token` и нажмите **Try it out**.
2. Из файла `.env` скопируйте значение после `ADMIN_USER=` в поле `username`, а после `ADMIN_PASSWORD=` — в `password`. Нажмите **Execute**.
3. Нажмите **Authorize**, вставьте значение `access_token` без кавычек и подтвердите вход. Токен действует 30 минут.

Теперь `POST /experiments` с телом `{"method":"BoW","c":0.5}` обучит новую модель.
Для проверки новой модели замените `2` в примере выше на полученный `id`.

**Важно.** `DELETE /history` удалит всю историю вопросов.

## Тесты и остановка

Пока сервис работает, запустите тесты. Они используют отдельную временную базу.

```bash
docker compose exec api python -m pytest -q -p no:cacheprovider
```

Остановка — `docker compose down`. История сохранится.
Повторный запуск — `docker compose up -d --wait`.
