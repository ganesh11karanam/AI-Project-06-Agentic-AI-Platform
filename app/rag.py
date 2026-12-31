"""Project 04 RAG integration contract and local test/demo adapter."""
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class RAGResult:
    status: str
    answer: str = ""
    sources: list[dict] = field(default_factory=list)
    confidence: float | None = None
    source_type: str = "knowledge"
    error: str | None = None


class RAGService(Protocol):
    def retrieve(self, question: str) -> RAGResult: ...


class Project04Adapter:
    """Inject a Project 04 RAGService-compatible callable; no fragile namespace import."""
    def __init__(self, retrieve_callable): self.retrieve_callable = retrieve_callable
    def retrieve(self, question: str) -> RAGResult:
        result = self.retrieve_callable(question)
        if isinstance(result, RAGResult): return result
        return RAGResult(status="completed", answer=str(result.get("answer", "")), sources=result.get("sources", []), confidence=result.get("confidence"))


class DemoRAGAdapter:
    def retrieve(self, question: str) -> RAGResult:
        return RAGResult(status="completed", answer="Demo policy note: compliance documentation must be verified before invoice release. This is knowledge guidance, not proof of a transaction state.", sources=[{"document_id":"demo-ap-policy-01","title":"Simulated AP Policy","kind":"simulated_knowledge"}], confidence=0.72, source_type="simulated_knowledge")
