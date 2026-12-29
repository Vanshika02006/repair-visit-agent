"""Answer customer questions from the FAQ and price list only (RAG)."""
import re
from functools import lru_cache
from typing import Literal

from langchain.chat_models import init_chat_model
from langchain.embeddings import init_embeddings
from langchain_core.prompts import ChatPromptTemplate
from psycopg.rows import tuple_row
from pydantic import BaseModel, Field

from voice_agent.config import EMBED_MODEL, LLM_MODEL, ROOT

KNOWLEDGE_FILES = [ROOT / "knowledge" / "faq.md", ROOT / "knowledge" / "price_list.md"]
TOP_K = 3
MIN_SCORE = 0.45  # measured: lowest answerable question 0.48, clearly off-topic ones 0.28-0.32

NOT_FOUND = {
    "en": "I don't have that information. A team member will get back to you.",
    "hi": "मेरे पास यह जानकारी नहीं है। हमारी टीम का कोई सदस्य आपसे संपर्क करेगा।",
}
LANGUAGE_NAMES = {"en": "English", "hi": "Hindi, in Devanagari script"}


class RagAnswer(BaseModel):
    """What the caller gets back."""

    found: bool
    answer: str
    sources: list[str]
    top_score: float


class QuestionType(BaseModel):
    """First LLM call: what kind of question is it?"""

    kind: Literal["repair_estimate", "listed_price", "other"] = Field(
        description="repair_estimate: asks what it costs to repair or fix something, no exact job named. "
        "listed_price: asks the price of an exact job or fee, like gas refill, installation, "
        "cleaning, a part, a visit. other: not about price."
    )


class GroundedAnswer(BaseModel):
    """Second LLM call: the answer, from the context only."""

    found: bool = Field(description="true only if the context states the answer to this exact question")
    answer: str = Field(description="The answer as one short, complete sentence. Empty if found is false")


TYPE_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "Classify a question from a customer of a home appliance repair company. "
     "It may be in English, Hindi or Hinglish.\n"
     "Examples:\n"
     "My microwave is broken, how much to repair it? -> repair_estimate\n"
     "Geyser kharab hai, banane ke kitne paise? -> repair_estimate\n"
     "Microwave door replacement price? -> listed_price\n"
     "घर आकर देखने की फीस क्या है? -> listed_price\n"
     "Do you repair microwaves? -> other\n"
     "रिपेयर में कितना समय लगता है? -> other\n"
     "Technician kab aayega? -> other"),
    ("human", "{question}"),
])

ANSWER_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You answer customers of a home appliance repair company, using ONLY the context.\n"
     "The question may be in English, Hindi or Hinglish.\n"
     "Set found=false if the context does not state the answer. Never guess.\n"
     "If the context does not mention what is asked, set found=false. Do not answer no.\n"
     "Write the answer in {language}, as a full sentence to say on the phone, with numbers as digits.\n\n"
     "Context:\n{context}"),
    ("human", "{question}"),
])


@lru_cache
def embedder():
    return init_embeddings(EMBED_MODEL)


@lru_cache
def llm():
    return init_chat_model(LLM_MODEL, temperature=0)


def split_markdown(text: str, source: str) -> list[dict]:
    """One chunk per '## ' heading. Text before the first heading is ignored."""
    chunks = []
    for section in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        heading = section.splitlines()[0].strip()
        slug = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")
        chunks.append({"id": f"{source}#{slug}", "source": source, "content": section.strip()})
    return chunks


def numbers_in(text: str) -> set[int]:
    """'Rs 2,800' -> {2800}. Python's \\d and int() also understand Hindi digits like २८००."""
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    return {int(n) for n in re.findall(r"\d+", text)}


def numbers_are_grounded(answer: str, context: str) -> bool:
    return numbers_in(answer) <= numbers_in(context)


def build_index(conn) -> int:
    chunks = [c for path in KNOWLEDGE_FILES for c in split_markdown(path.read_text("utf-8"), path.name)]
    vectors = embedder().embed_documents([c["content"] for c in chunks])
    with conn.transaction():
        for chunk, vector in zip(chunks, vectors):
            conn.execute(
                """INSERT INTO kb_chunks (id, source, content, embedding)
                   VALUES (%s, %s, %s, %s::vector)
                   ON CONFLICT (id) DO UPDATE SET source = EXCLUDED.source,
                       content = EXCLUDED.content, embedding = EXCLUDED.embedding""",
                (chunk["id"], chunk["source"], chunk["content"], str(vector)),
            )
        conn.execute("DELETE FROM kb_chunks WHERE id <> ALL(%s)", ([c["id"] for c in chunks],))
    return len(chunks)


def retrieve(conn, question: str) -> list[tuple]:
    """Top chunks as (id, content, score), best first."""
    vector = str(embedder().embed_query(question))
    # <=> is pgvector's cosine distance, so 1 - distance is cosine similarity
    # tuple_row: plain tuples even if the app's connection returns dicts
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(
            """SELECT id, content, 1 - (embedding <=> %s::vector) AS score
               FROM kb_chunks ORDER BY score DESC LIMIT %s""",
            (vector, TOP_K),
        )
        return cur.fetchall()


def answer_question(conn, question: str, language: str = "en") -> RagAnswer:
    rows = retrieve(conn, question)
    top_score = rows[0][2] if rows else 0.0
    not_found = RagAnswer(found=False, answer=NOT_FOUND[language], sources=[], top_score=top_score)

    # Guard 1: nothing in the knowledge base is close to the question
    if top_score < MIN_SCORE:
        return not_found

    # Guard 2: a repair estimate needs a person, even when some price chunk looks similar
    question_type = (TYPE_PROMPT | llm().with_structured_output(QuestionType)).invoke({"question": question})
    if question_type.kind == "repair_estimate":
        return not_found

    context = "\n\n".join(content for _, content, _ in rows)
    reply = (ANSWER_PROMPT | llm().with_structured_output(GroundedAnswer)).invoke(
        {"question": question, "context": context, "language": LANGUAGE_NAMES[language]}
    )
    # Guard 3: the LLM says the answer is not in the context
    if not reply.found or not reply.answer.strip():
        return not_found
    # Guard 4: every number in the answer (price, time, days) must be in the context
    if not numbers_are_grounded(reply.answer, context):
        return not_found
    return RagAnswer(found=True, answer=reply.answer, sources=[r[0] for r in rows], top_score=top_score)
