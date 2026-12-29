"""The 8 required cases and the awkward corners, with a scripted model."""
import psycopg
import pytest

from voice_agent.config import tomorrow
from voice_agent.day import CallSession, close_offer, offer_to_waiting_list, simulate_call

FULL = {"problem": "noise", "landmark": "Park"}


def status(store, visit_id):
    row = store.schedule_row(visit_id)
    return row and (row["slot"], row["status"])


def responses(store, visit_id):
    rows = store.pg.execute("SELECT outcome FROM call_responses WHERE visit_id = %s ORDER BY attempt", (visit_id,))
    return [r["outcome"] for r in rows]


def test_confirm_keeps_booked_slot(store, make_graph):
    r = simulate_call(make_graph({"details": FULL}), 1, ["1", "details"])
    assert r["action"] == "book" and status(store, 1) == ("09-11", "confirmed") and not r["to_human"]


def test_case1_wrong_key_then_right(store, make_graph):
    simulate_call(make_graph({"details": FULL}), 2, ["7", "1", "details"])
    assert responses(store, 2) == ["wrong_key", "confirm"] and status(store, 2) == ("11-13", "confirmed")


def test_case1_wrong_key_twice_goes_to_human(store, make_graph):
    r = simulate_call(make_graph(), 2, ["7", "7"])
    assert r["to_human"] and status(store, 2) == ("11-13", "held")


def test_case2_no_answer(store, make_graph):
    r = simulate_call(make_graph(), 3, ["", ""])
    assert responses(store, 3) == ["no_answer", "no_answer"] and r["to_human"] and status(store, 3) == ("11-13", "held")


def test_case3_not_home_frees_slot(store, make_graph):
    away = {"intent": "not_home"}
    r = simulate_call(make_graph({"not home": away, "no": away}), 4, ["1", "not home", "no"])
    assert r["action"] == "release" and r["to_human"] and status(store, 4) is None


def test_case3_not_home_but_names_new_time(store, make_graph):
    g = make_graph({"not home": {"intent": "not_home"}, "4 pm": {"time_phrase": "4 pm", **FULL}})
    simulate_call(g, 4, ["1", "not home", "4 pm"])
    assert status(store, 4) == ("16-18", "confirmed")


def test_case4_vague_time_is_asked_again(store, make_graph):
    g = make_graph({"after lunch, maybe": {"time_phrase": "after lunch"}, "4 pm": {"time_phrase": "4 pm", **FULL}})
    r = simulate_call(g, 5, ["3", "after lunch, maybe", "4 pm"])
    assert "2 to 4 PM or 4 to 6 PM" in r["turns"][4]["text"] and status(store, 5) == ("16-18", "confirmed")


def test_case4_still_vague_goes_to_human(store, make_graph):
    r = simulate_call(make_graph(), 5, ["3", "after lunch", "afternoon maybe", "after lunch"])
    assert r["to_human"] and "unclear" in r["reason"] and status(store, 5) == ("14-16", "held")


def test_case5_full_slot_offers_others(store, make_graph):
    g = make_graph({"11 am": {"time_phrase": "11 am", **FULL}, "2 pm": {"time_phrase": "2 pm"}})
    r = simulate_call(g, 6, ["3", "11 am", "2 pm"])
    assert "already full" in r["turns"][4]["text"] and status(store, 6) == ("14-16", "confirmed")


def test_case5_asking_for_a_time_does_not_reach_the_faq(store, make_graph):
    g = make_graph({"11?": {"time_phrase": "at 11 am", "question": "Can you come at 11 am?", **FULL}},
                   faq={"Can you come at 11 am?": "Yes, you can."})
    assert "Yes, you can" not in simulate_call(g, 6, ["3", "11?"])["turns"][4]["text"]


def test_confirmed_morning_visit_accepts_vague_morning(store, make_graph):
    simulate_call(make_graph({"subah": {"time_phrase": "subah", **FULL}}), 1, ["1", "subah"])
    assert status(store, 1) == ("09-11", "confirmed")


def test_case6_danger_goes_to_human_first(store, make_graph):
    r = simulate_call(make_graph(), 7, ["1", "burning smell from the machine"])
    assert r["to_human"] and "unplug" in r["turns"][-1]["text"]
    assert store.human_queue()[0]["priority"] == 1


def test_case6_danger_is_caught_when_model_is_down(store, make_graph):
    r = simulate_call(make_graph({"burning smell": RuntimeError("down")}), 7, ["1", "burning smell"])
    assert "danger" in r["reason"]


def test_case7_unknown_question(store, make_graph):
    g = make_graph({"q": {"question": "How much will the repair cost?", **FULL}})
    r = simulate_call(g, 8, ["1", "q"])
    assert r["action"] == "book" and r["to_human"] and "repair cost" in r["reason"] and status(store, 8)[1] == "confirmed"


def test_known_question_is_answered_without_human(store, make_graph):
    g = make_graph({"q": {"question": "Card?", **FULL}}, faq={"Card?": "Yes, we take cards."})
    r = simulate_call(g, 8, ["1", "q"])
    assert not r["to_human"] and "we take cards" in r["turns"][-1]["text"]


def test_case8_do_not_call(store, make_graph):
    r = simulate_call(make_graph(), 9, ["Do not call me again"])
    assert store.visit(9)["do_not_call"] and r["to_human"] and responses(store, 9) == ["spoke"]


def test_danger_outranks_do_not_call_but_both_count(store, make_graph):
    r = simulate_call(make_graph(), 9, ["Burning smell, and do not call me again"])
    assert "danger" in r["reason"] and store.visit(9)["do_not_call"]


def test_cancel_and_waiting_list(store, make_graph):
    g = make_graph({"details": FULL})
    simulate_call(g, 1, ["2"])
    assert status(store, 1) is None
    new = offer_to_waiting_list(store)                          # Anita: priority 1, wants 09-11
    assert store.visit(new)["name"] == "Anita Desai" and status(store, new) == ("09-11", "held")
    simulate_call(g, new, ["1", "details"])
    close_offer(store, new)
    assert status(store, new) == ("09-11", "confirmed")
    # Dev is next by priority but is on the do-not-call list
    assert store.visit(offer_to_waiting_list(store))["name"] == "Zoya Sheikh"


def test_model_failure_goes_to_human(store, make_graph):
    r = simulate_call(make_graph({"hello": RuntimeError("model down")}), 1, ["1", "hello"])
    assert r["to_human"] and "model failed" in r["reason"] and status(store, 1) == ("09-11", "held")


def test_human_can_confirm_or_release(store, make_graph):
    g = make_graph()
    for visit, action, expected in ((2, "confirm", ("11-13", "confirmed")), (3, "release", None)):
        simulate_call(g, visit, ["", ""])
        assert CallSession(g, visit).waiting_for()["to"] == "human"
        CallSession(g, visit).send({"action": action, "note": "spoke to customer"})
        assert status(store, visit) == expected
    assert store.human_queue() == []


def test_same_slot_cannot_be_booked_twice(store):
    with pytest.raises(psycopg.errors.UniqueViolation):         # the database itself refuses
        store.pg.execute("UPDATE schedule SET slot = '09-11', technician_id = 1 WHERE visit_id = 10")
    assert store.book(10, tomorrow(), "11-13", "x") is False    # all three technicians are busy
    assert status(store, 10) == ("16-18", "held")               # and the old slot is still theirs


def test_slot_taken_during_the_call(store, make_graph):
    session = CallSession(make_graph({"details": {"time_phrase": "2 pm", **FULL}}), 10)
    session.start(); session.send("3")
    real, store.book = store.book, lambda *a, **k: False        # someone else wins the race
    try:
        pending = session.send("details")
    finally:
        store.book = real
    assert pending["to"] == "human" and status(store, 10) == ("16-18", "held")
