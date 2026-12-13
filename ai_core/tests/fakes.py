from ai_core.schemas.rag import RAGSearchRequest, RAGSearchResponse, RetrievedChunk
from ai_core.services.rag_service import format_chunks_as_context


class FakeLLM:
    def __init__(self, response):
        self.response = response
        self.last_system = None
        self.last_prompt = None

    async def generate_json(self, system: str, prompt: str):
        self.last_system = system
        self.last_prompt = prompt
        return self.response


class FakeRetriever:
    def __init__(self, chunks: list[RetrievedChunk], backend: str = "fake"):
        self.chunks = chunks
        self.backend = backend
        self.last_request: RAGSearchRequest | None = None

    async def retrieve(self, request: RAGSearchRequest) -> RAGSearchResponse:
        self.last_request = request
        return RAGSearchResponse(
            query=request.query,
            backend=self.backend,
            chunks=self.chunks[: request.top_k],
            context_text=format_chunks_as_context(self.chunks[: request.top_k]),
        )
