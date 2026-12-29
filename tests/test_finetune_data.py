"""Every fine-tuning example must match the same contract the live agent uses."""
import json

from voice_agent.config import ROOT
from voice_agent.models import CustomerReply

LINES = (ROOT / "data" / "finetune_samples.jsonl").read_text("utf-8").splitlines()
EXAMPLES = [json.loads(line)["messages"] for line in LINES]
REPLIES = [CustomerReply.model_validate_json(m[2]["content"]) for m in EXAMPLES]


def test_ten_examples_with_the_same_system_prompt():
    assert len(EXAMPLES) == 10
    assert all([m["role"] for m in ex] == ["system", "user", "assistant"] for ex in EXAMPLES)
    assert len({ex[0]["content"] for ex in EXAMPLES}) == 1


def test_assistant_json_has_every_field_and_no_extra():
    for ex in EXAMPLES:
        assert set(json.loads(ex[2]["content"])) == set(CustomerReply.model_fields)


def test_time_phrase_and_landmark_are_copied_from_the_customer():
    for ex, reply in zip(EXAMPLES, REPLIES):
        for copied in (reply.time_phrase, reply.landmark):
            assert copied is None or copied in ex[1]["content"]


def test_languages_and_intents_are_covered():
    assert {r.language for r in REPLIES} == {"hi", "en", "hinglish"}
    assert {r.intent for r in REPLIES} >= {"give_details", "not_home", "cancel", "do_not_call"}
    assert any(r.urgent for r in REPLIES)
    assert any(r.question for r in REPLIES)
