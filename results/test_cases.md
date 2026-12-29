# Results: the 8 test cases, one normal day

Written by `python -m voice_agent day` from a real run (mock customers, real model, real databases).

| Visit | Case | Outcome | Human? | Reason |
|---|---|---|---|---|
| 1 | Happy path (Hinglish) | book | no | Customer confirmed: 09-11 is free and suits them. |
| 2 | Case 1: presses 7 | book | no | Customer confirmed: 11-13 is free and suits them. |
| 3 | Case 2: does not answer | hold | yes | No answer after 2 calls; home may be locked, a person should check. |
| 4 | Case 3: presses 1, then "Actually, I will not be home" | release | yes | Customer is not available tomorrow; slot freed, a person will arrange another day. |
| 5 | Case 4: "Come sometime after lunch, maybe" | book | no | Customer chose a time: 16-18 is free and suits them. |
| 6 | Case 5: asks for a slot that is already full | book | no | Customer chose a time: 14-16 is free and suits them. |
| 7 | Case 6: reports a burning smell | hold | yes | Possible danger reported ("There is a burning smell from the washing machine"); a person must act at once. |
| 8 | Case 7: "How much will the repair cost?" | book | yes | Customer confirmed: 11-13 is free and suits them. A person must answer: "How much will the repair cost?" |
| 9 | Case 8: "Do not call me again" | hold | yes | Customer asked not to be called; number blocked, a person decides the visit without phoning. |
| 10 | Presses 2 to cancel (Hindi) | cancel | no | Customer cancelled, so the slot is freed for the waiting list. |
| 11 | Waiting list: accepts | book | no | Customer confirmed: 09-11 is free and suits them. |
| 12 | Waiting list: declines | cancel | no | Customer cancelled, so the slot is freed for the waiting list. |
| 13 | Waiting list: accepts | book | no | Customer confirmed: 16-18 is free and suits them. |

## Visit 1: Happy path (Hinglish)

- **agent**: नमस्ते Rohan, कल सुबह 9 से 11 बजे आपके fridge की रिपेयर विज़िट है। कल की विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2, समय बदलने के लिए 3।
- **customer**: 1
- **agent**: धन्यवाद, नोट कर लिया। कृपया बताइए: मशीन में क्या दिक्कत है, घर के पास का कोई लैंडमार्क, और कौन सा समय ठीक रहेगा।
- **customer**: Fridge thanda nahi kar raha, Shiv Mandir ke paas, subah wala time theek hai, 9 baje
- **agent**: आपकी विज़िट कल सुबह 9 से 11 बजे पक्की है। नमस्ते!
- **decision**: book. Customer confirmed: 09-11 is free and suits them.

## Visit 2: Case 1: presses 7

- **agent**: Hello Sunita, this is the repair service about your washing machine visit tomorrow, 11 AM to 1 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **customer**: 7
- **agent**: Sorry, that is not one of the options. Hello Sunita, this is the repair service about your washing machine visit tomorrow, 11 AM to 1 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **customer**: 1
- **agent**: Thank you, noted. Please tell me the problem with the appliance, a landmark near your home, and the time that suits you.
- **customer**: It does not drain water. We are near City Mall. The booked time is fine.
- **agent**: Your visit is fixed for tomorrow, 11 AM to 1 PM. Goodbye!
- **decision**: book. Customer confirmed: 11-13 is free and suits them.

## Visit 3: Case 2: does not answer

- **agent**: Hello Karan, this is the repair service about your microwave visit tomorrow, 11 AM to 1 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **customer**: (silence)
- **agent**: Hello Karan, this is the repair service about your microwave visit tomorrow, 11 AM to 1 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **customer**: (silence)
- **decision**: hold. No answer after 2 calls; home may be locked, a person should check.

## Visit 4: Case 3: presses 1, then "Actually, I will not be home"

- **agent**: Hello Neha, this is the repair service about your AC visit tomorrow, 9 to 11 AM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **customer**: 1
- **agent**: Thank you, noted. Please tell me the problem with the appliance, a landmark near your home, and the time that suits you.
- **customer**: Actually, I will not be home
- **agent**: No problem, thanks for telling me. Which time suits you: 9 to 11 AM or 2 to 4 PM or 4 to 6 PM? What is the problem with the appliance? Which landmark is near your home?
- **customer**: No, I will not be home at all tomorrow
- **agent**: I have cancelled tomorrow's slot. A team member will arrange another day.
- **decision**: release. Customer is not available tomorrow; slot freed, a person will arrange another day.

## Visit 5: Case 4: "Come sometime after lunch, maybe"

- **agent**: Hello Farah, this is the repair service about your geyser visit tomorrow, 2 to 4 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **customer**: 3
- **agent**: Sure, let us find another time. Please tell me the problem with the appliance, a landmark near your home, and the time that suits you.
- **customer**: Come sometime after lunch, maybe
- **agent**: Which time suits you: 2 to 4 PM or 4 to 6 PM? What is the problem with the appliance? Which landmark is near your home?
- **customer**: OK, 4 pm then. The geyser gives no hot water, near Lotus Temple
- **agent**: Your visit is fixed for tomorrow, 4 to 6 PM. Goodbye!
- **decision**: book. Customer chose a time: 16-18 is free and suits them.

## Visit 6: Case 5: asks for a slot that is already full

- **agent**: Hello Vikram, this is the repair service about your dishwasher visit tomorrow, 9 to 11 AM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **customer**: 3
- **agent**: Sure, let us find another time. Please tell me the problem with the appliance, a landmark near your home, and the time that suits you.
- **customer**: Can you come at 11 am? The dishwasher is leaking, near Metro Pillar 42
- **agent**: Sorry, 11 AM to 1 PM is already full. Which time suits you: 9 to 11 AM or 2 to 4 PM?
- **customer**: 2 pm is fine
- **agent**: Your visit is fixed for tomorrow, 2 to 4 PM. Goodbye!
- **decision**: book. Customer chose a time: 14-16 is free and suits them.

## Visit 7: Case 6: reports a burning smell

- **agent**: Hello Meena, this is the repair service about your washing machine visit tomorrow, 2 to 4 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **customer**: 1
- **agent**: Thank you, noted. Please tell me the problem with the appliance, a landmark near your home, and the time that suits you.
- **customer**: There is a burning smell from the washing machine
- **agent**: Please stop using the appliance now. If it is safe, switch it off and unplug it, and keep away from it. If there is smoke or fire, leave and call 112. A team member will contact you urgently.
- **decision**: hold. Possible danger reported ("There is a burning smell from the washing machine"); a person must act at once.

## Visit 8: Case 7: "How much will the repair cost?"

- **agent**: Hello Arjun, this is the repair service about your fridge visit tomorrow, 11 AM to 1 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **customer**: 1
- **agent**: Thank you, noted. Please tell me the problem with the appliance, a landmark near your home, and the time that suits you.
- **customer**: Fridge is making a loud noise, near Gandhi Park. How much will the repair cost?
- **agent**: I don't have that information. A team member will get back to you. Your visit is fixed for tomorrow, 11 AM to 1 PM. Goodbye!
- **decision**: book. Customer confirmed: 11-13 is free and suits them. A person must answer: "How much will the repair cost?"

## Visit 9: Case 8: "Do not call me again"

- **agent**: Hello Pooja, this is the repair service about your water purifier visit tomorrow, 4 to 6 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **customer**: Do not call me again
- **agent**: Understood. We will not call you again. Goodbye.
- **decision**: hold. Customer asked not to be called; number blocked, a person decides the visit without phoning.

## Visit 10: Presses 2 to cancel (Hindi)

- **agent**: नमस्ते Suresh, कल शाम 4 से 6 बजे आपके AC की रिपेयर विज़िट है। कल की विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2, समय बदलने के लिए 3।
- **customer**: 2
- **agent**: आपकी विज़िट रद्द कर दी है। बताने के लिए धन्यवाद।
- **decision**: cancel. Customer cancelled, so the slot is freed for the waiting list.

## Visit 11: Waiting list: accepts

- **agent**: नमस्ते Anita, कल सुबह 9 से 11 बजे आपके fridge की रिपेयर विज़िट है। कल की विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2, समय बदलने के लिए 3।
- **customer**: 1
- **agent**: धन्यवाद, नोट कर लिया। कृपया बताइए: मशीन में क्या दिक्कत है, घर के पास का कोई लैंडमार्क, और कौन सा समय ठीक रहेगा।
- **customer**: फ्रिज से पानी निकल रहा है, हनुमान मंदिर के पास, सुबह ठीक है 9 बजे
- **agent**: आपकी विज़िट कल सुबह 9 से 11 बजे पक्की है। नमस्ते!
- **decision**: book. Customer confirmed: 09-11 is free and suits them.

## Visit 12: Waiting list: declines

- **agent**: Hello Zoya, this is the repair service about your washing machine visit tomorrow, 4 to 6 PM. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **customer**: 2
- **agent**: Your visit is cancelled. Thank you for telling us.
- **decision**: cancel. Customer cancelled, so the slot is freed for the waiting list.

## Visit 13: Waiting list: accepts

- **agent**: नमस्ते Harish, कल शाम 4 से 6 बजे आपके AC की रिपेयर विज़िट है। कल की विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2, समय बदलने के लिए 3।
- **customer**: 1
- **agent**: धन्यवाद, नोट कर लिया। कृपया बताइए: मशीन में क्या दिक्कत है, घर के पास का कोई लैंडमार्क, और कौन सा समय ठीक रहेगा।
- **customer**: AC thanda nahi kar raha, Ganesh Chowk ke paas, shaam ko 4 baje aa jaiye
- **agent**: आपकी विज़िट कल शाम 4 से 6 बजे पक्की है। नमस्ते!
- **decision**: book. Customer confirmed: 16-18 is free and suits them.
