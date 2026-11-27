#!/usr/bin/env python3
"""Проверка отчёта по обзору литературы."""
import sys
import os
import re

REPORT_PATH = os.path.join(os.path.dirname(__file__), "..", "report", "test_report.md")

def check():
    if not os.path.isfile(REPORT_PATH):
        print(f"FAIL: {REPORT_PATH} не найден")
        return 1

    with open(REPORT_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    tests = []

    # 1. Проверка раздела GNN link prediction — цитируемые
    tests.append(("Раздел GNN cited", "Graph Neural Network, Link Prediction" in content and "самых цитируемых" in content))

    # 2. Проверка раздела GNN link prediction — новые
    tests.append(("Раздел GNN new", "самых новых" in content))

    # 3. Проверка Attention Is All You Need
    tests.append(("Раздел Attention Is All You Need", "Attention Is All You Need" in content))

    # 4. Проверка абстракта
    tests.append(("Абстракт", "encoder-decoder" in content and "Transformer" in content))

    # 5. Проверка цитирующих статей (BERT, AlphaFold)
    tests.append(("Цитирующие статьи", "BERT" in content and "AlphaFold" in content))

    # 6. Проверка цитируемых статей
    tests.append(("Цитируемые статьи", "самых новых работ, цитируемых" in content))

    # 7. Проверка полного текста (первые 600 символов)
    tests.append(("Полный текст", "600 символов" in content or "600" in content))

    # 8. Проверка наличия таблиц / нумерованных списков
    tests.append(("Форматирование", "###" in content))

    passed = sum(1 for _, ok in tests if ok)
    failed = [(name, "не найдено") for name, ok in tests if not ok]
    total = len(tests)

    print(f"Тестов: {total}, passed: {passed}, failed: {len(failed)}, skipped: 0")
    if failed:
        for name, reason in failed:
            print(f"  FAIL: {name} — {reason}")
        return 1

    print("Все тесты пройдены.")
    return 0

if __name__ == "__main__":
    sys.exit(check())