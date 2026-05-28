# Prompt Builder

Учебное Flask-приложение для практики prompt engineering и настройки параметров LLM.

## Что умеет

- загружает готовые шаблоны из `prompts.json`;
- позволяет выбрать один из готовых вопросов или ввести собственный;
- собирает финальный prompt из отмеченных полей;
- для полей `role`, `context` и `test_input` умеет отдельно запрашивать генерацию у OpenAI;
- принимает параметры `temperature` и `max_tokens`;
- отправляет запрос в OpenAI API;
- показывает ответ модели ниже формы;
- сбрасывает форму кнопкой очистки.

## Структура данных

- `prompts.json` содержит примеры prompt-шаблонов;
- `answer_format.json` задаёт целевой формат ответа модели;
- `.env` хранит секреты и настройки API.

## Установка

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Скопируйте `.env.example` в `.env` и заполните минимум:

```dotenv
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-5.4-nano-2026-03-17
```

## Запуск

```powershell
flask --app prompt_builder.web run --debug
```

После запуска откройте адрес из консоли Flask.

## Тесты

```powershell
pytest
```

## Примечания

- приложение использует HTMX для отправки основной формы без перезагрузки страницы;
- кнопки генерации полей работают через отдельный JSON-endpoint;
- если вы меняете модель, обновите `OPENAI_MODEL` в `.env`;
- если хотите доработать структуру ответа, правьте `answer_format.json`.

