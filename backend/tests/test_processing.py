import numpy as np
import pytest

from app.services.document_loader import list_pdfs, load_pdf
from app.services.preprocessing import clean_text
from scripts.ingest_documents import build_chunks, ingest


@pytest.fixture(scope="module")
def chunks(settings):
    return build_chunks(settings)


def test_loads_all_six_pdfs_with_page_numbers(settings):
    paths = list_pdfs(settings.data_dir)
    assert [p.name for p in paths] == [f"sample_{n}.pdf" for n in range(1, 7)]
    elements = load_pdf(paths[4])
    assert min(e.page for e in elements) == 1 and max(e.page for e in elements) == 26
    assert any(e.kind == "table" for e in elements)


def test_missing_data_folder_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError):
        list_pdfs(tmp_path)


def test_rupee_is_restored_and_truncated_values_are_flagged():
    assert clean_text("fee of \u25a0500  per\nbounce") == "fee of ₹500 per bounce"
    assert "truncated" in clean_text("limit \u25a05,00,0 daily")
    assert "truncated" not in clean_text("Min \u25a01,000, Max \u25a015,000")
    assert clean_text("IMPS is Instant") == "IMPS is Instant"       # real letters I are untouched


def test_no_broken_rupee_reaches_the_index(chunks):
    text = " ".join(c.text for c in chunks)
    assert "\u25a0" not in text
    assert "₹25,000" in text and "I25,000" not in text


def test_chunks_keep_metadata(chunks):
    assert len({c.chunk_id for c in chunks}) == len(chunks)
    for chunk in chunks:
        assert chunk.text.strip() and chunk.source and chunk.page >= 1 and chunk.section
        assert chunk.effective_date == "October 1, 2026"
    foreclosure = next(c for c in chunks if c.section == "6.2")
    assert (foreclosure.source, foreclosure.page, foreclosure.category) == ("sample_5.pdf", 3, "personal_loans")
    assert "3% of the outstanding principal" in foreclosure.text


def test_table_rows_keep_their_headers(chunks):
    row = next(line for c in chunks if c.kind == "table" for line in c.text.split("\n") if "PL-MICRO" in line)
    assert "Minimum Amount: ₹50,000" in row and "Maximum Amount: ₹1,50,000" in row


def test_repeated_faqs_collapse_but_keep_a_record(chunks):
    faqs = [c for c in chunks if c.kind == "faq"]
    assert len(faqs) == 60
    assert all(len(c.also_in) == 9 for c in faqs)
    assert all(c.policy_code for c in faqs)


def test_embeddings_are_normalised(embedder):
    vectors = embedder.embed(["foreclosure fee", "how much to close my loan early", "video kyc timings"])
    assert vectors.shape == (3, 384)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1)
    assert vectors[0] @ vectors[1] > vectors[0] @ vectors[2]
    with pytest.raises(ValueError):
        embedder.embed(["  "])


def test_reindexing_adds_no_duplicates(settings, embedder, index_summary):
    again = ingest(settings, embedder)
    assert again == {"total": index_summary["total"], "added": 0, "removed": 0}
