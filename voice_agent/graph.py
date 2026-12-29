"""The three agents as one LangGraph graph. One run of the graph = one phone call.

    calling_agent -> listen -> understand -> (answer_question) -> check -> decision_agent -> human_handoff
                       ^___________________________________________|

The graph pauses with interrupt() whenever it needs a person: the customer (every turn)
or a member of staff (handoff). Whoever drives it - the script, the web page, or one day
a Twilio webhook - resumes it with Command(resume=...). LangGraph re-runs a node from its
first line on resume, so nodes that call interrupt() do nothing with side effects before it.
"""
import operator
from typing import Annotated, Callable, Literal, Optional, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from . import rules
from .config import MAX_CALL_ATTEMPTS, MAX_CLARIFICATIONS, tomorrow
from .messages import say, slot_list, slot_name
from .models import SLOTS
from .store import Store


class CallState(TypedDict, total=False):
    visit_id: int
    lang: str
    attempt: int                                   # menu attempts so far
    choice: Optional[str]                          # confirm / cancel / reschedule / no_answer / wrong_key / spoke
    say: str                                       # what the agent says next
    reply: Optional[str]                           # last thing the customer said
    turns: Annotated[list[dict], operator.add]     # transcript; each node appends
    problem: Optional[str]
    landmark: Optional[str]
    slot: Optional[str]                            # the one slot we are sure about
    offered: list[str]                             # slots named in the last question
    question: Optional[str]                        # waiting to be answered from the FAQ
    unanswered: Optional[str]                      # the FAQ had no answer: a person must reply
    flag: Optional[str]                            # urgent / do_not_call / not_home / cancel / other_day / hung_up / error
    not_home_said: bool
    slot_was_full: bool
    asked: int                                     # detail questions asked so far
    done: bool                                     # nothing left to ask
    decision: dict


def build_graph(store: Store, extract: Callable, answer: Callable, checkpointer):
    """extract(reply, asked) -> CustomerReply; answer(question, lang) -> RagAnswer.
    Both are passed in so tests can replace the model."""

    # ---------------------------------------------------------------- 1. calling agent
    def calling_agent(state: CallState) -> dict:
        visit = store.visit(state["visit_id"])
        lang = state.get("lang") or visit["language"]
        attempt = state.get("attempt", 0) + 1
        row = store.schedule_row(visit["id"])
        prompt = say("menu", lang, name=visit["name"].split()[0], appliance=visit["appliance"],
                     slot=slot_name(row["slot"], lang))
        if state.get("choice") == "wrong_key":
            prompt = say("wrong_key", lang) + " " + prompt

        heard = interrupt({"to": "customer", "expects": "key", "say": prompt})

        heard = (heard or "").strip()
        choice = {"": "no_answer", "1": "confirm", "2": "cancel", "3": "reschedule"}.get(heard)
        if choice is None:
            choice = "wrong_key" if len(heard) == 1 or heard.isdigit() else "spoke"
        store.save_response(visit["id"], attempt, heard[:1] if heard and choice != "spoke" else None, choice)

        update = {"lang": lang, "attempt": attempt, "choice": choice, "turns": _turns(prompt, heard)}
        if choice in ("confirm", "reschedule"):
            update["say"] = say(choice, lang) + " " + say("ask_all", lang)
        elif choice == "spoke":
            update["reply"] = heard
        return update

    def after_call(state: CallState) -> Literal["calling_agent", "listen", "understand", "decision_agent"]:
        choice = state["choice"]
        if choice in ("confirm", "reschedule"):
            return "listen"
        if choice == "spoke":                       # talked instead of pressing a key
            return "understand"
        if choice in ("no_answer", "wrong_key") and state["attempt"] < MAX_CALL_ATTEMPTS:
            return "calling_agent"
        return "decision_agent"

    # ---------------------------------------------------------------- 2. detail agent
    def listen(state: CallState) -> dict:
        reply = interrupt({"to": "customer", "expects": "speech", "say": state["say"]})
        reply = (reply or "").strip()
        update = {"reply": reply, "asked": state.get("asked", 0) + 1, "turns": _turns(state["say"], reply)}
        if not reply:
            update["flag"] = "hung_up"
        return update

    def after_listen(state: CallState) -> Literal["understand", "decision_agent"]:
        return "decision_agent" if state.get("flag") == "hung_up" else "understand"

    def understand(state: CallState) -> dict:
        reply, visit_id = state["reply"], state["visit_id"]
        # Danger and "do not call" are recognised even if the model is down.
        flag = "urgent" if rules.is_danger(reply) else "do_not_call" if rules.is_do_not_call(reply) else None
        try:
            data = extract(reply, state.get("say", "menu"))
        except Exception as error:                  # any model failure: a person takes over
            store.save_extraction(visit_id, reply, {"error": str(error)[:300]})
            return {"flag": flag or "error"}
        store.save_extraction(visit_id, reply, data.model_dump())

        if not flag:
            flag = "urgent" if data.urgent else "cancel" if data.intent == "cancel" \
                else "other_day" if rules.wants_other_day(reply) else None

        update = {
            "flag": flag,
            "lang": "hi" if data.language != "en" else state["lang"],
            "problem": data.problem or state.get("problem"),
            "landmark": data.landmark or state.get("landmark"),
            "question": None if rules.is_time_request(data.question or "") else data.question,
            "offered": [], "slot_was_full": False, "say": "",
        }
        if flag:
            return update

        options = rules.slots_wanted(data.time_phrase, reply)
        offered = state.get("offered") or []
        if options is None and len(offered) == 1 and rules.is_yes(reply):
            options = offered                       # "yes" to the single slot we offered

        if data.intent == "not_home" and not options:
            if state.get("not_home_said"):          # said twice: tomorrow is not possible
                return {**update, "flag": "not_home"}
            return {**update, "not_home_said": True, "slot": None, "say": say("not_home", update["lang"])}
        return {**update, **_choose_slot(state, options, update["lang"])}

    def _choose_slot(state: CallState, options: list[str] | None, lang: str) -> dict:
        """Turn 'slots the customer could mean' into one slot, or into a narrower question."""
        if options is None:                         # said nothing about time
            return {}
        if not options:
            return {"slot": None, "say": say("outside_hours", lang)}
        available = store.available_slots(state["visit_id"], tomorrow())
        possible = [s for s in options if s in available]
        if options == SLOTS and possible:           # "any time": keep their own slot if they have one
            row = store.schedule_row(state["visit_id"])
            return {"slot": row["slot"] if row else possible[0]}
        if len(options) == 1 and possible:
            return {"slot": options[0]}
        own = store.schedule_row(state["visit_id"])
        if state["choice"] == "confirm" and own and possible == [own["slot"]]:
            return {"slot": own["slot"]}            # "morning is fine" from someone booked for the morning
        if not possible:
            return {"slot": None, "slot_was_full": True, "offered": available,
                    "say": say("slot_full", lang, slot=slot_list(options, lang))}
        return {"slot": None, "offered": possible}  # vague: ask between what is really free

    def after_understand(state: CallState) -> Literal["answer_question", "check", "decision_agent"]:
        if state.get("flag"):
            return "decision_agent"
        return "answer_question" if state.get("question") else "check"

    def answer_question(state: CallState) -> dict:
        try:
            result = answer(state["question"], state["lang"])
            text, found = result.answer, result.found
        except Exception:
            text, found = say("faq_down", state["lang"]), False
        return {"say": f"{state.get('say', '')} {text}".strip(), "question": None,
                "unanswered": state.get("unanswered") if found else state["question"]}

    def check(state: CallState) -> dict:
        """What is still missing? Prepare the next question."""
        lang = state["lang"]
        slot, offered = state.get("slot"), state.get("offered") or []
        own = store.schedule_row(state["visit_id"])
        if not slot and not offered and state["choice"] == "confirm" and not state.get("not_home_said") \
                and "slot" not in state:
            slot = own["slot"] if own else None     # confirmed and named no other time: keep the booking
        missing = [f for f in ("problem", "landmark") if not state.get(f)]
        done = bool(slot and not missing) or state.get("asked", 0) > MAX_CLARIFICATIONS
        if done:                                    # nothing more to ask; keep only e.g. the FAQ answer
            return {"slot": slot, "done": True}
        parts = [state.get("say", "")]
        if not slot:
            offered = offered or store.available_slots(state["visit_id"], tomorrow())
            key = "ask_one_slot" if len(offered) == 1 else "ask_slot"
            parts.append(say(key, lang, slots=slot_list(offered, lang)))
        parts += [say(f"ask_{field}", lang) for field in missing]
        return {"slot": slot, "offered": offered if not slot else [], "say": " ".join(p for p in parts if p)}

    def after_check(state: CallState) -> Literal["listen", "decision_agent"]:
        return "decision_agent" if state.get("done") else "listen"

    # ---------------------------------------------------------------- 3. decision agent
    def decision_agent(state: CallState) -> dict:
        """Rules, not a model: every outcome is repeatable and has a one-line reason."""
        visit_id, lang = state["visit_id"], state.get("lang", "en")
        action, reason, closing, priority = decide(state)

        if action == "book":
            if store.book(visit_id, tomorrow(), state["slot"], reason):
                store.update_visit(visit_id, "confirmed" if state["choice"] == "confirm" else "rescheduled", state)
            else:                                   # lost a race for the slot since we checked
                action, closing, priority = "hold", "end_human", 2
                reason = f"Slot {state['slot']} was taken while we were talking; a person must agree a new time."
        if action == "hold":
            store.hold(visit_id, reason)
            store.update_visit(visit_id, "needs_human", state)
        elif action in ("cancel", "release"):
            store.release(visit_id)
            store.update_visit(visit_id, "cancelled" if action == "cancel" else "needs_human", state)
        if rules.is_do_not_call(state.get("reply") or ""):   # honoured whatever else was said
            store.set_do_not_call(visit_id)

        to_human = priority is not None
        text = say(closing, lang, slot=slot_name(state["slot"], lang)) if closing == "end_booked" \
            else say(closing, lang)
        if state.get("unanswered") and action != "book":
            reason += f" Also asked: \"{state['unanswered']}\""
        if action == "book" and state.get("say"):
            text = f"{state['say']} {text}"         # e.g. the FAQ answer given in the last turn
        store.save_decision(visit_id, visit_date=tomorrow().isoformat(), action=action, reason=reason,
                            sent_to_human=to_human, resolved=False, priority=priority or 9)
        turns = [{"who": "agent", "text": text}] if text else []
        store.save_transcript(visit_id, tomorrow(), state["turns"] + turns)
        return {"turns": turns, "say": text,
                "decision": {"action": action, "reason": reason, "to_human": to_human}}

    def after_decision(state: CallState) -> Literal["human_handoff", "__end__"]:
        return "human_handoff" if state["decision"]["to_human"] else END

    # ---------------------------------------------------------------- human handoff
    def human_handoff(state: CallState) -> dict:
        """Waits, for days if need be: the paused state is saved in PostgreSQL."""
        ruling = interrupt({"to": "human", "reason": state["decision"]["reason"], "say": state["say"]})
        visit_id, note = state["visit_id"], ruling.get("note", "")
        if ruling["action"] == "confirm" and store.schedule_row(visit_id):
            row = store.schedule_row(visit_id)
            store.book(visit_id, row["visit_date"], row["slot"], f"Confirmed by staff. {note}".strip())
            store.update_visit(visit_id, "confirmed")
        elif ruling["action"] == "release":
            store.release(visit_id)
            store.update_visit(visit_id, "cancelled")
        store.save_decision(visit_id, resolved=True, resolution=ruling)
        return {}

    graph = StateGraph(CallState)
    for node in (calling_agent, listen, understand, answer_question, check, decision_agent, human_handoff):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "calling_agent")
    graph.add_conditional_edges("calling_agent", after_call)
    graph.add_conditional_edges("listen", after_listen)
    graph.add_conditional_edges("understand", after_understand)
    graph.add_edge("answer_question", "check")
    graph.add_conditional_edges("check", after_check)
    graph.add_conditional_edges("decision_agent", after_decision)
    graph.add_edge("human_handoff", END)
    return graph.compile(checkpointer=checkpointer)


def decide(state: CallState) -> tuple[str, str, str, int | None]:
    """(action, one-line reason, closing message, human priority or None).
    book = fix the slot, hold = keep it until a person decides, cancel/release = free it."""
    flag, choice = state.get("flag"), state["choice"]
    if flag == "urgent":
        return "hold", f"Possible danger reported (\"{state['reply']}\"); a person must act at once.", "end_urgent", 1
    if flag == "do_not_call":
        return "hold", "Customer asked not to be called; number blocked, a person decides the visit without phoning.", "end_do_not_call", 2
    if flag == "cancel" or choice == "cancel":
        return "cancel", "Customer cancelled, so the slot is freed for the waiting list.", "end_cancelled", None
    if flag in ("not_home", "other_day"):
        return "release", "Customer is not available tomorrow; slot freed, a person will arrange another day.", "end_released", 3
    if flag == "error":
        return "hold", "The language model failed during the call; a person must finish it.", "end_human", 2
    if flag == "hung_up":
        return "hold", "Customer went silent before the visit was settled; a person should check before anyone is sent.", "end_silent", 3
    if choice == "no_answer":
        return "hold", f"No answer after {state['attempt']} calls; home may be locked, a person should check.", "end_silent", 3
    if choice == "wrong_key":
        return "hold", f"Wrong key pressed {state['attempt']} times; the customer's wish is unclear.", "end_human", 3
    if not state.get("slot"):
        why = "Requested slot is full and no alternative was accepted" if state.get("slot_was_full") else "Preferred time is still unclear"
        return "hold", f"{why} after {state['asked']} questions.", "end_human", 3

    done = "Customer confirmed" if choice == "confirm" else "Customer chose a time"
    reason = f"{done}: {state['slot']} is free and suits them."
    missing = [f for f in ("problem", "landmark") if not state.get(f)]
    if missing:
        reason += f" Still missing: {', '.join(missing)}."
    if state.get("unanswered"):
        return "book", reason + f" A person must answer: \"{state['unanswered']}\"", "end_booked", 3
    return "book", reason, "end_booked", None


def _turns(agent: str, customer: str) -> list[dict]:
    return [{"who": "agent", "text": agent}, {"who": "customer", "text": customer or "(silence)"}]
