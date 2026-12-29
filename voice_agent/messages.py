"""Everything the agent says, in English and Hindi. No other file contains customer-facing text."""

SLOT_NAMES = {
    "09-11": {"en": "9 to 11 AM", "hi": "सुबह 9 से 11 बजे"},
    "11-13": {"en": "11 AM to 1 PM", "hi": "सुबह 11 से दोपहर 1 बजे"},
    "14-16": {"en": "2 to 4 PM", "hi": "दोपहर 2 से 4 बजे"},
    "16-18": {"en": "4 to 6 PM", "hi": "शाम 4 से 6 बजे"},
}

TEXT = {
    "menu": {
        "en": "Hello {name}, this is the repair service about your {appliance} visit tomorrow, {slot}. "
              "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.",
        "hi": "नमस्ते {name}, कल {slot} आपके {appliance} की रिपेयर विज़िट है। "
              "कल की विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2, समय बदलने के लिए 3।"},
    "wrong_key": {"en": "Sorry, that is not one of the options.", "hi": "माफ़ कीजिए, यह विकल्प मान्य नहीं है।"},
    "confirm": {"en": "Thank you, noted.", "hi": "धन्यवाद, नोट कर लिया।"},
    "reschedule": {"en": "Sure, let us find another time.", "hi": "ज़रूर, दूसरा समय देखते हैं।"},
    "ask_all": {
        "en": "Please tell me the problem with the appliance, a landmark near your home, and the time that suits you.",
        "hi": "कृपया बताइए: मशीन में क्या दिक्कत है, घर के पास का कोई लैंडमार्क, और कौन सा समय ठीक रहेगा।"},
    "ask_problem": {"en": "What is the problem with the appliance?", "hi": "मशीन में क्या दिक्कत है?"},
    "ask_landmark": {"en": "Which landmark is near your home?", "hi": "घर के पास कौन सा लैंडमार्क है?"},
    "ask_slot": {"en": "Which time suits you: {slots}?", "hi": "कौन सा समय ठीक रहेगा: {slots}?"},
    "ask_one_slot": {"en": "I can offer {slots}. Does that work?", "hi": "{slots} का समय मिल सकता है। ठीक रहेगा?"},
    "slot_full": {"en": "Sorry, {slot} is already full.", "hi": "माफ़ कीजिए, {slot} का समय भर चुका है।"},
    "outside_hours": {"en": "Sorry, we do not visit at that time.", "hi": "माफ़ कीजिए, उस समय हम नहीं आते।"},
    "not_home": {"en": "No problem, thanks for telling me.", "hi": "कोई बात नहीं, बताने के लिए धन्यवाद।"},
    "faq_down": {"en": "I can't check that right now, a team member will tell you.",
                 "hi": "मैं अभी यह नहीं देख पा रही, हमारी टीम आपको बताएगी।"},
    # closing lines, chosen by the decision agent
    "end_booked": {"en": "Your visit is fixed for tomorrow, {slot}. Goodbye!",
                   "hi": "आपकी विज़िट कल {slot} पक्की है। नमस्ते!"},
    "end_cancelled": {"en": "Your visit is cancelled. Thank you for telling us.", "hi": "आपकी विज़िट रद्द कर दी है। बताने के लिए धन्यवाद।"},
    "end_released": {"en": "I have cancelled tomorrow's slot. A team member will arrange another day.",
                     "hi": "कल का समय हटा दिया है। हमारी टीम दूसरा दिन तय करेगी।"},
    "end_human": {"en": "A team member will contact you shortly to sort this out.", "hi": "हमारी टीम जल्द आपसे संपर्क करेगी।"},
    "end_urgent": {
        "en": "Please stop using the appliance now. If it is safe, switch it off and unplug it, and keep away from it. "
              "If there is smoke or fire, leave and call 112. A team member will contact you urgently.",
        "hi": "कृपया मशीन अभी बंद कर दें। सुरक्षित हो तो प्लग निकाल दें और उससे दूर रहें। "
              "धुआँ या आग हो तो बाहर निकलें और 112 पर कॉल करें। हमारी टीम तुरंत आपसे संपर्क करेगी।"},
    "end_do_not_call": {"en": "Understood. We will not call you again. Goodbye.", "hi": "समझ गए। हम आपको दोबारा कॉल नहीं करेंगे। नमस्ते।"},
    "end_silent": {"en": "", "hi": ""},
}


def say(key: str, lang: str, **values) -> str:
    return TEXT[key][lang].format(**values)


def slot_name(slot: str, lang: str) -> str:
    return SLOT_NAMES[slot][lang]


def slot_list(slots: list[str], lang: str) -> str:
    return (" or " if lang == "en" else " या ").join(slot_name(s, lang) for s in slots)
