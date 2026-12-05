"""79.a: a bulk embedding run is paced to a token budget per minute, so the RAG engine's production keeps its share of the
organisation's rate limits."""
import pytest

from backend.ingestion.paced_embeddings import PacedEmbeddings, estimated_tokens


class FakeEmbeddings:
    model = 'text-embedding-3-small'

    def __init__(self):
        self.calls = []

    def embed_documents(self, texts):
        self.calls.append(list(texts))
        return [[float(len(text))] for text in texts]

    def embed_query(self, text):
        return [1.0]


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.slept = []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def test_texts_go_in_batches_and_come_back_in_order():
    inner, clock = FakeEmbeddings(), FakeClock()
    paced = PacedEmbeddings(inner, tokens_per_minute=10_000, batch_texts=2, clock=clock, sleep=clock.sleep)
    texts = ['a' * 40, 'b' * 80, 'c' * 120, 'd' * 4, 'e' * 8]
    assert paced.embed_documents(texts) == [[40.0], [80.0], [120.0], [4.0], [8.0]]
    assert [len(call) for call in inner.calls] == [2, 2, 1]
    assert clock.slept == []  # far under the budget: no wait
    assert paced.model == 'text-embedding-3-small'  # the index checks the model's name through the wrapper


def test_a_batch_waits_until_the_last_minute_leaves_room_for_it():
    inner, clock = FakeEmbeddings(), FakeClock()
    paced = PacedEmbeddings(inner, tokens_per_minute=100, batch_texts=1, clock=clock, sleep=clock.sleep)
    paced.embed_documents(['x' * 240, 'y' * 240])  # 60 tokens each: the second does not fit beside the first
    assert len(clock.slept) == 1 and 59.9 < clock.slept[0] < 60.1
    assert paced.waited == pytest.approx(clock.slept[0])


def test_a_batch_over_the_whole_budget_goes_alone_once_the_window_is_empty():
    inner, clock = FakeEmbeddings(), FakeClock()
    paced = PacedEmbeddings(inner, tokens_per_minute=10, batch_texts=1, clock=clock, sleep=clock.sleep)
    paced.embed_documents(['z' * 400, 'z' * 400])  # 100 tokens each, the budget 10: never stuck, one a minute
    assert len(inner.calls) == 2 and len(clock.slept) == 1


def test_a_budget_of_nothing_is_refused_and_tokens_are_estimated_by_length():
    with pytest.raises(ValueError):
        PacedEmbeddings(FakeEmbeddings(), tokens_per_minute=0)
    assert estimated_tokens('') == 1 and estimated_tokens('a' * 400) == 100
