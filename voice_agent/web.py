"""Demo console: a phone on the left, the live schedule and human queue on the right.
Each request resumes the paused graph, exactly as a telephony webhook would."""
import json
import threading

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .config import ROOT, tomorrow
from .day import CallSession, close_offer, offer_to_waiting_list, reset
from .models import SLOTS
from .store import Store


class Reply(BaseModel):
    text: str = ""


class Ruling(BaseModel):
    action: str
    note: str = ""


def make_app(store: Store, graph) -> FastAPI:
    app = FastAPI(title="Repair visit agent")
    lock = threading.Lock()                         # one step at a time: this is a one-person demo

    def call_view(visit_id: int) -> dict:
        session = CallSession(graph, visit_id)
        state, pending = session.result(), session.waiting_for()
        turns = list(state.get("turns", []))
        live = bool(pending and pending["to"] == "customer")
        if live:
            turns.append({"who": "agent", "text": pending["say"]})
        return {"visit_id": visit_id, "turns": turns, "live": live, "decision": state.get("decision"),
                "expects": pending.get("expects") if live else None}

    @app.get("/")
    def page():
        return FileResponse(ROOT / "voice_agent" / "console.html")

    @app.get("/api/board")
    def board():
        rows = store.pg.execute(
            """SELECT s.*, c.name AS customer, v.appliance FROM schedule s JOIN visits v ON v.id = s.visit_id
               JOIN customers c ON c.id = v.customer_id WHERE s.visit_date = %s""", (tomorrow(),)).fetchall()
        visits = store.pg.execute(
            """SELECT v.id, c.name, c.language, c.do_not_call, v.appliance, v.status FROM visits v
               JOIN customers c ON c.id = v.customer_id ORDER BY v.id""").fetchall()
        waiting = store.pg.execute(
            """SELECT c.name, w.appliance, w.preferred_slots, w.status FROM waiting_list w
               JOIN customers c ON c.id = w.customer_id ORDER BY w.priority, w.id""").fetchall()
        technicians = store.pg.execute("SELECT * FROM technicians ORDER BY id").fetchall()
        scripts = {s["visit"]: s for s in json.loads((ROOT / "data" / "scripts.json").read_text()) if "visit" in s}
        return {"date": tomorrow(), "slots": SLOTS, "technicians": technicians, "schedule": rows, "visits": visits,
                "waiting": waiting, "queue": store.human_queue(), "scripts": scripts}

    @app.get("/api/call/{visit_id}")
    def show(visit_id: int):
        return call_view(visit_id)

    @app.post("/api/call/{visit_id}/start")
    def start(visit_id: int):
        with lock:
            if not store.schedule_row(visit_id):
                raise HTTPException(409, "This visit has no slot, so there is nothing to confirm.")
            if not CallSession(graph, visit_id).result():
                CallSession(graph, visit_id).start()
            return call_view(visit_id)

    @app.post("/api/call/{visit_id}/reply")
    def reply(visit_id: int, body: Reply):
        with lock:
            session = CallSession(graph, visit_id)
            if (session.waiting_for() or {}).get("to") != "customer":
                raise HTTPException(409, "This call is over.")
            if session.send(body.text) is None or session.waiting_for()["to"] == "human":
                close_offer(store, visit_id)
            return call_view(visit_id)

    @app.post("/api/resolve/{visit_id}")
    def resolve(visit_id: int, body: Ruling):
        with lock:
            session = CallSession(graph, visit_id)
            if (session.waiting_for() or {}).get("to") != "human" or body.action not in ("confirm", "release"):
                raise HTTPException(409, "Nothing to resolve.")
            session.send(body.model_dump())
            close_offer(store, visit_id)
            return {"ok": True}

    @app.post("/api/fill")
    def fill():
        with lock:
            return {"visit_id": offer_to_waiting_list(store)}

    @app.post("/api/reset")
    def start_over():
        with lock:
            reset(store)
            return {"ok": True}

    return app
