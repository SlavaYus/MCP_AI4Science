#!/usr/bin/env python3
"""Автономный сценарий arxiv_mcp: 6 шагов, журнал, чекпоинт, устойчивость к обрыву.

Что делает:
  1. поднимает MCP-сервер `bin/arxiv-mcp` как дочерний процесс (stdio, JSON-RPC);
  2. выполняет фиксированный сценарий из 6 шагов (все инструменты, оба режима);
  3. пишет append-only журнал `journal/scenario.jsonl` (одна строка = попытка);
  4. после каждого успешного шага обновляет `journal/checkpoint.json`;
  5. при обрыве связи/падении сервера перезапускает его и продолжает с чекпоинта;
  6. сохраняет ответы в `journal/results/<step>.md` (приложения к отчёту).

Запуск:
    python3 scripts/scenario.py                 # полный прогон
    python3 scripts/scenario.py --resume        # продолжить прерванный
    python3 scripts/scenario.py --fresh         # сбросить чекпоинт и начать заново
    python3 scripts/scenario.py --inject-failure-at 3   # имитировать обрыв на шаге 3
    python3 scripts/scenario.py --offline       # только кэш (сеть не нужна)

Коды возврата: 0 — все шаги ok; 1 — есть провалы; 2 — сервер не поднялся.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SERVER = REPO / "bin" / "arxiv-mcp"
JOURNAL_DIR = REPO / "journal"
JOURNAL = JOURNAL_DIR / "scenario.jsonl"
CHECKPOINT = JOURNAL_DIR / "checkpoint.json"
RESULTS = JOURNAL_DIR / "results"

# --------------------------------------------------------------------------
# сценарий: 6 шагов, покрывающих все инструменты и оба режима сортировки
# --------------------------------------------------------------------------
STEPS = [
    {
        "id": "01_search_cited",
        "tool": "search_papers",
        "args": {"keywords": "graph neural network, link prediction",
                 "sort": "cited", "limit": 5},
        "expect": ["самые цитируемые", "arxiv.org/abs/"],
        "why": "подбор по ключевым словам, режим «самые цитируемые»",
    },
    {
        "id": "02_search_new",
        "tool": "search_papers",
        "args": {"keywords": "graph neural network, link prediction",
                 "sort": "new", "limit": 5},
        "expect": ["самые новые", "arxiv.org/abs/"],
        "why": "подбор по ключевым словам, режим «самые новые»",
    },
    {
        "id": "03_get_paper",
        "tool": "get_paper",
        "args": {"title": "Attention Is All You Need"},
        "expect": ["Абстракт", "Цитирований"],
        "why": "статья по названию: абстракт + метаданные",
    },
    {
        "id": "04_citations_cited",
        "tool": "get_citations",
        "args": {"title": "Attention Is All You Need", "sort": "cited", "limit": 5},
        "expect": ["Цитирующие статьи", "самые цитируемые"],
        "why": "кто цитирует, режим «самые цитируемые»",
    },
    {
        "id": "05_references_new",
        "tool": "get_references",
        "args": {"title": "Attention Is All You Need", "sort": "new", "limit": 5},
        "expect": ["Цитируемые статьи", "самые новые"],
        "why": "кого цитирует статья, режим «самые новые»",
    },
    {
        "id": "06_fulltext",
        "tool": "get_paper_text",
        "args": {"title": "Attention Is All You Need", "max_chars": 1200},
        "expect": ["```text"],
        "why": "полный текст статьи по названию",
    },
]


# --------------------------------------------------------------------------
# минимальный MCP-клиент (stdio, newline-delimited JSON-RPC 2.0)
# --------------------------------------------------------------------------
class McpError(RuntimeError):
    pass


class McpClient:
    def __init__(self, cmd: list[str], env: dict | None = None, timeout: float = 180.0):
        self.cmd = cmd
        self.env = env
        self.timeout = timeout
        self.proc: subprocess.Popen | None = None
        self._q: queue.Queue = queue.Queue()
        self._id = 0
        self._reader: threading.Thread | None = None

    # -- lifecycle ---------------------------------------------------------
    def start(self) -> None:
        self.proc = subprocess.Popen(
            self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1,
            env=self.env,
        )
        self._q = queue.Queue()
        self._reader = threading.Thread(target=self._pump, daemon=True)
        self._reader.start()
        self.request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "arxiv-scenario", "version": "1.0"},
        })
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _pump(self) -> None:
        assert self.proc and self.proc.stdout
        for line in self.proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                self._q.put(json.loads(line))
            except json.JSONDecodeError:
                continue
        self._q.put(None)  # EOF

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def kill(self) -> None:
        """Имитация обрыва связи: процесс убит без корректного завершения."""
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=5)

    @property
    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    # -- rpc ---------------------------------------------------------------
    def _send(self, msg: dict) -> None:
        if not self.alive:
            raise McpError("сервер не запущен")
        assert self.proc and self.proc.stdin
        try:
            self.proc.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError) as e:
            raise McpError(f"обрыв канала: {e}") from e

    def request(self, method: str, params: dict) -> dict:
        self._id += 1
        rid = self._id
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        deadline = time.time() + self.timeout
        while True:
            left = deadline - time.time()
            if left <= 0:
                raise McpError(f"таймаут {self.timeout:.0f}с на {method}")
            try:
                msg = self._q.get(timeout=left)
            except queue.Empty:
                raise McpError(f"таймаут {self.timeout:.0f}с на {method}") from None
            if msg is None:
                raise McpError("сервер закрыл поток (обрыв связи)")
            if msg.get("id") != rid:
                continue  # нотификация или чужой ответ
            if "error" in msg:
                raise McpError(f"{method}: {msg['error']}")
            return msg.get("result", {})

    def call_tool(self, name: str, args: dict) -> str:
        res = self.request("tools/call", {"name": name, "arguments": args})
        parts = []
        for c in res.get("content") or []:
            if c.get("type") == "text":
                parts.append(c.get("text", ""))
        text = "\n".join(parts)
        if res.get("isError"):
            raise McpError(text or "tool returned isError")
        return text


# --------------------------------------------------------------------------
# журнал и чекпоинт
# --------------------------------------------------------------------------
def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log_event(event: dict) -> None:
    JOURNAL_DIR.mkdir(parents=True, exist_ok=True)
    with open(JOURNAL, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def load_checkpoint() -> dict:
    if CHECKPOINT.exists():
        try:
            return json.loads(CHECKPOINT.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"run_id": datetime.now().strftime("%Y%m%dT%H%M%S"), "completed": [],
            "started": now()}


def save_checkpoint(cp: dict) -> None:
    JOURNAL_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CHECKPOINT.with_suffix(".tmp")
    tmp.write_text(json.dumps(cp, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, CHECKPOINT)


# --------------------------------------------------------------------------
# исполнение шага с ретраями и перезапуском сервера
# --------------------------------------------------------------------------
def run_step(client: McpClient, step: dict, env: dict, max_attempts: int = 3) -> tuple[bool, str, int]:
    """Вернуть (ok, text, attempts). Перезапускает сервер при обрыве."""
    last_err = ""
    for attempt in range(1, max_attempts + 1):
        started = time.time()
        try:
            if not client.alive:
                client.start()
            text = client.call_tool(step["tool"], step["args"])
            missing = [m for m in step["expect"] if m not in text]
            if missing:
                raise McpError(f"в ответе нет ожидаемых маркеров: {missing}")
            if text.lstrip().startswith("ERROR"):
                raise McpError(text.splitlines()[0][:200])
            log_event({"ts": now(), "step": step["id"], "tool": step["tool"],
                       "attempt": attempt, "status": "ok",
                       "elapsed_ms": int((time.time() - started) * 1000),
                       "chars": len(text)})
            return True, text, attempt
        except McpError as e:
            last_err = str(e)
            log_event({"ts": now(), "step": step["id"], "tool": step["tool"],
                       "attempt": attempt, "status": "retry" if attempt < max_attempts else "failed",
                       "elapsed_ms": int((time.time() - started) * 1000),
                       "error": last_err})
            if attempt < max_attempts:
                client.stop()
                time.sleep(min(2 ** attempt, 8))
    return False, f"ERROR: {last_err}", max_attempts


def main() -> int:
    ap = argparse.ArgumentParser(description="Автономный сценарий arxiv_mcp")
    ap.add_argument("--resume", action="store_true", help="продолжить с чекпоинта")
    ap.add_argument("--fresh", action="store_true", help="сбросить чекпоинт")
    ap.add_argument("--offline", action="store_true", help="только кэш, без сети")
    ap.add_argument("--inject-failure-at", type=int, default=0, metavar="N",
                    help="убить сервер перед шагом N (имитация обрыва связи)")
    ap.add_argument("--max-attempts", type=int, default=3)
    args = ap.parse_args()

    if args.fresh and CHECKPOINT.exists():
        CHECKPOINT.unlink()
    cp = load_checkpoint() if args.resume else {"run_id": datetime.now().strftime("%Y%m%dT%H%M%S"),
                                                "completed": [], "started": now()}
    if not args.resume:
        save_checkpoint(cp)

    env = os.environ.copy()
    env.setdefault("PYTHONPATH", str(REPO / "src"))
    if args.offline:
        env["ARXIV_MCP_STALE_OK"] = "1"
        env["ARXIV_MCP_RETRIES"] = "1"
        env["ARXIV_MCP_TIMEOUT"] = "5"

    RESULTS.mkdir(parents=True, exist_ok=True)
    log_event({"ts": now(), "event": "run_start", "run_id": cp["run_id"],
               "resume": args.resume, "offline": args.offline,
               "completed_before": list(cp["completed"])})

    client = McpClient([str(SERVER)], env=env)
    try:
        client.start()
    except Exception as e:  # noqa: BLE001
        print(f"не удалось поднять сервер: {e}", file=sys.stderr)
        return 2

    failed: list[str] = []
    try:
        for idx, step in enumerate(STEPS, 1):
            if step["id"] in cp["completed"]:
                print(f"[{idx}/{len(STEPS)}] {step['id']}: пропущен (чекпоинт)")
                log_event({"ts": now(), "step": step["id"], "status": "skipped"})
                continue

            if args.inject_failure_at == idx:
                print(f"[{idx}/{len(STEPS)}] ИНЪЕКЦИЯ ОБРЫВА: убиваю сервер перед шагом")
                log_event({"ts": now(), "step": step["id"], "status": "injected_failure"})
                client.kill()

            print(f"[{idx}/{len(STEPS)}] {step['id']}: {step['why']} ...", flush=True)
            ok, text, attempts = run_step(client, step, env, args.max_attempts)
            if ok:
                (RESULTS / f"{step['id']}.md").write_text(text, encoding="utf-8")
                cp["completed"].append(step["id"])
                save_checkpoint(cp)
                print(f"    ok ({attempts} попыт., {len(text)} симв.)")
            else:
                failed.append(step["id"])
                print(f"    FAILED: {text[:160]}")
    finally:
        client.stop()

    summary = {"run_id": cp["run_id"], "total": len(STEPS),
               "completed": len(cp["completed"]), "failed": failed,
               "finished": now()}
    log_event({"ts": now(), "event": "run_end", **summary})
    (JOURNAL_DIR / "scenario_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nИтог: {summary['completed']}/{summary['total']} шагов, "
          f"провалов: {len(failed)}. Журнал: {JOURNAL}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
