"""Общая настройка тестов: изолированные кэш и журнал, без сети.

Переменные окружения выставляются ДО импорта arxiv_mcp, потому что
config читает их на уровне модуля.
"""
import os
import sys
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="arxiv_mcp_test_"))
os.environ["ARXIV_MCP_CACHE"] = str(_TMP / "cache")
os.environ["ARXIV_MCP_JOURNAL"] = str(_TMP / "journal" / "calls.jsonl")
os.environ["ARXIV_MCP_MIN_INTERVAL"] = "0"
os.environ["ARXIV_MCP_RETRIES"] = "2"
os.environ["ARXIV_MCP_BACKOFF"] = "0.01"
os.environ["ARXIV_MCP_TIMEOUT"] = "5"

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pytest  # noqa: E402


@pytest.fixture()
def clean_cache():
    """Пустой кэш на каждый тест, который его проверяет."""
    from arxiv_mcp import config

    for f in config.CACHE_DIR.glob("*.json"):
        f.unlink()
    yield config.CACHE_DIR
    for f in config.CACHE_DIR.glob("*.json"):
        f.unlink()


ATOM_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/1706.03762v5</id>
    <updated>2019-12-02T00:00:00Z</updated>
    <published>2017-06-12T17:57:34Z</published>
    <title>Attention Is All You Need</title>
    <summary>  The dominant sequence transduction models are based on complex
      recurrent or convolutional neural networks.  </summary>
    <author><name>Ashish Vaswani</name></author>
    <author><name>Noam Shazeer</name></author>
    <arxiv:doi>10.48550/arXiv.1706.03762</arxiv:doi>
    <arxiv:journal_ref>NeurIPS 2017</arxiv:journal_ref>
    <link href="http://arxiv.org/abs/1706.03762v5" rel="alternate" type="text/html"/>
    <link title="pdf" href="http://arxiv.org/pdf/1706.03762v5" rel="related" type="application/pdf"/>
    <arxiv:primary_category term="cs.CL"/>
    <category term="cs.CL"/>
    <category term="cs.LG"/>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/1810.04805v2</id>
    <published>2018-10-11T00:00:00Z</published>
    <title>BERT: Pre-training of Deep Bidirectional Transformers</title>
    <summary>We introduce a new language representation model.</summary>
    <author><name>Jacob Devlin</name></author>
    <category term="cs.CL"/>
  </entry>
</feed>
"""


@pytest.fixture()
def atom_feed():
    return ATOM_FEED
