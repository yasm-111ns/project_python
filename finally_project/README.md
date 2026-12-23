# Live Chat

Чат в реальном времени: комнаты, сообщения, редактирование и удаление, отправка файлов, индикатор «печатает».

- Backend: Python, FastAPI, SQLAlchemy (SQLite), WebSocket
- Frontend: React, Vite

## Что нужно установить

- Python 3.10 или новее
- Node.js 18 или новее

## Установка

Все команды выполняются в терминале из папки проекта (там, где лежат `backend` и `frontend`).

**1. Backend**

```
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
cd ..
```

Для Linux и macOS вместо `venv\Scripts\activate` команда: `source venv/bin/activate`.

**2. Frontend и вспомогательные пакеты**

```
npm install
```

Эта команда ставит пакеты в корне проекта и сама устанавливает пакеты для `frontend`.

## Запуск

**Всё одной командой** (виртуальное окружение должно быть активировано, см. шаг 1):

```
npm run dev
```

**Или по отдельности, в двух терминалах:**

Терминал 1 (backend):
```
cd backend
venv\Scripts\activate
python -m uvicorn main:app --reload --port 8000
```

Терминал 2 (frontend):
```
cd frontend
npm run dev
```

## Как пользоваться

1. Откройте в браузере http://localhost:5173
2. Введите имя и войдите.
3. Создайте комнату или выберите существующую.
4. Чтобы проверить чат, откройте вторую вкладку и войдите под другим именем. Сообщения появляются сразу, без перезагрузки.

Backend работает на http://localhost:8000. Документация API: http://localhost:8000/docs

## Структура

```
backend/
  main.py            сервер: REST API и WebSocket
  models.py          таблицы базы данных
  schemas.py         схемы данных
  database.py        подключение к SQLite (файл chat.db создаётся сам)
  requirements.txt   Python-пакеты
frontend/
  src/               React-приложение
  package.json       пакеты фронтенда
package.json         общие команды запуска
```

## Частые проблемы

- `uvicorn не является командой`: запускайте через `python -m uvicorn ...`, как в инструкции.
- Страница не открывается (`ERR_CONNECTION_REFUSED`): не запущен frontend, выполните `npm run dev`.
- Чат не отправляет сообщения: не запущен backend, он должен работать на порту 8000.
- `pip install` пишет про SOCKS: выполните `set ALL_PROXY=` и `set HTTPS_PROXY=` и повторите.
