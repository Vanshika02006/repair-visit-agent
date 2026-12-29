"""Pure-logic tests: no Ollama and no database needed."""
from voice_agent.rag import KNOWLEDGE_FILES, numbers_are_grounded, numbers_in, split_markdown


def test_one_chunk_per_heading_and_intro_is_dropped():
    text = "# Title\nintro\n\n## Visit charge\nRs 299.\n\n## Slots & times\n9 to 11.\n"
    assert split_markdown(text, "faq.md") == [
        {"id": "faq.md#visit-charge", "source": "faq.md", "content": "Visit charge\nRs 299."},
        {"id": "faq.md#slots-times", "source": "faq.md", "content": "Slots & times\n9 to 11."},
    ]


def test_real_knowledge_files_have_unique_ids():
    ids = [c["id"] for p in KNOWLEDGE_FILES for c in split_markdown(p.read_text("utf-8"), p.name)]
    assert len(ids) >= 18
    assert len(ids) == len(set(ids))


def test_numbers_ignore_commas_and_read_hindi_digits():
    assert numbers_in("Rs 2,800 or ₹२,८०० in slot 09-11") == {2800, 9, 11}


def test_number_guard():
    context = "The visit charge is Rs 299."
    assert numbers_are_grounded("It is ₹299.", context)
    assert numbers_are_grounded("Yes, you can pay by UPI.", context)
    assert not numbers_are_grounded("It is Rs 499.", context)
    assert not numbers_are_grounded("It is Rs 29.", context)  # part of a number is not a match
