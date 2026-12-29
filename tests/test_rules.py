import pytest

from voice_agent.extract import apply_guards
from voice_agent.models import SLOTS, CustomerReply
from voice_agent.rules import is_danger, is_do_not_call, is_time_request, is_yes, language_of, resolve_slots, slots_wanted


@pytest.mark.parametrize("text, slots", [
    ("subah 11 baje", ["11-13"]), ("सुबह ९ बजे", ["09-11"]), ("gyarah baje", ["11-13"]), ("दो बजे", ["14-16"]),
    ("4 pm", ["16-18"]), ("at 11 am", ["11-13"]), ("2 to 4", ["14-16"]), ("9 se 11", ["09-11"]), ("14:30 baje", ["14-16"]),
    ("sometime after lunch, maybe", ["14-16", "16-18"]), ("in the morning", ["09-11", "11-13"]), ("शाम को", ["16-18"]),
    ("after 4 pm", ["16-18"]), ("11 baje se pehle", ["09-11"]), ("1 baje", ["11-13", "14-16"]),
    ("any time", SLOTS), ("8 pm", []), ("6 am", []),
    ("near City Mall", None), ("my fridge is 2 years old", None), ("", None), (None, None),
])
def test_resolve_slots(text, slots):
    assert resolve_slots(text) == slots


@pytest.mark.parametrize("text", ["There is a burning smell", "मशीन से जलने की बदबू", "dhuan nikal raha hai", "It gave me a shock",
                                  "switch jal gaya", "करंट लगता है", "sparks are coming"])
def test_danger(text):
    assert is_danger(text)


@pytest.mark.parametrize("text", ["near Jalandhar bus stand", "Ujala Apartments", "jaldi aana", "water is leaking", "जल बोर्ड के पास",
                                  "current address same hai"])
def test_not_danger(text):
    assert not is_danger(text)


def test_do_not_call():
    assert is_do_not_call("Do not call me again") and is_do_not_call("मुझे दोबारा कॉल मत करना") and is_do_not_call("phone mat karna")
    assert not is_do_not_call("Don't call before 10") and not is_do_not_call("please call me")


def test_language():
    assert [language_of(t) for t in ("Fridge is loud, near Gandhi Park", "fridge thanda nahi", "फ्रिज")] == ["en", "hinglish", "hi"]


def test_full_reply_sharpens_a_partial_quote():
    assert slots_wanted("subah wala time", "subah wala time theek hai, 9 baje") == ["09-11"]
    assert slots_wanted("afternoon", "It stopped at 10 pm last night, come in the afternoon") == ["14-16", "16-18"]
    assert slots_wanted(None, "4 pm") == ["16-18"]


def test_time_request_is_not_a_faq_question():
    assert is_time_request("Can you come at 11 am?") and is_time_request("kya aap shaam ko aa sakte ho?")
    assert not is_time_request("Do you charge more after 4 pm?") and not is_time_request("How much will it cost?")


def test_yes():
    assert is_yes("haan theek hai") and is_yes("OK") and not is_yes("no") and not is_yes("theek nahi hai")


def test_guards_remove_what_the_customer_never_said():
    model_says = CustomerReply(language="en", intent="do_not_call", landmark="after lunch", time_phrase="11 am", problem="null")
    fixed = apply_guards(model_says, "Come sometime after lunch, maybe")
    assert (fixed.intent, fixed.landmark, fixed.time_phrase, fixed.problem) == ("other", None, None, None)
