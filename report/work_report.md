# Отчёт о проделанной работе — MCP-сервер поиска статей arXiv

**Автор:** Юсупов Вячеслав

**Проект:** `MCP_AI4Science` — MCP-сервер поиска и анализа научных статей arXiv.

---

## 1. Что было сделано

Разработан MCP-инструмент `arxiv-mcp` — сервер, который даёт агентной среде
(Goose) возможность искать статьи на arXiv и анализировать граф цитирований.
Реализованный функционал полностью покрывает техническое задание:

- поиск статей по списку ключевых слов с двумя режимами сортировки
  (**самые цитируемые** / **самые новые**);
- получение и обработка текста статьи по названию с выводом **абстракта**;
- вывод **5 статей, которые цитирует данная** (исходящие ссылки);
- вывод **5 статей, которые цитируют данную** (входящие цитирования);
- оба вида вывода (цитирующие / цитируемые) поддерживают те же два режима —
  «самые цитируемые» и «самые новые»;
- получение полного текста статьи по названию.

Среда расширена собственным MCP-инструментом, написан автономный сценарий,
который агент выполняет без участия человека. Сценарий переживает обрыв связи
и оставляет журнал, а результат воспроизводится по git-метке `v1.0.0`.

### Набор инструментов (6 штук)

| Инструмент | Назначение | Режимы |
|------------|-----------|--------|
| `search_papers` | 5 самых релевантных статей по списку ключевых слов | `cited` / `new` |
| `get_paper` | статья по названию: **абстракт** + авторы, год, arXiv id, цитирования | — |
| `get_references` | статьи, которые **цитирует** данная (исходящие ссылки) | `cited` / `new` |
| `get_citations` | статьи, которые **цитируют** данную (входящие цитирования) | `cited` / `new` |
| `get_paper_text` | полный текст статьи (ar5iv HTML → PDF + pypdf → абстракт) | — |
| `arxiv_health` | диагностика сети, кэша и журнала | — |

Число выводимых статей регулируется параметром **`limit`** (по умолчанию **5**,
максимум 25) у всех инструментов, возвращающих список: `search_papers`,
`get_references` и `get_citations`.

---

## 2. Принцип работы

### Архитектура

MCP-сервер построен как конвейер из нескольких слоёв, разделяющих транспорт,
бизнес-логику и внешние источники данных:

```
bin/arxiv-mcp  ──►  src/arxiv_mcp/server.py   (FastMCP, инструменты)
                          │
                          ▼
                    service.py                (бизнес-логика, оркестрация)
                     │        │
          ┌──────────┘        └──────────────┐
          ▼                                  ▼
   arxiv_api.py  (arXiv Atom API)     openalex.py  (OpenAlex, граф цитирований)
          │                                  │
          └───────────►  http.py  ◄──────────┘   (HTTP + ретраи + polite-pool)
                            │
                     ┌──────┴──────┐
                     ▼             ▼
                  cache.py     journal (JSONL)
```

### Источники данных

- **arXiv Atom API** (`export.arxiv.org/api/query`) — метаданные статей:
  заголовок, авторы, аннотация (абстракт), дата подачи, arXiv id, категории.
- **OpenAlex** (`api.openalex.org/works`) — граф цитирований: счётчики
  `cited_by_count`, списки `referenced_works` (кого цитирует) и входящие
  цитирования (кто цитирует).
- **ar5iv / arXiv PDF** — полный текст статьи.

### Поток данных при вызове инструмента

1. **Название статьи** (возможно, неточное) резолвится в двух источниках
   параллельно: `arxiv_api.search_title` находит кандидата в arXiv, а
   `openalex.find_work` — в OpenAlex; выбор лучшего совпадения идёт по
   `title_similarity` (порог 55%).
2. Для **цитирований** статья сопоставляется с OpenAlex-работой по DOI
   `10.48550/arxiv.<id>`, после чего читается граф ссылок.
3. Для **поиска по ключевым словам** arXiv возвращает пул кандидатов
   (по релевантности или по дате), затем счётчики цитирований дозапрашиваются
   батчем у OpenAlex, и список ранжируется:
   - `sort="cited"` — по числу цитирований (убывание);
   - `sort="new"` — по дате подачи (убывание).
4. Каждый вызов **пишется в append-only журнал** (JSONL): время, инструмент,
   аргументы, успех/ошибка, время выполнения, версия. Журнал — основа
   сценария без участия человека: он переживает обрыв связи.

### Надёжность

- HTTP-слой с **ретраями** и экспоненциальной задержкой, соблюдением интервала
  arXiv (не чаще 1 запроса в 3 секунды) и `User-Agent`.
- **Дисковый кэш** с TTL; при недоступности сети отдаётся просроченный кэш
  (`CACHE_STALE_OK`) — это даёт offline-режим.
- Инструменты **никогда не бросают исключений** — любой сбой превращается в
  текстовый ответ `ERROR: ...`, понятный модели.

---

## 3. Как запускается

### 3.1. Напрямую (stdio, JSON-RPC 2.0)

Сервер читает запросы из stdin и отвечает в stdout (протокол MCP):

```bash
cd /home/yusupov/Agent_shad/MCP_AI4Science
./bin/arxiv-mcp
```

Проверка одним запросом `tools/list`:

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"probe","version":"0"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized","params":{}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' \
  | ./bin/arxiv-mcp
```

Точка входа `bin/arxiv-mcp` сама находит подходящий Python (venv курса, затем
локальный `.venv`, затем системный) и поднимает `PYTHONPATH` на `src/`.

### 3.2. Подключение к Goose

Постоянная регистрация в `config.yaml` (файл прилагается в репозитории):

```yaml
extensions:
  arxiv:
    enabled: true
    type: stdio
    name: arxiv
    cmd: /home/yusupov/Agent_shad/MCP_AI4Science/bin/arxiv-mcp
    args: []
    envs:
      PYTHONPATH: /home/yusupov/Agent_shad/MCP_AI4Science/src
    timeout: 180
```

Либо аргументом командной строки без файла конфигурации:

```bash
goose session \
  --with-extension 'arxiv:/home/yusupov/Agent_shad/MCP_AI4Science/bin/arxiv-mcp'
```

В среде курса MCP уже зарегистрирован в `recipes/ai4science.yaml`
(секция `extensions` → `arxiv`), поэтому `ai4science run` / `session` видят
инструмент автоматически.

### 3.3. Автономный сценарий без участия человека

```bash
python3 scripts/scenario.py               # полный прогон 6 шагов
python3 scripts/scenario.py --resume      # продолжить после обрыва
python3 scripts/scenario.py --fresh       # сбросить чекпоинт
python3 scripts/scenario.py --inject-failure-at 3   # имитация обрыва связи
python3 scripts/scenario.py --offline     # только кэш, без сети
```

Сценарий поднимает сервер как дочерний процесс, выполняет все 6 инструментов
в обоих режимах, пишет журнал `journal/scenario.jsonl` (одна строка = одна
попытка) и чекпоинт `journal/checkpoint.json`, ответы сохраняет в
`journal/results/`. При обрыве связи сервер перезапускается и работа
продолжается с чекпоинта.

### 3.4. Тесты и проверка готовности

```bash
# тесты (нужен venv курса с совместимым pydantic)
/home/yusupov/Agent_shad/AI4Science/.venv/bin/python -m pytest -q

# критерий готовности (код 0 — принято)
python3 checks/check_test_report.py
```

---

## 4. Примеры использования в разных сценариях

### Сценарий 0 — указание числа выводимых статей (limit)

Все инструменты, возвращающие список статей, принимают параметр `limit`
(по умолчанию **5**, максимум 25). Например, подбор трёх самых цитируемых
статей вместо пяти:

```
search_papers(keywords = "graph neural network, link prediction",
              sort = "cited", limit = 3)
```

`get_references` и `get_citations` принимают тот же параметр:

```
get_citations(title = "Attention Is All You Need", sort = "cited", limit = 10)
get_references(title = "Attention Is All You Need", sort = "new", limit = 2)
```

Проверено на живом сервере: `limit=3` возвращает ровно 3 статьи, `limit=7` —
ровно 7. Если `limit` не указан, инструмент возвращает 5 статей.

### Сценарий 1 — подбор литературы по теме (самые цитируемые)

Запрос к инструменту `search_papers`:

```
keywords = "graph neural network, link prediction", sort = "cited", limit = 5
```

Результат — 5 наиболее цитируемых статей по теме. Фрагмент вывода:

> ## Поиск: graph neural network, link prediction — самые цитируемые
> 1. **Link Prediction Based on Graph Neural Networks** (2018) — цитирований: 2148
>    Авторы: Muhan Zhang, Yixin Chen
>    arXiv: https://arxiv.org/abs/1802.09691

### Сценарий 2 — то же, но самые новые

```
keywords = "graph neural network, link prediction", sort = "new", limit = 5
```

Возвращаются свежие публикации (2026 год), например «DLS: Dual-Logic Graph
Neural Networks …» и др.

### Сценарий 3 — абстракт конкретной статьи

Запрос к инструменту `get_paper`:

```
title = "Attention Is All You Need"
```

Вывод: заголовок, авторы (Vaswani и др.), год 2017, arXiv id, число
цитирований (128 030), ссылок в статье (94) и полный абстракт про Transformer.

### Сценарий 4 — кто цитирует статью (самые цитируемые)

Запрос к инструменту `get_citations`:

```
title = "Attention Is All You Need", sort = "cited", limit = 5
```

Результат — BERT (96 362), AlphaFold (51 634), Swin Transformer (50 313),
Latent Diffusion Models (38 191), DETR (26 429).

### Сценарий 5 — кого цитирует статья (самые новые)

Запрос к инструменту `get_references`:

```
title = "Attention Is All You Need", sort = "new", limit = 5
```

Возвращаются наиболее свежие работы из списка литературы статьи.

### Сценарий 6 — полный текст статьи

Запрос к инструменту `get_paper_text`:

```
title = "Attention Is All You Need", max_chars = 600
```

Возвращаются первые 600 символов извлечённого текста (по цепочке
ar5iv HTML → PDF + pypdf → абстракт как деградация). Полный текст исходной
статьи сохраняется в Markdown-файл `journal/results/06_fulltext.md` — ответ
инструмента форматируется как Markdown-документ (заголовок с arXiv id +
исходный текст), который сценарий записывает в `.md`-файл. Фрагмент файла:

```markdown
# Attention Is All You Need (arXiv:1706.03762v7)
Источник текста: ar5iv HTML, символов: 49046

```text
Provided proper attribution is provided, Google hereby grants permission ...
```

### Сценарий 7 — диагностика

Запрос `arxiv_health()` — проверка доступности arXiv/OpenAlex, статистика кэша
и путь к журналу; полезно при сетевых ошибках.

Полные ответы всех шагов автономного сценария сохранены в
`journal/results/01_search_cited.md` … `06_fulltext.md`.

---

## 5. Результаты проверки

- Автономный сценарий: **6/6 шагов** выполнено, провалов нет.
- Тесты: **55 passed** (pytest, в venv курса).
- Критерий готовности: `python3 checks/check_test_report.py` → **8/8 passed,
  код 0**.
- Проверка сервера: `tools/list` возвращает 6 инструментов.

---

## 6. Воспроизводимость

Результат зафиксирован git-меткой **`v1.0.0`**:

```bash
git tag            # список меток, напр. v1.0.0
git checkout v1.0.0
```

---

## 7. Приложения

- `journal/results/01_search_cited.md` … `06_fulltext.md` — ответы инструментов.
- `journal/scenario.jsonl`, `journal/checkpoint.json` — журнал и чекпоинт.
- `report/test_report.md` — сводный отчёт (проверяется `checks/`).
- `config.yaml` — шаблон регистрации MCP в Goose.
