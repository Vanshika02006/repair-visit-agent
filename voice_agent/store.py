"""Both databases behind one small class. PostgreSQL holds facts, MongoDB holds conversations."""
from datetime import date, datetime, timezone

import psycopg
from psycopg.rows import dict_row
from pymongo import MongoClient

from .config import ROOT
from .models import SLOTS


class Store:
    def __init__(self, postgres_url: str, mongo_url: str, mongo_db: str = "voice_agent"):
        # autocommit: every statement is its own transaction unless wrapped in pg.transaction()
        self.pg = psycopg.connect(postgres_url, autocommit=True, row_factory=dict_row)
        self.mongo = MongoClient(mongo_url, serverSelectionTimeoutMS=5000)[mongo_db]

    def create_schema(self):
        self.pg.execute((ROOT / "db" / "schema.sql").read_text())
        self.mongo.decision_logs.create_index([("sent_to_human", 1), ("resolved", 1)])

    # --- reading ---------------------------------------------------------------
    def visit(self, visit_id: int) -> dict:
        return self.pg.execute(
            """SELECT v.*, c.name, c.phone, c.language, c.do_not_call
               FROM visits v JOIN customers c ON c.id = v.customer_id WHERE v.id = %s""", (visit_id,)).fetchone()

    def schedule_row(self, visit_id: int) -> dict | None:
        return self.pg.execute("SELECT * FROM schedule WHERE visit_id = %s", (visit_id,)).fetchone()

    def free_cells(self, day: date) -> list[dict]:
        """Every (slot, technician) with nobody in it."""
        return self.pg.execute(
            """SELECT s.slot, t.id AS technician_id
               FROM unnest(%s::text[]) WITH ORDINALITY AS s(slot, n) CROSS JOIN technicians t
               WHERE NOT EXISTS (SELECT 1 FROM schedule x WHERE x.visit_date = %s
                                 AND x.slot = s.slot AND x.technician_id = t.id)
               ORDER BY s.n, t.id""", (SLOTS, day)).fetchall()

    def available_slots(self, visit_id: int, day: date) -> list[str]:
        """Slots this visit could have: any free one, plus the one it already holds."""
        slots = {c["slot"] for c in self.free_cells(day)}
        if row := self.schedule_row(visit_id):
            slots.add(row["slot"])
        return [s for s in SLOTS if s in slots]

    # --- writing ---------------------------------------------------------------
    def save_response(self, visit_id: int, attempt: int, key: str | None, outcome: str):
        self.pg.execute(
            """INSERT INTO call_responses (visit_id, attempt, key_pressed, outcome) VALUES (%s, %s, %s, %s)
               ON CONFLICT (visit_id, attempt) DO NOTHING""", (visit_id, attempt, key, outcome))

    def book(self, visit_id: int, day: date, slot: str, reason: str,
             status: str = "confirmed", source: str = "booking") -> bool:
        """Put a visit into a slot. Tries its current technician first, then the others.
        The UNIQUE constraint is the referee: if someone else got there first the write
        fails, and the visit's old slot is untouched because the move is one statement."""
        current = self.schedule_row(visit_id)
        technicians = [r["id"] for r in self.pg.execute("SELECT id FROM technicians ORDER BY id")]
        if current:
            technicians.sort(key=lambda t: t != current["technician_id"])
        for technician in technicians:
            try:
                self.pg.execute(
                    """INSERT INTO schedule (visit_date, slot, technician_id, visit_id, status, source, reason)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)
                       ON CONFLICT (visit_id) DO UPDATE SET slot = EXCLUDED.slot, status = EXCLUDED.status,
                           technician_id = EXCLUDED.technician_id, reason = EXCLUDED.reason""",
                    (day, slot, technician, visit_id, status, source, reason))
                return True
            except psycopg.errors.UniqueViolation:
                continue
        return False

    def hold(self, visit_id: int, reason: str):
        self.pg.execute("UPDATE schedule SET status = 'held', reason = %s WHERE visit_id = %s", (reason, visit_id))

    def release(self, visit_id: int):
        self.pg.execute("DELETE FROM schedule WHERE visit_id = %s", (visit_id,))

    def update_visit(self, visit_id: int, status: str, details: dict | None = None):
        d = details or {}
        self.pg.execute(
            """UPDATE visits SET status = %s, problem = COALESCE(%s, problem),
               landmark = COALESCE(%s, landmark) WHERE id = %s""",
            (status, d.get("problem"), d.get("landmark"), visit_id))

    def set_do_not_call(self, visit_id: int):
        self.pg.execute(
            "UPDATE customers SET do_not_call = TRUE WHERE id = (SELECT customer_id FROM visits WHERE id = %s)", (visit_id,))

    # --- MongoDB ---------------------------------------------------------------
    def save_extraction(self, visit_id: int, reply: str, extracted: dict):
        self.mongo.extractions.insert_one(
            {"visit_id": visit_id, "reply": reply, "extracted": extracted, "at": datetime.now(timezone.utc)})

    def save_transcript(self, visit_id: int, day: date, turns: list[dict]):
        self.mongo.call_transcripts.update_one(
            {"visit_id": visit_id}, {"$set": {"visit_date": day.isoformat(), "turns": turns}}, upsert=True)

    def save_decision(self, visit_id: int, **fields):
        self.mongo.decision_logs.update_one(
            {"visit_id": visit_id}, {"$set": {**fields, "at": datetime.now(timezone.utc)}}, upsert=True)

    def human_queue(self) -> list[dict]:
        return list(self.mongo.decision_logs.find(
            {"sent_to_human": True, "resolved": False}, {"_id": 0}).sort([("priority", 1), ("at", 1)]))
