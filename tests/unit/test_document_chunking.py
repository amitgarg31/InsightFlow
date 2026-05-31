from packages.documents.intelligence import chunk_text


def test_chunk_text_returns_chunks():
    text = "x" * 3000
    chunks = chunk_text(text, chunk_size=1000, overlap=100)
    assert len(chunks) >= 3
    assert chunks[0].content
