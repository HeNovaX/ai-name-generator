import json
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
from fastapi import FastAPI
from langchain_deepseek import ChatDeepSeek
from pydantic import ValidationError, SecretStr

from core.agent import GenerationUnavailable, generate_names, make_generator
from routers import name_router
from schemas.name import NameIn

BASE = {"surname": "林", "gender": "不限", "length": "两字"}


def batch(*names):
    return {"names": [
        {"name": name, "reference": "自然意象", "moral": "寄托美好祝愿"}
        for name in names
    ]}


class InputTests(unittest.TestCase):
    def test_old_request_still_valid(self):
        request = NameIn(**BASE)
        self.assertTrue(request.avoid_rare)
        self.assertEqual(request.exclude, [])
        self.assertIsNone(request.session_id)

    def test_bad_inputs(self):
        for change in [
            {"surname": "  "}, {"surname": "A"}, {"length": "三字"},
            {"preferred_chars": ["甲乙"]}, {"session_id": "invalid"},
            {"taboo_chars": ["宁"], "preferred_chars": ["宁"]},
        ]:
            with self.subTest(change=change), self.assertRaises(ValidationError):
                NameIn.model_validate(BASE | change)


class GenerationTests(unittest.IsolatedAsyncioTestCase):
    async def test_partial_retry_and_compound_surname(self):
        data = NameIn(surname="欧阳", gender="女", length="单字", taboo_chars=["华"],
                      preferred_chars=["岚"], style="清新", source_type="诗经",
                      exclude=["欧阳宁"], session_id=uuid4())
        invoke = AsyncMock(side_effect=[
            batch("欧阳岚", "欧阳溪", "欧阳晴", "欧阳华", "欧阳宁"),
            batch("欧阳岚", "欧阳月"),
            batch("欧阳柳"),
        ])
        result = await generate_names(data, invoke=invoke)
        calls = [call.args[0] for call in invoke.await_args_list]
        self.assertEqual([c["requested_count"] for c in calls], [5, 2, 1])
        self.assertEqual(calls[1]["accepted"], ["欧阳岚", "欧阳溪", "欧阳晴"])
        self.assertIn("避讳", str(calls[1]["feedback"]))
        self.assertIn("重复", str(calls[2]["feedback"]))
        self.assertNotIn("session_id", calls[0]["preferences"])
        self.assertEqual(calls[0]["preferences"]["style"], "清新")
        self.assertEqual(result.counts, [3, 4, 5])
        self.assertEqual(result.parsed, [True, True, True])

    async def test_invalid_siblings_do_not_remove_valid_names(self):
        raw = batch("林清泉", "王清风", "林明", "林明月", "林若溪")
        raw["names"][3]["reference"] = " "
        raw["names"][4]["moral"] = "！！！！"
        invoke = AsyncMock(side_effect=[raw, None, {"names": []}])
        result = await generate_names(NameIn(**BASE), invoke=invoke)
        self.assertEqual([n.name for n in result.names], ["林清泉"])
        self.assertEqual(result.parsed, [False] * 3)
        self.assertEqual(invoke.await_count, 3)

    async def test_first_success_stops_immediately(self):
        invoke = AsyncMock(return_value=batch("林清泉", "林若溪", "林安宁", "林明月", "林知夏"))
        result = await generate_names(NameIn(**BASE), invoke=invoke)
        self.assertEqual(result.counts, [5])
        invoke.assert_awaited_once()

    async def test_filter_one_batch(self):
        invoke = AsyncMock(return_value=batch("林清泉", "林清泉", "林1A", "林 清", "林清月"))
        result = await generate_names(NameIn(**BASE), invoke=invoke, repair=False)
        self.assertEqual([item.name for item in result.names], ["林清泉", "林清月"])
        self.assertEqual(result.parsed, [True])

    async def test_service_outage_not_retried_as_content(self):
        invoke = AsyncMock(side_effect=TimeoutError)
        with self.assertRaises(GenerationUnavailable):
            await generate_names(NameIn(**BASE), invoke=invoke)
        invoke.assert_awaited_once()

    async def test_langchain_schema_with_mock_provider(self):
        requests = []

        async def respond(req):
            body = json.loads(req.content)
            requests.append(body)
            if len(requests) == 1:
                raw = batch("林清泉", "林灵溪")
                del raw["names"][1]["reference"]
            else:
                raw = batch("林若溪", "林安宁", "林明月", "林知夏")
            tool = body["tools"][0]["function"]
            call = {"id": "call_1", "type": "function", "function": {
                "name": tool["name"], "arguments": json.dumps(raw),
            }}
            return httpx.Response(200, json={
                "id": "test", "model": "mock", "object": "chat.completion", "created": 1,
                "choices": [{"index": 0, "finish_reason": "tool_calls",
                             "message": {"role": "assistant", "content": "", "tool_calls": [call]}}],
            })

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            model = ChatDeepSeek(model="deepseek-flash", api_key=SecretStr("mock"),
                                 http_async_client=client, max_retries=0)
            result = await generate_names(NameIn(**BASE), invoke=make_generator(model))
        self.assertEqual(result.parsed, [False, True])
        self.assertEqual(result.counts, [1, 5])
        self.assertEqual(len(requests), 2)
        self.assertEqual(json.loads(requests[1]["messages"][-1]["content"])["requested_count"], 4)


class RouteTests(unittest.IsolatedAsyncioTestCase):
    async def post(self, invoke, **changes):
        app = FastAPI()
        app.include_router(name_router.router)
        app.dependency_overrides[name_router.auth_handler.auth_access_dependency] = lambda: 1
        with patch("core.agent.production_generator", return_value=invoke):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://test") as client:
                return await client.post("/name/", json=BASE | changes)

    async def test_legacy_request_returns_new_session(self):
        invoke = AsyncMock(return_value=batch("林清泉", "林若溪", "林安宁", "林明月", "林知夏"))
        response = await self.post(invoke)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["names"]), 5)
        self.assertTrue(response.json()["session_id"])
        self.assertNotIn("warning", response.json())

    async def test_interruption_keeps_previous_results(self):
        invoke = AsyncMock(side_effect=[batch("林知夏"), TimeoutError])
        response = await self.post(invoke)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["names"][0]["name"], "林知夏")
        self.assertIn("中断", response.json()["warning"])
        self.assertEqual(invoke.await_count, 2)

    async def test_partial_with_warning(self):
        session = str(uuid4())
        response = await self.post(AsyncMock(return_value=batch("林知夏")), session_id=session)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["session_id"], session)
        self.assertEqual(len(response.json()["names"]), 1)
        self.assertIn("warning", response.json())

    async def test_no_invalid_success_and_no_model_call_for_invalid_input(self):
        invoke = AsyncMock(return_value=None)
        self.assertEqual((await self.post(invoke, surname="")).status_code, 422)
        invoke.assert_not_awaited()
        self.assertEqual((await self.post(invoke)).status_code, 502)
        self.assertEqual(invoke.await_count, 3)
        self.assertEqual((await self.post(AsyncMock(side_effect=TimeoutError))).status_code, 503)
