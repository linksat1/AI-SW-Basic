"""AI API 연동.

- 호출은 서버에서만 수행한다(API 키는 브라우저로 나가지 않는다).
- 타임아웃(AI_TIMEOUT_SECONDS)을 걸고, SDK 예외를 서비스 오류 코드(AIError)로 바꾼다.
- AI_PROVIDER=mock 이면 외부 호출 없이 데모 응답을 만든다(테스트, 키 없는 시연용).
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

import anthropic

from .config import Settings

SYSTEM_PROMPT = (
    "당신은 웹 서비스 'AI 챗봇'의 도우미입니다. 사용자의 질문에 한국어로 정확하고 간결하게 답하세요. "
    "앞선 대화가 함께 주어지면 그 맥락을 이어서 답하고, 사용자가 이전 질문이나 답변을 물으면 대화 기록을 근거로 알려 주세요. "
    "모르는 내용은 추측하지 말고 모른다고 말하세요."
)

# 서버 측 거절(refusal) 대체 모델 기능을 지원하는 모델
_FALLBACK_MODELS = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-1", "claude-fable-5-2"}


class AIError(Exception):
    """사용자에게 보여줄 메시지와 오류 코드를 가진 AI 호출 실패."""

    def __init__(self, code: str, status_code: int, user_message: str, detail: str = ""):
        super().__init__(f"{code}: {detail or user_message}")
        self.code = code
        self.status_code = status_code
        self.user_message = user_message
        self.detail = detail


@dataclass
class AIResult:
    answer: str
    model: str
    latency_ms: int
    truncated: bool = False


def build_messages(history: list[tuple[str, str]], question: str) -> list[dict]:
    """최근 Q/A(오래된 순)와 이번 질문으로 messages 배열을 만든다."""
    messages: list[dict] = []
    for q, a in history:
        messages.append({"role": "user", "content": q})
        messages.append({"role": "assistant", "content": a})
    messages.append({"role": "user", "content": question})
    return messages


class AIClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._client: anthropic.AsyncAnthropic | None = None

    @property
    def model(self) -> str:
        return "mock" if self.settings.ai_provider == "mock" else self.settings.ai_model

    def _anthropic(self) -> anthropic.AsyncAnthropic:
        if self._client is None:
            self._client = anthropic.AsyncAnthropic(
                api_key=self.settings.anthropic_api_key,
                timeout=self.settings.ai_timeout_seconds,
                max_retries=self.settings.ai_max_retries,
            )
        return self._client

    async def generate(self, history: list[tuple[str, str]], question: str) -> AIResult:
        started = time.perf_counter()
        if self.settings.ai_provider == "mock":
            answer = await _mock_answer(history, question)
            return AIResult(answer, "mock", int((time.perf_counter() - started) * 1000))

        if not self.settings.anthropic_api_key:
            raise AIError("AI_NOT_CONFIGURED", 503, "AI 서비스가 아직 설정되지 않았어요. 관리자에게 문의해 주세요.",
                          "ANTHROPIC_API_KEY is not set")

        params = dict(
            model=self.settings.ai_model,
            max_tokens=self.settings.ai_max_tokens,
            system=SYSTEM_PROMPT,
            messages=build_messages(history, question),
            output_config={"effort": self.settings.ai_effort},
        )
        client = self._anthropic()
        try:
            if self.settings.ai_model in _FALLBACK_MODELS:
                # 안전 분류기가 거절하면 서버가 같은 요청을 대체 모델로 다시 처리한다.
                response = await client.beta.messages.create(
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default", **params
                )
            else:
                response = await client.messages.create(**params)
        except anthropic.APITimeoutError as e:
            raise AIError("AI_TIMEOUT", 504, "현재 응답이 지연되고 있어요. 잠시 후 다시 시도해 주세요.", str(e)) from e
        except anthropic.APIConnectionError as e:
            raise AIError("AI_CONNECTION", 503, "AI 서비스에 연결하지 못했어요. 잠시 후 다시 시도해 주세요.", str(e)) from e
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
            raise AIError("AI_AUTH", 502, "AI 서비스 인증에 실패했어요. 관리자에게 문의해 주세요.", e.message) from e
        except anthropic.RateLimitError as e:
            raise AIError("AI_RATE_LIMIT", 503, "요청이 많아 잠시 처리할 수 없어요. 잠시 후 다시 시도해 주세요.", e.message) from e
        except anthropic.NotFoundError as e:
            raise AIError("AI_CONFIG", 502, "AI 모델 설정에 문제가 있어요. 관리자에게 문의해 주세요.", e.message) from e
        except anthropic.BadRequestError as e:
            raise AIError("AI_BAD_REQUEST", 502, "AI 요청을 처리하지 못했어요. 질문을 바꿔 다시 시도해 주세요.", e.message) from e
        except anthropic.APIStatusError as e:
            raise AIError("AI_UNAVAILABLE", 503, "AI 서비스에 일시적인 문제가 있어요. 잠시 후 다시 시도해 주세요.",
                          f"{e.status_code} {e.message}") from e

        latency_ms = int((time.perf_counter() - started) * 1000)
        if response.stop_reason == "refusal":
            raise AIError("AI_REFUSED", 422, "이 질문에는 답변할 수 없어요. 다른 질문을 해 주세요.", "stop_reason=refusal")

        answer = "".join(block.text for block in response.content if block.type == "text").strip()
        if not answer:
            raise AIError("AI_EMPTY", 502, "AI가 빈 응답을 보냈어요. 다시 시도해 주세요.", f"stop_reason={response.stop_reason}")
        truncated = response.stop_reason == "max_tokens"
        if truncated:
            answer += "\n\n(응답이 길어 일부가 잘렸어요.)"
        return AIResult(answer, response.model, latency_ms, truncated)


async def _mock_answer(history: list[tuple[str, str]], question: str) -> str:
    """키 없이 흐름을 확인하는 데모 응답. '!timeout', '!error' 로 실패를 흉내 낼 수 있다."""
    await asyncio.sleep(0.05)
    if question.startswith("!timeout"):
        raise AIError("AI_TIMEOUT", 504, "현재 응답이 지연되고 있어요. 잠시 후 다시 시도해 주세요.", "mock timeout")
    if question.startswith("!error"):
        raise AIError("AI_UNAVAILABLE", 503, "AI 서비스에 일시적인 문제가 있어요. 잠시 후 다시 시도해 주세요.", "mock error")
    if history:
        last_q, last_a = history[-1]
        preview = last_a if len(last_a) <= 60 else last_a[:60] + "..."
        return (f"[mock] 직전에 '{last_q}'라고 물어보셨고, 저는 '{preview}'라고 답했습니다. "
                f"이번 질문 '{question}'은 최근 대화 {len(history)}개를 참고해 받았어요.")
    return f"[mock] '{question}'에 대한 데모 응답입니다. 실제 AI 응답을 받으려면 AI_PROVIDER=anthropic 으로 설정하세요."
