def normalize_citations(hits: list[dict]) -> list[dict]:
    citations = []
    for hit in hits:
        payload = hit.get("payload", {})
        citations.append(
            {
                "chunk_id": str(payload.get("chunk_id", "")),
                "document_id": str(payload.get("document_id", "")),
                "snippet": str(payload.get("content", ""))[:240],
                "page": payload.get("page"),
                "source_filename": payload.get("filename"),
            }
        )
    return citations
