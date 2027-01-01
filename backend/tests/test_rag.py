from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from pydantic_settings import BaseSettings

from app import rag


class FakeSettings(BaseSettings):
    gemini_api_key: str = "test-key"
    gemini_chat_model: str = "test-model"


class FakeVectorStore:
    def __init__(self) -> None:
        self.query = ""
        self.filter: dict[str, object] = {}

    def similarity_search(self, query: str, k: int, filter: dict[str, object]):
        self.query = query
        self.filter = filter
        return [
            Document(
                page_content="The project began in 2020.",
                metadata={"source": "history.pdf", "page": 2},
            )
        ]


def test_graph_retrieves_only_selected_documents_and_answers_with_context(monkeypatch) -> None:
    vector_store = FakeVectorStore()
    captured_messages = []
    model_configuration = {}

    class FakeModel:
        def invoke(self, prompt_value):
            captured_messages.extend(prompt_value.to_messages())
            return AIMessage(content="It began in 2020. [history.pdf, page 2]")

    monkeypatch.setattr(rag, "get_settings", lambda: FakeSettings(gemini_api_key="test-key"))
    monkeypatch.setattr(rag, "get_vector_store", lambda: vector_store)
    def create_model(**kwargs):
        model_configuration.update(kwargs)
        return FakeModel()

    monkeypatch.setattr(rag, "ChatGoogleGenerativeAI", create_model)
    rag.build_rag_graph.cache_clear()
    try:
        result = rag.build_rag_graph().invoke(
            {
                "question": "When did the project begin?",
                "document_ids": ["selected-document"],
                "history": [{"role": "user", "content": "What is this file about?"}],
                "retrieved": [],
                "answer": "",
            }
        )
    finally:
        rag.build_rag_graph.cache_clear()

    assert vector_store.query == "When did the project begin?"
    assert vector_store.filter == {"document_id": {"$in": ["selected-document"]}}
    assert result["answer"] == "It began in 2020. [history.pdf, page 2]"
    assert model_configuration["api_key"] == "test-key"
    assert model_configuration["retries"] == 2
    assert "[history.pdf, page 2]" in captured_messages[-1].content
