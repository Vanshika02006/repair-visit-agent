"""Tests use their own PostgreSQL database and MongoDB database, and a fake model, so they
are fast, need no Ollama, and never touch the demo data."""
import psycopg
import pytest
from langgraph.checkpoint.memory import InMemorySaver

from voice_agent import servers
from voice_agent.day import reset
from voice_agent.graph import build_graph
from voice_agent.models import CustomerReply
from voice_agent.store import Store


@pytest.fixture(scope="session")
def _store():
    url = servers.postgres_url()
    with psycopg.connect(url, autocommit=True) as admin:
        if not admin.execute("SELECT 1 FROM pg_database WHERE datname = 'agent_test'").fetchone():
            admin.execute("CREATE DATABASE agent_test")
    info = psycopg.conninfo.conninfo_to_dict(url)
    info["dbname"] = "agent_test"
    store = Store(psycopg.conninfo.make_conninfo(**info), servers.mongo_url(), "voice_agent_test")
    store.create_schema()
    return store


@pytest.fixture
def store(_store):
    reset(_store)
    return _store


class FakeAnswer:
    def __init__(self, found, answer):
        self.found, self.answer = found, answer


@pytest.fixture
def make_graph(store):
    """make_graph({"what they said": {"intent": ..., ...}}) -> a graph with a scripted model."""
    def factory(readings=None, faq=None):
        def extract(reply, asked):
            fields = (readings or {}).get(reply, {})
            if isinstance(fields, Exception):
                raise fields
            return CustomerReply(**{"language": "en", "intent": "give_details", **fields})

        def answer(question, lang):
            return FakeAnswer(True, faq[question]) if question in (faq or {}) else FakeAnswer(False, "I don't know.")
        return build_graph(store, extract, answer, InMemorySaver())
    return factory
