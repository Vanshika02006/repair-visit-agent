# Three-minute demo

Before recording: `python -m voice_agent day` once (loads the model), then `python -m voice_agent web`, open http://127.0.0.1:8000 and press **Start over**. Have the two trace links open in tabs.

| Time | Show | Say |
|---|---|---|
| 0:00 | Console | "Ten visits tomorrow, three technicians. Yellow means booked but not confirmed." |
| 0:15 | Rohan: Call, 1, "Fridge thanda nahi kar raha, Shiv Mandir ke paas, subah 9 baje" | "Hinglish in, JSON out, the card turns green." |
| 0:40 | Vikram: Call, 3, "Can you come at 11 am? The dishwasher is leaking, near Metro Pillar 42", then "2 pm is fine" | "11 is full. It offers only slots that are really free." |
| 1:10 | Meena: Call, 1, "There is a burning smell from the washing machine" | "Safety advice first, then an urgent case for a person. This rule works even if the model is down." |
| 1:30 | Arjun: Call, 1, "Fridge is making a loud noise, near Gandhi Park. How much will the repair cost?" | "Not in the FAQ, so it says so. The visit is still booked." |
| 1:55 | Suresh: Call, 2. Then **Offer a free slot** | "The freed slot goes to the waiting list, by a call through the same graph." |
| 2:15 | **Keep the visit** on Meena | "The graph was paused in PostgreSQL. This resumes it." |
| 2:25 | Stop the console, run `python -m voice_agent queries` | "Schedule by technician from PostgreSQL; transcript and human cases from MongoDB." |
| 2:45 | LangSmith tabs | "One good call. One with a broken model: the error is in the trace, and the customer still reaches a person." |

## Questions to expect in the review

- **Why is the decision agent not an LLM?** The same facts must give the same schedule and a reason we can defend.
- **What stops double booking?** The UNIQUE constraint, not the availability check. The check only makes the conversation polite.
- **Why does no code run before `interrupt()` with side effects?** LangGraph re-runs the node from its first line on resume.
- **How would a real phone call plug in?** The provider's webhook calls `CallSession.send(text)`; the return value is the next prompt.
- **What if two waiting customers fit one slot?** Priority, then waiting time. The slot is held during the call and offered on if they decline.
- **How does RAG avoid inventing a price?** A similarity floor drops off-topic questions. A first model call spots "what will my repair cost?" and always hands it over. A second answers only from the retrieved text, and every number in the answer must appear there. Similarity alone cannot do it: that question scores 0.58, inside the range of answerable ones (0.48 to 0.77).
