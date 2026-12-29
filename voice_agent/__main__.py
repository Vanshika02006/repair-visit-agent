"""Command line. Run `python -m voice_agent --help`."""
import argparse
import json
import subprocess
import time

from rich.console import Console
from rich.table import Table

from . import servers
from .config import ROOT
from .day import CallSession, close_offer, make_graph, offer_to_waiting_list, reset, run_day, simulate_call
from .store import Store

console = Console(width=150)


def show_call(result: dict):
    console.rule(f"[bold]visit {result['visit_id']}  {result['case']}")
    for turn in result["turns"]:
        colour = "cyan" if turn["who"] == "agent" else "green"
        console.print(f"[{colour}]{turn['who']:>8}[/]  {turn['text']}", highlight=False)
    console.print(f"[yellow]decision[/]  {result['action']}{' -> HUMAN' if result['to_human'] else ''}: {result['reason']}", highlight=False)


def show_schedule(store: Store):
    rows = store.pg.execute((ROOT / "db" / "queries.sql").read_text()).fetchall()
    table = Table(title="Tomorrow's schedule (PostgreSQL)", show_lines=True)
    for column in rows[0]:
        table.add_column(column)
    for row in rows:
        table.add_row(*(str(v or "") for v in row.values()))
    console.print(table)


def show_queries(store: Store):
    show_schedule(store)
    console.print("\n[bold]One saved MongoDB document[/]  db.call_transcripts.findOne({visit_id: 6})")
    console.print_json(json.dumps(store.mongo.call_transcripts.find_one({"visit_id": 6}, {"_id": 0}), ensure_ascii=False, default=str))
    console.print("\n[bold]Cases sent to a human[/]  db.decision_logs.find({sent_to_human: true, resolved: false}).sort({priority: 1, at: 1})")
    for case in store.human_queue():
        console.print(f"  P{case['priority']}  visit {case['visit_id']}: {case['reason']}", highlight=False)


def write_results(results: list[dict]):
    lines = ["# Results: the 8 test cases, one normal day", "",
             "Written by `python -m voice_agent day` from a real run (mock customers, real model, real databases).", "",
             "| Visit | Case | Outcome | Human? | Reason |", "|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['visit_id']} | {r['case']} | {r['action']} | {'yes' if r['to_human'] else 'no'} | {r['reason']} |")
    for r in results:
        lines += ["", f"## Visit {r['visit_id']}: {r['case']}", ""]
        lines += [f"- **{t['who']}**: {t['text']}" for t in r["turns"]]
        lines.append(f"- **decision**: {r['action']}. {r['reason']}")
    (ROOT / "results" / "test_cases.md").write_text("\n".join(lines) + "\n")


def interactive_call(graph, visit_id: int, voice: bool):
    """You play the customer. Enter = silence."""
    session = CallSession(graph, visit_id)
    pending = session.waiting_for() or session.start()
    while pending and pending["to"] == "customer":
        console.print(f"[cyan]agent>[/] {pending['say']}", highlight=False)
        if voice:                                   # macOS text to speech; Lekha is the Hindi voice
            hindi = any("\u0900" <= ch <= "\u097f" for ch in pending["say"])
            subprocess.run(["say", *(["-v", "Lekha"] if hindi else []), pending["say"]])
        pending = session.send(console.input("[green]you>[/] "))
    state = session.result()
    show_call({"case": "interactive", "visit_id": visit_id, "turns": state["turns"][-1:], **state["decision"]})


def share(client, run_id) -> str:
    """Public link to a trace. LangSmith needs a few seconds to index a new run, so retry."""
    from langsmith.utils import LangSmithNotFoundError
    for _ in range(20):
        try:
            return client.share_run(run_id)
        except LangSmithNotFoundError:
            time.sleep(2)
    raise SystemExit(f"LangSmith did not index run {run_id}; share it from the website instead.")


def make_traces(store: Store, graph):
    """One good and one failed call in LangSmith, with public links (mock data only)."""
    import os

    from langsmith import Client, tracing_context
    from uuid import uuid4

    from . import extract
    if not os.getenv("LANGSMITH_API_KEY"):
        raise SystemExit("Set LANGSMITH_API_KEY in .env first (see README).")
    client, links = Client(), []
    good_model = extract.LLM_MODEL
    calls = (
        (1, good_model, "successful", "Fridge thanda nahi kar raha, Shiv Mandir ke paas, subah 9 baje"),
        (5, "ollama:model-that-does-not-exist", "failed", "Geyser paani garam nahi kar raha, Lotus Temple ke paas, 2 baje"),
    )
    for visit, model, label, reply in calls:
        extract.LLM_MODEL, run_id = model, uuid4()
        with tracing_context(enabled=True, client=client):
            show_call(simulate_call(graph, visit, ["1", reply], label,
                                    langsmith_extra={"run_id": run_id, "tags": [label]}))
        client.flush()
        links.append(f"- {label}: {share(client, run_id)}")
    extract.LLM_MODEL = good_model
    (ROOT / "results" / "langsmith_traces.md").write_text("# LangSmith traces\n\n" + "\n".join(links) + "\n")
    console.print("\n".join(links))


def main():
    parser = argparse.ArgumentParser(prog="voice_agent")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup", help="create tables, load mock data, index the FAQ")
    commands.add_parser("day", help="reset, call all 10 customers and the waiting list, write results/test_cases.md")
    call = commands.add_parser("call", help="play one customer yourself")
    call.add_argument("visit", type=int)
    call.add_argument("--voice", action="store_true", help="speak the agent's lines (macOS)")
    commands.add_parser("queue", help="cases waiting for a person")
    resolve = commands.add_parser("resolve", help="staff decision on a waiting case")
    resolve.add_argument("visit", type=int)
    resolve.add_argument("action", choices=["confirm", "release"])
    resolve.add_argument("--note", default="")
    commands.add_parser("fill", help="offer free slots to the waiting list (you play the customer)")
    commands.add_parser("queries", help="the SQL and MongoDB queries for the demo")
    commands.add_parser("traces", help="reset, then make and share one good and one failed LangSmith trace")
    commands.add_parser("web", help="demo console on http://127.0.0.1:8000")
    args = parser.parse_args()

    postgres = servers.postgres_url()
    store = Store(postgres, servers.mongo_url())
    store.create_schema()
    if args.command == "queries":
        return show_queries(store)
    if args.command == "queue":
        return [console.print(f"P{c['priority']} visit {c['visit_id']}: {c['reason']}") for c in store.human_queue()]

    if args.command in ("setup", "day", "traces"):
        from .rag import build_index
        reset(store)
        console.print(f"Mock data loaded, {build_index(store.pg)} knowledge chunks indexed.")
    if args.command == "setup":
        return None
    graph = make_graph(store, postgres)
    if args.command == "day":
        write_results(run_day(store, graph, on_call=show_call))
        show_schedule(store)
    elif args.command == "call":
        interactive_call(graph, args.visit, args.voice)
    elif args.command == "resolve":
        session = CallSession(graph, args.visit)
        if (session.waiting_for() or {}).get("to") != "human":
            raise SystemExit("That visit is not waiting for a person.")
        session.send({"action": args.action, "note": args.note})
        close_offer(store, args.visit)
        show_schedule(store)
    elif args.command == "fill":
        while visit_id := offer_to_waiting_list(store):
            interactive_call(graph, visit_id, False)
            close_offer(store, visit_id)
    elif args.command == "traces":
        make_traces(store, graph)
    elif args.command == "web":
        import uvicorn

        from .web import make_app
        uvicorn.run(make_app(store, graph), host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
