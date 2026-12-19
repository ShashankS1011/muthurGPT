from types import SimpleNamespace

import httpx2 as httpx
import pytest

from muthur_gpt import bots
from muthur_gpt.llm_settings import ProviderSettings


def settings(provider, **kw):
    return ProviderSettings(provider=provider, model=kw.pop("model", "m"), **kw)


class EchoBot(bots.ChatBot):
    """Records what it was sent; optionally fails."""
    def __init__(self, fail_until_len=None, error=None):
        super().__init__("SYSTEM")
        self.calls = []
        self.fail_until_len = fail_until_len
        self.error = error

    def _complete(self, messages):
        self.calls.append(messages)
        if self.error:
            raise self.error
        if self.fail_until_len is not None and len(messages) > self.fail_until_len:
            raise bots.ContextWindowExceeded("too long")
        return f"reply {len(self.calls)}"


def test_history_is_kept_between_turns():
    bot = EchoBot()
    bot.get_reply("one")
    bot.get_reply("two")
    assert bot.calls[-1] == [
        {"role": "user", "content": "one"},
        {"role": "assistant", "content": "reply 1"},
        {"role": "user", "content": "two"}]


def test_context_overflow_trims_oldest_turns_and_retries():
    bot = EchoBot()
    for i in range(4):
        bot.get_reply(f"q{i}")
    bot.fail_until_len = 3
    assert bot.get_reply("latest").startswith("reply")
    sent = bot.calls[-1]
    assert sent[0]["role"] == "user"
    assert sent[-1] == {"role": "user", "content": "latest"}
    assert len(sent) <= 5


def test_failed_turn_is_dropped_from_history():
    bot = EchoBot(error=bots.ProviderError("down"))
    with pytest.raises(bots.ProviderError):
        bot.get_reply("hello")
    assert bot.history == []


def test_openai_compatible_bot_sends_system_prompt():
    sent = {}

    def create(**kwargs):
        sent.update(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(
            finish_reason="stop", message=SimpleNamespace(content="NOMINAL."))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    bot = bots.OpenAIChatBot("SYS", settings("github", model="openai/gpt-4.1-mini"), client=client)
    assert bot.get_reply("status") == "NOMINAL."
    assert sent["model"] == "openai/gpt-4.1-mini"
    assert sent["messages"][0] == {"role": "system", "content": "SYS"}


def test_openai_content_filter_is_a_refusal():
    def create(**kwargs):
        return SimpleNamespace(choices=[SimpleNamespace(
            finish_reason="content_filter", message=SimpleNamespace(content=None))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    bot = bots.OpenAIChatBot("SYS", settings("openai"), client=client)
    with pytest.raises(bots.ProviderError) as info:
        bot.get_reply("x")
    assert info.value.refused


def ollama_bot(handler, **options):
    http = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(handler))
    return bots.OllamaBot("SYS", settings("ollama", base_url="http://ollama",
                                          model="llama3.2:3b", options=options), http=http)


def test_ollama_uses_native_api_with_num_ctx():
    seen = {}

    def handler(request):
        import json
        seen["path"] = request.url.path
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"role": "assistant", "content": "OK."}})

    bot = ollama_bot(handler, num_ctx=16384)
    assert bot.get_reply("hi") == "OK."
    assert seen["path"] == "/api/chat"
    assert seen["body"]["options"]["num_ctx"] == 16384
    assert seen["body"]["stream"] is False


def test_ollama_missing_model_message():
    bot = ollama_bot(lambda r: httpx.Response(404, json={"error": "model not found"}))
    with pytest.raises(bots.ProviderError, match="ollama pull llama3.2:3b"):
        bot.get_reply("hi")


def test_ollama_unreachable():
    def handler(request):
        raise httpx.ConnectError("refused")
    with pytest.raises(bots.ProviderError, match="unreachable"):
        ollama_bot(handler).get_reply("hi")


class FakeClaudeMessages:
    def __init__(self, stop_reason="end_turn", text="AIRLOCK SEALED."):
        self.kwargs = None
        self.response = SimpleNamespace(
            stop_reason=stop_reason,
            content=[SimpleNamespace(type="thinking", thinking=""),
                     SimpleNamespace(type="text", text=text)])

    def create(self, **kwargs):
        self.kwargs = kwargs
        return self.response


def claude_bot(messages, **options):
    client = SimpleNamespace(beta=SimpleNamespace(messages=messages), messages=messages)
    return bots.ClaudeBot("SYS", settings("anthropic", model="claude-opus-5-5",
                                          options=options), client=client)


def test_claude_request_shape():
    messages = FakeClaudeMessages()
    bot = claude_bot(messages)
    assert bot.get_reply("airlock?") == "AIRLOCK SEALED."
    kw = messages.kwargs
    assert kw["model"] == "claude-opus-5-5"
    assert kw["output_config"] == {"effort": "low"}
    assert kw["fallbacks"] == "default"
    assert kw["betas"] == [bots.ClaudeBot.FALLBACK_BETA]
    assert kw["system"] == "SYS"
    assert kw["cache_control"] == {"type": "ephemeral"}


def test_claude_without_fallbacks_uses_plain_endpoint():
    messages = FakeClaudeMessages()
    claude_bot(messages, fallbacks=False, effort="medium").get_reply("x")
    assert "fallbacks" not in messages.kwargs
    assert messages.kwargs["output_config"] == {"effort": "medium"}


def test_claude_refusal_is_flagged():
    bot = claude_bot(FakeClaudeMessages(stop_reason="refusal", text=""))
    with pytest.raises(bots.ProviderError) as info:
        bot.get_reply("x")
    assert info.value.refused


class FakeFM:
    """Stand-in for apple_fm_sdk."""
    class FoundationModelsError(Exception):
        pass

    class ExceededContextWindowSizeError(FoundationModelsError):
        pass

    class GuardrailViolationError(FoundationModelsError):
        pass

    class RefusalError(FoundationModelsError):
        pass

    def __init__(self):
        self.instructions = []
        fm = self

        class Session:
            def __init__(self, instructions=None):
                fm.instructions.append(instructions)

            async def respond(self, prompt):
                if "guardrail" in prompt:
                    raise FakeFM.GuardrailViolationError("blocked")
                return f"ECHO {prompt.upper()}"

        self.LanguageModelSession = Session


def test_apple_bot_rebuilds_session_with_transcript():
    fm = FakeFM()
    bot = bots.AppleBot("SYS", settings("apple"), fm=fm)
    assert bot.get_reply("first") == "ECHO FIRST"
    bot.get_reply("second")
    assert fm.instructions[0] == "SYS"
    assert "PLAYER: first" in fm.instructions[1]
    assert "YOU: ECHO FIRST" in fm.instructions[1]


def test_apple_guardrail_is_a_refusal():
    bot = bots.AppleBot("SYS", settings("apple"), fm=FakeFM())
    with pytest.raises(bots.ProviderError) as info:
        bot.get_reply("guardrail please")
    assert info.value.refused


@pytest.mark.parametrize("provider,cls", [
    ("openai", bots.OpenAIChatBot), ("github", bots.OpenAIChatBot),
    ("openai_compatible", bots.OpenAIChatBot), ("ollama", bots.OllamaBot),
    ("anthropic", bots.ClaudeBot)])
def test_factory_picks_class(provider, cls, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    s = settings(provider, api_key="k", base_url="http://localhost:1")
    assert isinstance(bots.create_provider_bot("SYS", s), cls)


def test_openai_compatible_non_completion_reply_is_provider_error():
    from types import SimpleNamespace
    from muthur_gpt.llm_settings import ProviderSettings

    class Client:
        base_url = "https://proxy.example/v1"
        chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: "OK"))

    bot = bots.OpenAIChatBot("SYS", ProviderSettings(provider="github", model="m"), client=Client())
    with pytest.raises(bots.ProviderError, match="Not a chat completion reply"):
        bot.get_reply("hi")
    assert bot.history == []
