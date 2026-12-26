import uuid

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    question: str = Field(max_length=500)
    conversation_id: str = Field(default_factory=lambda: str(uuid.uuid4()), min_length=1, max_length=64)

    @field_validator("question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Question must not be empty")
        return value


class Source(BaseModel):
    number: int
    document: str
    document_title: str
    page: int
    section: str
    section_title: str
    category: str
    policy_reference: str | None
    effective_date: str
    snippet: str
    url: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    grounded: bool
    status: str                 # "answered" or "not_found"
    mode: str                   # "llm", "extractive" or "none"
    confidence: str | None
    conversation_id: str
    standalone_question: str
    warnings: list[str]
