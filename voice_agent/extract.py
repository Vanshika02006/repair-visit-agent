"""Detail agent's ear: free text (Hindi, English, Hinglish) -> CustomerReply."""
import re

from langchain.chat_models import init_chat_model
from langchain_core.prompts import ChatPromptTemplate

from . import rules
from .config import LLM_MODEL
from .models import CustomerReply

PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You turn one phone reply from a home-appliance-repair customer in India into JSON. "
     "Replies may be Hindi, English or Hinglish. Copy only what was said; use null for "
     "everything not mentioned. Never guess a landmark or a time. The agent had just asked: {asked}"),
    ("human", "Fridge thanda nahi kar raha, Shiv Mandir ke paas, subah 11 baje aana"),
    ("ai", '{{"language":"hinglish","intent":"give_details","appliance":"fridge","problem":"not cooling",'
           '"landmark":"Shiv Mandir","time_phrase":"subah 11 baje","urgent":false,"question":null}}'),
    ("human", "Actually I won't be at home"),
    ("ai", '{{"language":"en","intent":"not_home","appliance":null,"problem":null,"landmark":null,'
           '"time_phrase":null,"urgent":false,"question":null}}'),
    ("human", "एसी से पानी टपक रहा है। क्या आप कार्ड लेते हैं?"),
    ("ai", '{{"language":"hi","intent":"give_details","appliance":"AC","problem":"leaking water","landmark":null,'
           '"time_phrase":null,"urgent":false,"question":"क्या आप कार्ड लेते हैं?"}}'),
    ("human", "Around evening I think, near City Hospital"),
    ("ai", '{{"language":"en","intent":"give_details","appliance":null,"problem":null,"landmark":"City Hospital",'
           '"time_phrase":"Around evening","urgent":false,"question":null}}'),
    ("human", "{reply}"),
])


def extract(reply: str, asked: str) -> CustomerReply:
    model = init_chat_model(LLM_MODEL, temperature=0).with_structured_output(CustomerReply)
    chain = (PROMPT | model).with_retry(stop_after_attempt=2)
    return apply_guards(chain.invoke({"reply": reply, "asked": asked}), reply)


def apply_guards(data: CustomerReply, reply: str) -> CustomerReply:
    """Correct the model wherever the customer's own words settle the matter."""
    data = data.model_copy()
    data.language = rules.language_of(reply)       # decides which language we answer in
    for field in ("appliance", "problem", "landmark", "time_phrase", "question"):
        if (getattr(data, field) or "").strip().lower() in ("", "null", "none", "n/a", "unknown"):
            setattr(data, field, None)
    if rules.is_do_not_call(reply):
        data.intent = "do_not_call"
    elif data.intent == "do_not_call":
        data.intent = "other"                      # too serious to accept on the model's word alone
    data.urgent = data.urgent or rules.is_danger(reply)
    if data.landmark and (rules.resolve_slots(data.landmark) is not None or not _said(data.landmark, reply)):
        data.landmark = None                       # a time, or a place the customer never mentioned
    if data.time_phrase and data.time_phrase.lower() not in reply.lower():
        data.time_phrase = None                    # not a quote, so not trusted
    if data.question and "?" not in reply and not _said(data.question, reply):
        data.question = None
    return data


def _said(value: str, reply: str) -> bool:
    """Does the reply contain a word of this value? Skipped across scripts (Hindi reply, Latin value)."""
    if value.isascii() != reply.isascii():
        return True
    words = [w for w in re.findall(r"\w+", value.lower()) if len(w) > 2]
    return any(w in reply.lower() for w in words)
