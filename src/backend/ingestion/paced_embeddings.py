"""Embeddings paced to a token budget per minute (79.a, the operator, 5 Dec 2026).

The OpenAI project key shares its organisation's rate limits with the RAG engine's production, so a bulk embedding run goes
through the Batch API or throttled, never at full speed (`api-and-budget.md`). This wrapper throttles: it sends a call's
texts in batches and, before each batch, waits until the tokens sent in the last minute leave room for it. A minute's budget
is a ceiling on the average, so a long run stays well below the organisation's limit and production keeps its share.

Checked first and not taken: `langchain_core.rate_limiters.InMemoryRateLimiter` paces requests per second, not tokens, and a
request here carries anything from one chunk to a thousand; the OpenAI Batch API would take up to 24 hours a run and a flow
of its own (upload, poll, download) for a few cents of embeddings.
"""

import time
from collections import deque
from collections.abc import Callable

from langchain_core.embeddings import Embeddings

CHARS_PER_TOKEN = 4  # the usual estimate for English prose; pacing needs a bound, not an exact count


def estimated_tokens(text: str) -> int:
    return max(1, len(text) // CHARS_PER_TOKEN)


class PacedEmbeddings(Embeddings):
    """An `Embeddings` that hands every call on to `inner` in batches of at most `batch_texts` texts, never more than
    `tokens_per_minute` estimated tokens in any rolling minute. A batch larger than the whole budget is sent alone once the
    window is empty. `clock` and `sleep` are injectable for tests."""

    def __init__(self, inner: Embeddings, tokens_per_minute: int, batch_texts: int = 200,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep):
        if tokens_per_minute <= 0 or batch_texts <= 0:
            raise ValueError('tokens_per_minute and batch_texts must be positive')
        self.inner, self.tokens_per_minute, self.batch_texts = inner, tokens_per_minute, batch_texts
        self.clock, self.sleep = clock, sleep
        self.sent: deque[tuple[float, int]] = deque()  # (when, tokens) of each batch in the last minute
        self.waited = 0.0

    @property
    def model(self):  # the index checks the model's name (`index_store.check_embedding_model`)
        return getattr(self.inner, 'model', None)

    def _room_for(self, tokens: int) -> None:
        while True:
            now = self.clock()
            while self.sent and now - self.sent[0][0] >= 60.0:
                self.sent.popleft()
            used = sum(count for _, count in self.sent)
            if not self.sent or used + tokens <= self.tokens_per_minute:
                return
            pause = 60.0 - (now - self.sent[0][0]) + 0.01
            self.waited += pause
            self.sleep(pause)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_texts):
            batch = texts[start:start + self.batch_texts]
            tokens = sum(estimated_tokens(text) for text in batch)
            self._room_for(tokens)
            vectors.extend(self.inner.embed_documents(batch))
            self.sent.append((self.clock(), tokens))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self.inner.embed_query(text)
