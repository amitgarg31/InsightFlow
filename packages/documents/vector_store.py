import uuid

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from packages.core.config import settings


def get_client() -> QdrantClient:
    return QdrantClient(url=settings.qdrant_url)


def ensure_collection(vector_size: int) -> None:
    client = get_client()
    collections = {c.name for c in client.get_collections().collections}
    if settings.qdrant_collection not in collections:
        client.create_collection(
            collection_name=settings.qdrant_collection,
            vectors_config=qmodels.VectorParams(size=vector_size, distance=qmodels.Distance.COSINE),
        )


def upsert_chunks(points: list[tuple[str, list[float], dict]]) -> None:
    if not points:
        return
    ensure_collection(len(points[0][1]))
    payload_points = [
        qmodels.PointStruct(id=point_id, vector=vector, payload=payload)
        for point_id, vector, payload in points
    ]
    get_client().upsert(collection_name=settings.qdrant_collection, points=payload_points)


def query_chunks(query_vector: list[float], org_id: uuid.UUID, limit: int = 8) -> list[dict]:
    res = get_client().query_points(
        collection_name=settings.qdrant_collection,
        query=query_vector,
        query_filter=qmodels.Filter(
            must=[qmodels.FieldCondition(key="org_id", match=qmodels.MatchValue(value=str(org_id)))]
        ),
        limit=limit,
    )
    return [
        {"id": hit.id, "score": hit.score, "payload": hit.payload}
        for hit in getattr(res, "points", [])
    ]
