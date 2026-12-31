"""Owner-scoped memory service backed by a storage protocol."""
from datetime import datetime, timezone
from typing import Protocol
from .persistence import SQLiteStore


class MemoryStorage(Protocol):
    def add_memory(self, owner: str, investigation_id: str, kind: str, body: dict, created_at: str) -> None: ...
    def list_memory(self, owner: str, investigation_id: str) -> list[dict]: ...


class MemoryService:
    def __init__(self, storage: MemoryStorage): self.storage = storage
    def remember(self, owner: str, investigation_id: str, kind: str, body: dict) -> None:
        self.storage.add_memory(owner, investigation_id, kind, body, datetime.now(timezone.utc).isoformat())
    def recall(self, owner: str, investigation_id: str) -> list[dict]:
        return self.storage.list_memory(owner, investigation_id)


class ShortTermMemory:
    def __init__(self): self._items: dict[str, list[dict]] = {}
    def add(self, conversation_id: str, item: dict) -> None: self._items.setdefault(conversation_id, []).append(item)
    def get(self, conversation_id: str) -> list[dict]: return list(self._items.get(conversation_id, []))
