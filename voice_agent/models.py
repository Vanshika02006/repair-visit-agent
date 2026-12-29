"""The JSON contract. The LLM fills CustomerReply; code decides what to do with it."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

Slot = Literal["09-11", "11-13", "14-16", "16-18"]
SLOTS: list[str] = ["09-11", "11-13", "14-16", "16-18"]


class CustomerReply(BaseModel):
    """Structured form of one free-text reply, in Hindi, English or a mix."""

    language: Literal["hi", "en", "hinglish"] = Field(description="Language of the reply")
    intent: Literal["give_details", "not_home", "cancel", "do_not_call", "other"] = Field(
        description="not_home: will not be there tomorrow. cancel: no longer wants the visit. "
        "do_not_call: asks not to be phoned again. give_details: anything about the "
        "appliance, address, time, or a question."
    )
    appliance: Optional[str] = Field(None, description="Appliance in English, e.g. 'fridge'. null if not said")
    problem: Optional[str] = Field(None, description="Fault in short English. null if not said")
    landmark: Optional[str] = Field(None, description="Place near the home, as spoken. Never a time. null if not said")
    time_phrase: Optional[str] = Field(
        None, description="The words about time copied exactly, e.g. 'subah 11 baje', 'after lunch'. null if not said"
    )
    urgent: bool = Field(False, description="true only for danger: burning, smoke, sparks, shock, gas leak")
    question: Optional[str] = Field(None, description="The question the customer asked, if any. null otherwise")
