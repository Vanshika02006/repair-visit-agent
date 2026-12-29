# Repair visit agent

Calls customers the evening before a home-appliance repair, confirms the visit, collects the details in Hindi or English, and builds tomorrow's technician schedule. Text simulation, mock data, runs entirely on one laptop.

| Deliverable | Where |
|---|---|
| Demo video, 3 minutes | [docs/demo.mp4](docs/demo.mp4) |
| Flow diagram | [docs/flow-diagram.png](docs/flow-diagram.png) |
| Integration design, one page | [docs/integration-design.pdf](docs/integration-design.pdf) |
| Results for the 8 test cases | [results/test_cases.md](results/test_cases.md) |
| Fine-tuning samples | [data/finetune_samples.jsonl](data/finetune_samples.jsonl) |
| LangSmith traces | [successful call](https://smith.langchain.com/public/8bfe4962-f1cd-46ec-a385-13f3d2b3025a/r), [failed call](https://smith.langchain.com/public/49415b82-7a7b-4479-b4e6-4bba90a10ff9/r) |
| Database queries | [db/schema.sql](db/schema.sql), [db/queries.sql](db/queries.sql), [results/queries.txt](results/queries.txt) |

![Demo console: the customer's phone on the left, tomorrow's schedule and the human queue on the right](docs/console.png)

## Setup

Needs Python 3.12 and [Ollama](https://ollama.com). No paid API key.

```sh
git clone https://github.com/Vanshika02006/repair-visit-agent.git && cd repair-visit-agent
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
ollama pull hermes3:8b && ollama pull bge-m3
sh scripts/get_mongo.sh          # macOS on Apple silicon; elsewhere: docker compose up -d mongo
python -m voice_agent setup      # tables, mock data, FAQ index
```

PostgreSQL 16 with pgvector comes from the `pgserver` package and starts by itself. To use another server or model, copy `.env.example` to `.env`; `docker-compose.yml` has both databases but has not been tested here.

## Run

```sh
python -m voice_agent day          # all 10 calls plus the waiting list; rewrites results/test_cases.md
python -m voice_agent web          # demo console on http://127.0.0.1:8000; the agent speaks aloud
python -m voice_agent call 6       # you play customer 6 (add --voice to hear the agent on macOS)
python -m voice_agent queue        # cases waiting for a person
python -m voice_agent resolve 7 confirm --note "Called, unplugged, safe"
python -m voice_agent queries      # the SQL and MongoDB queries
python -m voice_agent traces       # two LangSmith traces with public links; needs LANGSMITH_API_KEY
python -m pytest                   # fast tests, scripted model, separate test databases
python scripts/eval_rag.py         # RAG check against the real model
```

In the failed trace the model name is wrong on purpose. The error is caught, tried once more, and the case goes to a person. `GraphInterrupt` entries in either trace are not failures: that is how LangGraph pauses for the customer.

Run one command at a time: they share the local databases.

## How it works

One LangGraph run is one phone call, saved in PostgreSQL under a thread id per visit.

1. **Calling agent** (`calling_agent`): reads the menu and saves every response. No answer or a wrong key gets one more try.
2. **Detail agent** (`listen`, `understand`, `answer_question`, `check`): a LangChain structured-output call turns the reply into the `CustomerReply` JSON; questions go to the FAQ; anything missing or vague is asked again, three questions at most.
3. **Decision agent** (`decision_agent`): fixed rules book, hold, cancel or release the slot and write a one-line reason.
4. **Human handoff** (`human_handoff`): the graph pauses until staff decide, even across restarts.

After the calls, each free slot is held for the best waiting customer (priority, then longest wait, never someone on do-not-call), who is then called through the same graph.

The graph stops with `interrupt()` at every customer turn and resumes with `Command(resume=reply)`. The script, the console and a future telephony webhook therefore all drive it the same way.

### Choices worth questioning

- **The model reads, code decides.** In early tests the 8B model placed "after lunch" at 11 to 1. It now only copies the time words; [rules.py](voice_agent/rules.py) turns them into slots.
- **Danger and "do not call" do not depend on the model.** Keyword rules catch them even when the model is down. A false alarm costs one staff call.
- **An unclear visit keeps its slot as `held`.** One missed call should not lose the booking, but nobody is dispatched to a held slot.
- **"Do not call me again" does not mean "cancel".** The number is blocked at once and a person settles the visit without phoning.
- **An unanswered question does not block the visit.** It is booked, and a person gets the question.

### Why two databases

- **PostgreSQL** holds customers, visits, technicians, waiting list, call responses and schedule. These are related facts that must agree, and need constraints and transactions. Call state and FAQ vectors live here too, which avoids a third system.
- **MongoDB** holds transcripts, extracted JSON and decision logs. Each is one self-contained document whose shape varies by call and changes with the prompt. Nothing joins to them, and no booking depends on them.

### No double booking

`UNIQUE (technician_id, visit_date, slot)` on `schedule` makes PostgreSQL refuse a second booking, whatever the code does. `Store.book` tries the write and moves to the next technician if refused. A move is one statement, so the old slot is given up only if the new one is won. See `test_same_slot_cannot_be_booked_twice`.

## Known limits

- Simulation only: no telephony or speech recognition; the agent's voice is the browser's or macOS text to speech, and the customer types. Real speech brings recognition errors that these tests do not cover.
- RAG passes its 12-question check, but one prompt example was added after a failure there, so it is not a held-out score. It errs towards handing over: "Do you repair TVs?" goes to a person although the FAQ covers it. All prices are sample data.
- One day, four fixed slots, any technician can repair anything, no travel time.
- Time rules cover common Hindi, Hinglish and English phrases. An unknown phrase leads to another question, then a person.
- If MongoDB stops mid-call, the call stops too. The integration design moves those writes to an outbox.
- A model turn takes a few seconds locally, too slow for a real call; a hosted model or streaming would be needed.

Sources for the design are in [docs/references.md](docs/references.md).
