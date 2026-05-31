from packages.documents.service import retrieve_context
from packages.llm.factory import get_llm_provider
from packages.rag.citation import normalize_citations


async def answer_question(*, db, org_id, report_sections: dict, question: str) -> dict:
    hits = await retrieve_context(db=db, org_id=org_id, query=question, limit=8)
    context = "\n\n".join(h.get("payload", {}).get("content", "") for h in hits)
    llm = get_llm_provider()
    result = await llm.complete(
        [
            {"role": "system", "content": "You answer business questions grounded in provided sources."},
            {"role": "user", "content": f"Report: {report_sections}\n\nSources:\n{context}\n\nQuestion: {question}"},
        ]
    )
    return {"answer": result.content, "citations": normalize_citations(hits), "confidence": 0.75}
