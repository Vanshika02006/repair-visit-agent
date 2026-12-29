"""Runs calls: one at a time (CallSession) or the whole evening (run_day)."""
import json

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from langsmith import traceable
from psycopg.rows import dict_row
import psycopg

from .config import ROOT, tomorrow
from .graph import build_graph
from .store import Store


def make_graph(store: Store, postgres_url: str):
    """The real graph: Ollama (or any LangChain model), RAG, and saved state in PostgreSQL."""
    from .extract import extract
    from .rag import answer_question
    saver = PostgresSaver(psycopg.connect(postgres_url, autocommit=True, row_factory=dict_row))
    saver.setup()
    return build_graph(store, extract, lambda q, lang: answer_question(store.pg, q, lang), saver)


class CallSession:
    """One call. The thread id names the visit, so any process can pick the call up again."""

    def __init__(self, graph, visit_id: int):
        self.graph, self.visit_id = graph, visit_id
        self.config = {"configurable": {"thread_id": f"{tomorrow()}-visit-{visit_id}"},
                       "run_name": f"visit-{visit_id}", "tags": ["voice-agent"]}

    def waiting_for(self) -> dict | None:
        """What the paused graph wants: {'to': 'customer'|'human', 'say': ...}, or None if finished."""
        pending = self.graph.get_state(self.config).interrupts
        return pending[0].value if pending else None

    def start(self) -> dict | None:
        self.graph.invoke({"visit_id": self.visit_id}, self.config)
        return self.waiting_for()

    def send(self, value) -> dict | None:
        # LangGraph treats an empty resume value as "nothing sent", so silence travels as a space.
        self.graph.invoke(Command(resume=value or " "), self.config)
        return self.waiting_for()

    def result(self) -> dict:
        return self.graph.get_state(self.config).values


@traceable(name="phone_call")                       # one LangSmith trace per call, not one per turn
def simulate_call(graph, visit_id: int, replies: list[str], case: str = "") -> dict:
    session = CallSession(graph, visit_id)
    pending, replies = session.start(), list(replies)
    while pending and pending["to"] == "customer":
        pending = session.send(replies.pop(0) if replies else "")
    state = session.result()
    return {"case": case, "visit_id": visit_id, "turns": state["turns"], **state["decision"]}


def offer_to_waiting_list(store: Store) -> int | None:
    """Give one free slot to the best waiting customer. Returns a new visit id to call, or None.
    Best = highest priority, then longest wait, among those we may call and whose slot is free."""
    day = tomorrow()
    store.pg.execute("""UPDATE waiting_list w SET status = 'skipped' FROM customers c
                        WHERE c.id = w.customer_id AND c.do_not_call AND w.status = 'waiting'""")
    free = {c["slot"] for c in store.free_cells(day)}
    waiting = store.pg.execute("SELECT * FROM waiting_list WHERE status = 'waiting' ORDER BY priority, joined_at, id").fetchall()
    for person in waiting:
        slot = next((s for s in person["preferred_slots"] if s in free), None)
        if not slot:
            continue
        with store.pg.transaction():
            visit_id = store.pg.execute(
                "INSERT INTO visits (customer_id, visit_date, slot, appliance) VALUES (%s, %s, %s, %s) RETURNING id",
                (person["customer_id"], day, slot, person["appliance"])).fetchone()["id"]
            store.pg.execute("UPDATE waiting_list SET status = 'offered' WHERE id = %s", (person["id"],))
        reason = f"Waiting list: priority {person['priority']}, prefers {slot}; held until they confirm."
        if store.book(visit_id, day, slot, reason, status="held", source="waiting_list"):
            return visit_id
    return None


def close_offer(store: Store, visit_id: int):
    """Copy the call's outcome back to the waiting list."""
    row = store.schedule_row(visit_id)
    status = "declined" if row is None else "scheduled" if row["status"] == "confirmed" else "offered"
    store.pg.execute("""UPDATE waiting_list SET status = %s WHERE status = 'offered' AND customer_id =
                        (SELECT customer_id FROM visits WHERE id = %s)""", (status, visit_id))


def run_day(store: Store, graph, on_call=lambda result: None) -> list[dict]:
    """Call all booked customers, then offer what is free to the waiting list, by calling them too."""
    scripts = json.loads((ROOT / "data" / "scripts.json").read_text())
    results = []
    for script in (s for s in scripts if "visit" in s):
        results.append(simulate_call(graph, script["visit"], script["replies"], script["case"]))
        on_call(results[-1])
    by_phone = {s["phone"]: s for s in scripts if "phone" in s}
    while visit_id := offer_to_waiting_list(store):
        script = by_phone.get(store.visit(visit_id)["phone"], {"replies": [], "case": "Waiting list"})
        results.append(simulate_call(graph, visit_id, script["replies"], script["case"]))
        close_offer(store, visit_id)
        on_call(results[-1])
    return results


def reset(store: Store):
    """Wipe this project's tables and load the mock data."""
    store.pg.execute("""TRUNCATE schedule, call_responses, waiting_list, visits, technicians, customers
                        RESTART IDENTITY CASCADE""")
    for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):   # LangGraph's saved calls
        store.pg.execute(f"DO $$ BEGIN IF to_regclass('{table}') IS NOT NULL THEN TRUNCATE {table}; END IF; END $$")
    for name in ("call_transcripts", "extractions", "decision_logs"):
        store.mongo[name].delete_many({})

    seed, day = json.loads((ROOT / "data" / "seed.json").read_text()), tomorrow()
    for name in seed["technicians"]:
        store.pg.execute("INSERT INTO technicians (name) VALUES (%s)", (name,))

    def customer(c):
        return store.pg.execute("INSERT INTO customers (name, phone, language, do_not_call) VALUES (%s,%s,%s,%s) RETURNING id",
                                (c["name"], c["phone"], c["language"], c.get("do_not_call", False))).fetchone()["id"]

    for v in seed["visits"]:
        visit_id = store.pg.execute(
            "INSERT INTO visits (customer_id, technician_id, visit_date, slot, appliance) VALUES (%s,%s,%s,%s,%s) RETURNING id",
            (customer(v), v["technician"], day, v["slot"], v["appliance"])).fetchone()["id"]
        store.pg.execute("""INSERT INTO schedule (visit_date, slot, technician_id, visit_id, status, source, reason)
                            VALUES (%s,%s,%s,%s,'held','booking','Booked, not yet confirmed by phone.')""",
                         (day, v["slot"], v["technician"], visit_id))
    for w in seed["waiting_list"]:
        store.pg.execute("INSERT INTO waiting_list (customer_id, appliance, preferred_slots, priority) VALUES (%s,%s,%s,%s)",
                         (customer(w), w["appliance"], w["preferred_slots"], w["priority"]))
