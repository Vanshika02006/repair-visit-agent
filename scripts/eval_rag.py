"""Ask real questions through the whole RAG pipeline and print a pass/fail table.

Run: .venv/bin/python scripts/eval_rag.py   (needs Ollama; exit code 1 if any question fails)
Uses POSTGRES_URL, or a small local server in .local/rag_eval_pgdata if it is empty.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import psycopg
from psycopg.rows import dict_row

from voice_agent.config import POSTGRES_URL, ROOT
from voice_agent.rag import answer_question, build_index, numbers_in

# (question, reply language, what the answer must contain). None = must NOT be answered.
# A number is matched as a number, text as lower-case text.
CASES = [
    ("How much do you charge for a home visit?", "en", 299),
    ("AC mein gas bharwane ka kitna lagega?", "en", 2800),
    ("वॉशिंग मशीन का ड्रेन पंप बदलने की कीमत क्या है?", "hi", 1350),
    ("Kya main UPI se payment kar sakta hoon?", "en", "upi"),
    ("मरम्मत पर कितने दिन की वारंटी मिलती है?", "hi", 30),
    ("What is the latest time slot in the evening?", "en", 6),
    ("Can I move my visit to another day?", "en", "yes"),
    ("How much will the repair cost?", "en", None),
    ("Repair ka kitna kharcha aayega?", "en", None),
    ("रिपेयर में कितना खर्चा आएगा?", "hi", None),
    ("what will it cost to fix my fridge", "en", None),
    ("Do you give a discount to students?", "en", None),
]


def passed(result, expected) -> bool:
    if expected is None:
        return not result.found
    if isinstance(expected, int):
        return result.found and expected in numbers_in(result.answer)
    return result.found and expected in result.answer.lower()


def main() -> int:
    url = POSTGRES_URL
    if not url:
        import pgserver
        url = pgserver.get_server(ROOT / ".local" / "rag_eval_pgdata").get_uri()

    start, passes = time.time(), 0
    # dict_row, like the app's own connection
    with psycopg.connect(url, row_factory=dict_row) as conn:
        conn.execute((ROOT / "db" / "schema.sql").read_text("utf-8"))
        print(f"Indexed {build_index(conn)} chunks\n")
        for question, language, expected in CASES:
            result = answer_question(conn, question, language)
            ok = passed(result, expected)
            passes += ok
            print(f"{'PASS' if ok else 'FAIL'}  {result.top_score:.2f}  {question}\n"
                  f"            {'answered' if result.found else 'handed over'}: {result.answer}")
    print(f"\n{passes}/{len(CASES)} passed in {time.time() - start:.0f}s")
    return 0 if passes == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
