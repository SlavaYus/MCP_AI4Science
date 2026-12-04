# diary.md

## 2026-11-27 19:46 — Обзор литературы по ML

### Что сделано
1. Подбор 5 самых цитируемых статей по теме «graph neural network, link prediction» — через `search_papers(sort="cited")`.
2. Подбор 5 самых новых статей по той же теме — через `search_papers(sort="new")`.
3. Получение абстракта статьи «Attention Is All You Need» — через `get_paper`.
4. Получение 5 самых цитируемых работ, цитирующих «Attention Is All You Need» — через `get_citations(sort="cited")`.
5. Получение 5 самых новых работ, цитируемых «Attention Is All You Need» — через `get_references(sort="new")`.
6. Получение первых 600 символов полного текста статьи — через `get_paper_text(max_chars=600)`.
7. Генерация отчёта `report/test_report.md`.
8. Создание `checks/check_test_report.py` (директория отсутствовала в проекте).
9. Запуск проверки — 8/8 тестов пройдены.

### Результат проверки
`python3 checks/check_test_report.py` → код 0, все тесты пройдены.

## 2026-11-27 20:10 — Инструкции, Goose-конфиг, лимиты

### Что сделано
1. Написан `README.md` — как запускать MCP (stdio, автономный сценарий,
   тесты, подключение к Goose, лимиты, воспроизводимость).
2. Создан `config.yaml` — регистрация `arxiv-mcp` в Goose + лимиты
   `GOOSE_CONTEXT_LIMIT`/`GOOSE_MAX_TOKENS` = 10000000.
3. Подняты лимиты Goose в `~/.goose` курса: в `.env` (AI4Science) добавлены
   `GOOSE_CONTEXT_LIMIT=10000000` и `GOOSE_MAX_TOKENS=10000000`.
4. Проверена работоспособность сервера: `tools/list` возвращает 6 инструментов.
5. Тесты: 55 passed (в venv курса). Результат зафиксирован git-меткой.

### Результат проверки
`python3 checks/check_test_report.py` → код 0, 8/8 тестов пройдены.

## 2026-11-27 20:40 — Параметр limit и полный текст в md-файле

### Что сделано
1. Подтверждено, что параметр `limit` (по умолчанию 5, максимум 25) принимают
   `search_papers`, `get_references`, `get_citations`. Проверено на живом
   сервере: `limit=3` → 3 статьи, `limit=7` → 7 статей.
2. Подтверждено, что полный текст исходной статьи возвращается в
   Markdown-файл `journal/results/06_fulltext.md` (заголовок + исходный текст).
3. Отчёт `report/work_report.md` дополнен: параметр `limit`, сценарий 0 с
   примерами его использования, описание сохранения полного текста в md.

### Результат проверки
`python3 checks/check_test_report.py` → код 0, 8/8 тестов пройдены.
Тесты: 55 passed.
## 2026-12-04 14:11 — Примеры LightGCN и TuckER

### Что сделано
1. Получена статья «LightGCN: Simplifying and Powering Graph Convolution Network for Recommendation» (He et al., 2020, 7075 цитирований) — через `get_paper`.
2. Получены 5 самых цитируемых работ, цитирующих LightGCN — через `get_citations(sort="cited", limit=5)`.
3. Получены 5 самых новых работ, цитирующих LightGCN — через `get_citations(sort="new", limit=5)`.
4. Получены 5 самых цитируемых работ, цитируемых LightGCN — через `get_references(sort="cited", limit=5)`.
5. Получена статья «TuckER: Tensor Factorization for Knowledge Graph Completion» (Balažević et al., 2019, 1319 цитирований) — через `get_paper`.
6. Получены 3 самых цитируемых работ, цитирующих TuckER — через `get_citations(sort="cited", limit=3)`.
7. Получены 3 самых новых работ, цитирующих TuckER — через `get_citations(sort="new", limit=3)`.
8. Получены 3 самых цитируемых работ, цитируемых TuckER — через `get_references(sort="cited", limit=3)`.
9. Дополнён отчёт `report/test_report.md` разделами 4 (LightGCN) и 5 (TuckER).

### Результат проверки
`python3 checks/check_test_report.py` → ожидается код 0.

