"""
Bots to handle message/reply.

Each provider implements `_complete(messages)`, where messages is the chat
history as a list of {"role": "user"|"assistant", "content": str}. The base
class owns the system prompt, the history, and trimming when a model's context
window is exceeded.
"""
import random

from muthur_gpt import constants
from muthur_gpt import llm_settings


class ProviderError(Exception):
    """A provider call failed. `refused` marks safety refusals / guardrails."""
    def __init__(self, message, refused=False, cause=None):
        super().__init__(message)
        self.refused = refused
        self.cause = cause


class ContextWindowExceeded(ProviderError):
    """The conversation no longer fits the model's context window."""


class ChatBot():
    """
    Base class to handle interaction with chat bots.
    """
    def __init__(self, prompt="", settings=None):
        self.prompt = prompt
        self.settings = settings
        self.history = []

    def get_reply(self, user_input):
        self.history.append({"role": "user", "content": user_input})
        try:
            try:
                reply = self._complete(list(self.history))
            except ContextWindowExceeded:
                if not self._trim_history():
                    raise
                reply = self._complete(list(self.history))
        except ProviderError:
            # Drop the unanswered question so the next turn starts clean
            self.history.pop()
            raise
        self.history.append({"role": "assistant", "content": reply})
        return reply

    def _trim_history(self):
        """
        Drop the oldest user/assistant pairs, keeping the latest user message.
        Returns False if nothing could be dropped.
        """
        if len(self.history) <= 1:
            return False
        # Keep roughly the most recent half of the conversation
        keep = max(1, len(self.history) // 2)
        if keep % 2 == 0:
            keep -= 1  # history must start with a user message
        self.history = self.history[-keep:]
        return True

    def _complete(self, messages):
        raise NotImplementedError

    @staticmethod
    def create_bot(args, config, plugin, settings=None):
        """
        Build the bot for the configured provider.
        `settings` may be passed in to reuse what was resolved at startup.
        """
        if (args is not None and getattr(args, "debug", False)) or \
                config.get(constants.CONFIG_KEY_DEBUG):
            return TestBot(plugin)
        if settings is None:
            settings = llm_settings.resolve(args, config)
        return create_provider_bot(plugin.build_prompt(), settings)


def create_provider_bot(prompt, settings):
    provider = settings.provider
    if provider in ("openai", "github", "openai_compatible"):
        return OpenAIChatBot(prompt, settings)
    if provider == "ollama":
        return OllamaBot(prompt, settings)
    if provider == "anthropic":
        return ClaudeBot(prompt, settings)
    if provider == "apple":
        return AppleBot(prompt, settings)
    raise llm_settings.SettingsError(f"Unknown provider '{provider}'")


class OpenAIChatBot(ChatBot):
    """
    OpenAI, GitHub Models (Copilot) and any OpenAI-compatible endpoint
    (LM Studio, llama.cpp server, the Apple FM bridge, ...).
    """
    def __init__(self, prompt, settings, client=None):
        super().__init__(prompt, settings)
        if client is None:
            from openai import OpenAI
            kwargs = {"api_key": settings.api_key}
            if settings.base_url:
                kwargs["base_url"] = settings.base_url
            client = OpenAI(**kwargs)
        self.client = client
        self.model = settings.model

    def _complete(self, messages):
        import openai
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": self.prompt}] + messages,
                **self.settings.options.get("request", {}))
        except openai.BadRequestError as e:
            text = str(e).lower()
            if "context" in text and ("length" in text or "window" in text):
                raise ContextWindowExceeded(str(e), cause=e) from e
            if "content_filter" in text or "content management policy" in text:
                raise ProviderError(str(e), refused=True, cause=e) from e
            raise ProviderError(str(e), cause=e) from e
        except openai.OpenAIError as e:
            raise ProviderError(str(e), cause=e) from e
        if not getattr(response, "choices", None):
            # e.g. a proxy, captive portal or wrong --base-url answering
            raise ProviderError(
                f"Not a chat completion reply from {self.client.base_url}: "
                f"{str(response)[:60]!r}")
        choice = response.choices[0]
        if getattr(choice, "finish_reason", None) == "content_filter":
            raise ProviderError("Reply blocked by content filter", refused=True)
        return choice.message.content or ""


class OllamaBot(ChatBot):
    """
    Local models through Ollama's native API.

    The native /api/chat endpoint is used (not the /v1 OpenAI shim) because only
    it accepts options.num_ctx. Ollama's default context is smaller than the
    larger plugin prompts and would silently truncate them.
    """
    DEFAULT_NUM_CTX = 8192

    def __init__(self, prompt, settings, http=None):
        super().__init__(prompt, settings)
        if http is None:
            import httpx2 as httpx
            http = httpx.Client(
                base_url=settings.base_url,
                timeout=settings.options.get("timeout", 300))
        self.http = http
        self.model = settings.model
        self.num_ctx = settings.options.get("num_ctx", self.DEFAULT_NUM_CTX)
        self.keep_alive = settings.options.get("keep_alive", "30m")

    def _complete(self, messages):
        import httpx2 as httpx
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": self.prompt}] + messages,
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {"num_ctx": self.num_ctx},
        }
        try:
            response = self.http.post("/api/chat", json=payload)
        except httpx.HTTPError as e:
            raise ProviderError(f"Ollama unreachable at {self.settings.base_url}: {e}", cause=e) from e
        if response.status_code == 404:
            raise ProviderError(
                f"Ollama model '{self.model}' not found. Run: ollama pull {self.model}")
        if response.status_code >= 400:
            raise ProviderError(f"Ollama error {response.status_code}: {response.text}")
        return response.json().get("message", {}).get("content", "")


class ClaudeBot(ChatBot):
    """
    Claude through the Anthropic API.

    Credentials come from the SDK's own chain: ANTHROPIC_API_KEY, or a
    profile created with `ant auth login`.
    """
    FALLBACK_BETA = "server-side-fallback-2026-07-01"

    def __init__(self, prompt, settings, client=None):
        super().__init__(prompt, settings)
        if client is None:
            import anthropic
            kwargs = {}
            if settings.base_url:
                kwargs["base_url"] = settings.base_url
            client = anthropic.Anthropic(**kwargs)
        self.client = client
        self.model = settings.model
        self.effort = settings.options.get("effort", "low")
        self.max_tokens = settings.options.get("max_tokens", 16000)
        # Server-side refusal fallbacks: a declined turn is retried on a fallback
        # model instead of ending the reply. Set "fallbacks": false to turn off.
        self.use_fallbacks = settings.options.get("fallbacks", True)

    def _complete(self, messages):
        import anthropic
        kwargs = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": self.prompt,
            "messages": messages,
            # Automatic caching: the plugin prompt and the conversation so far
            # are read from cache on the next turn, so a long session costs
            # roughly the new turn plus cheap cache reads.
            "cache_control": {"type": "ephemeral"},
            "output_config": {"effort": self.effort},
        }
        try:
            if self.use_fallbacks:
                response = self.client.beta.messages.create(
                    betas=[self.FALLBACK_BETA], fallbacks="default", **kwargs)
            else:
                response = self.client.messages.create(**kwargs)
        except anthropic.BadRequestError as e:
            if "prompt is too long" in str(e).lower():
                raise ContextWindowExceeded(str(e), cause=e) from e
            raise ProviderError(str(e), cause=e) from e
        except anthropic.AuthenticationError as e:
            raise ProviderError(
                "Claude credentials rejected. Run `ant auth login` or set ANTHROPIC_API_KEY.",
                cause=e) from e
        except anthropic.AnthropicError as e:
            raise ProviderError(str(e), cause=e) from e
        if response.stop_reason == "refusal":
            raise ProviderError("Claude declined the request", refused=True)
        # Only the text is kept in history. Replaying no thinking blocks at all
        # is allowed, and it matters here: `!set` rebuilds the system prompt and
        # trimming drops early turns, either of which would invalidate replayed
        # thinking blocks.
        return "".join(b.text for b in response.content if b.type == "text")


class AppleBot(ChatBot):
    """
    Apple Foundation Models, on-device (macOS 26+ with Apple Intelligence).

    The SDK session is stateful; we rebuild it from our own history on each
    call so trimming and !set reloads behave like the other providers.
    """
    def __init__(self, prompt, settings, fm=None):
        super().__init__(prompt, settings)
        if fm is None:
            try:
                import apple_fm_sdk as fm
            except ImportError as e:
                raise llm_settings.SettingsError(
                    "Apple provider needs macOS 26+ and the SDK: "
                    "pip install 'muthur-gpt[apple]' (or apple-fm-sdk)") from e
            available, reason = fm.SystemLanguageModel().is_available()
            if not available:
                raise llm_settings.SettingsError(
                    f"Apple Foundation Model unavailable: {reason}. "
                    "Check Apple Intelligence is enabled in System Settings.")
        self.fm = fm

    def _complete(self, messages):
        import asyncio
        fm = self.fm
        *earlier, latest = messages
        instructions = self.prompt
        if earlier:
            transcript = "\n".join(
                f"{'PLAYER' if m['role'] == 'user' else 'YOU'}: {m['content']}"
                for m in earlier)
            instructions += "\n\nConversation so far:\n" + transcript
        try:
            session = fm.LanguageModelSession(instructions=instructions)
            reply = session.respond(latest["content"])
            if asyncio.iscoroutine(reply):
                reply = asyncio.run(reply)
        except fm.ExceededContextWindowSizeError as e:
            raise ContextWindowExceeded(str(e), cause=e) from e
        except (fm.GuardrailViolationError, fm.RefusalError) as e:
            raise ProviderError(str(e), refused=True, cause=e) from e
        except fm.FoundationModelsError as e:
            raise ProviderError(str(e), cause=e) from e
        return str(reply)


class TestBot(ChatBot):
    """
    Bot for testing without accessing an online API.
    Plugins can filter replies as necessary.
    """
    def __init__(self, plugin):
        super().__init__()
        self.plugin = plugin

    def _complete(self, messages):
        """
        Use test reply from plugin if implemented for this input.
        Otherwise, use placeholder.
        """
        user_input = messages[-1]["content"]
        reply = self.plugin.get_test_reply(user_input)
        if not reply:
            reply = random.choice(
                ["Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore et dolore magna aliqua.",
                 "Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.",
                 "Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum."])
        return reply
