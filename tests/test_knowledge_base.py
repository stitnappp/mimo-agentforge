"""Tests for the Knowledge Base RAG layer."""

from src.core.knowledge_base import KnowledgeBase, TfIdfIndex, _tokenize


def test_tokenize_basic():
    assert _tokenize("hello world") == ["hello", "world"]
    assert _tokenize("snake_case_name") == ["snake_case_name"]
    assert _tokenize("123 abc") == ["abc"]


def test_kb_ingest():
    kb = KnowledgeBase(chunk_lines=10, chunk_overlap=2)
    code = {
        "a.py": "def add(a, b): return a + b\n" * 20,
        "b.py": "class User:\n    pass\n",
    }
    n = kb.ingest(code)
    stats = kb.stats()
    assert n >= 2
    assert stats["files"] == 2
    assert stats["chunks"] == n


def test_kb_retrieve_finds_relevant():
    kb = KnowledgeBase()
    kb.ingest({
        "math.py": "def calculate sum function adds two numbers and returns total\nresult = a + b\n",
        "user.py": "class profile_manager_user:\n    def __init__(self, name):\n        self.name = name\n",
    })
    chunks = kb.retrieve("calculate sum", k=2)
    assert len(chunks) >= 1
    # The math.py chunk should rank first
    assert chunks[0].file_path == "math.py"


def test_kb_context_respects_char_cap():
    kb = KnowledgeBase()
    kb.ingest({"big.py": "x = 1\n" * 5000})
    ctx = kb.context_for("variable", k=10, max_chars=500)
    assert len(ctx) <= 1500  # includes the wrapping headers


def test_tfidf_score_orders_by_relevance():
    idx = TfIdfIndex()
    from src.core.knowledge_base import Chunk
    idx.add(Chunk("a", "a.py", 1, 5, "database query optimization n+1"))
    idx.add(Chunk("b", "b.py", 1, 5, "logging utility module database"))
    results = idx.search("database query", k=2)
    assert len(results) >= 1
    assert results[0][0].chunk_id == "a"
    if len(results) == 2:
        assert results[0][1] >= results[1][1]
