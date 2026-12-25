import json

import httpx
import pytest

from repotwin.cache import DiskCache
from repotwin.llm import CachedLLM, LLMError, OpenAICompatLLM, parse_json_object


@pytest.mark.parametrize(
    "text",
    ['{"a": 1}', '```json\n{"a": 1}\n```', 'Sure! Here it is: {"a": 1} hope it helps'],
)
def test_parse_json_object(text):
    assert parse_json_object(text) == {"a": 1}


@pytest.mark.parametrize("text", ["", "no json here", "[1, 2]"])
def test_parse_json_object_rejects(text):
    with pytest.raises(ValueError):
        parse_json_object(text)


def chat_response(content):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def test_complete_json_sends_json_mode_and_parses():
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return chat_response('{"ok": true}')

    llm = OpenAICompatLLM("http://x/v1/", "k", "m", transport=httpx.MockTransport(handler))
    assert llm.complete_json("sys", "user") == {"ok": True}
    assert seen[0]["response_format"] == {"type": "json_object"}
    assert seen[0]["messages"][0] == {"role": "system", "content": "sys"}


def test_falls_back_when_json_mode_unsupported():
    seen = []

    def handler(request):
        body = json.loads(request.content)
        seen.append(body)
        if "response_format" in body:
            return httpx.Response(400, text="response_format not supported")
        return chat_response('{"ok": 1}')

    llm = OpenAICompatLLM("http://x/v1", "k", "m", transport=httpx.MockTransport(handler))
    assert llm.complete_json("s", "u") == {"ok": 1}
    assert len(seen) == 2


def test_retries_bad_output_then_fails():
    n = {"calls": 0}

    def handler(request):
        n["calls"] += 1
        return chat_response("not json")

    llm = OpenAICompatLLM("http://x/v1", "k", "m", retries=1, transport=httpx.MockTransport(handler))
    with pytest.raises(LLMError):
        llm.complete_json("s", "u")
    assert n["calls"] == 2


def test_http_error_is_llm_error():
    llm = OpenAICompatLLM("http://x/v1", "k", "m", transport=httpx.MockTransport(lambda r: httpx.Response(401)))
    with pytest.raises(LLMError):
        llm.complete_json("s", "u")


def test_cached_llm(tmp_path):
    class Inner:
        n = 0

        def complete_json(self, system, user):
            Inner.n += 1
            return {"n": Inner.n}

    llm = CachedLLM(Inner(), DiskCache(tmp_path), "m")
    assert llm.complete_json("s", "u") == {"n": 1}
    assert llm.complete_json("s", "u") == {"n": 1}
    assert llm.complete_json("s", "other") == {"n": 2}
    assert llm.calls == 2


def test_cached_llm_asks_once_when_called_in_parallel(tmp_path):
    import time
    from concurrent.futures import ThreadPoolExecutor

    class Slow:
        n = 0

        def complete_json(self, system, user):
            Slow.n += 1
            time.sleep(0.05)
            return {"n": Slow.n}

    llm = CachedLLM(Slow(), DiskCache(tmp_path), "m")
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda _: llm.complete_json("s", "same prompt"), range(4)))
    assert answers == [{"n": 1}] * 4 and llm.calls == 1
