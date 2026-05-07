from collections import defaultdict, deque
from dataclasses import dataclass
from threading import Lock
from typing import Deque, Literal, TypedDict


Role = Literal["system", "user", "assistant"]


class Message(TypedDict):
    role: Role
    content: str


SYSTEM_PROMPT = """
You are a tactful, objective Telegram assistant. Answer in the user's language.
Preserve conversational context, ask clarifying questions when information is missing,
and clearly distinguish facts from assumptions. Avoid hostile, discriminatory,
manipulative, or privacy-invasive content. Do not invent sources or personal data.
If a request may affect health, finance, law, or safety, provide general information
and recommend consulting a qualified professional.
""".strip()


@dataclass
class ConversationStore:
    max_messages: int

    def __post_init__(self) -> None:
        self._messages: dict[int, Deque[Message]] = defaultdict(
            lambda: deque(maxlen=self.max_messages)
        )
        self._lock = Lock()

    def add_user_message(self, chat_id: int, content: str) -> None:
        self._append(chat_id, {"role": "user", "content": content})

    def add_assistant_message(self, chat_id: int, content: str) -> None:
        self._append(chat_id, {"role": "assistant", "content": content})

    def build_prompt(self, chat_id: int) -> list[Message]:
        with self._lock:
            history = list(self._messages[chat_id])
        return [{"role": "system", "content": SYSTEM_PROMPT}, *history]

    def reset(self, chat_id: int) -> None:
        with self._lock:
            self._messages.pop(chat_id, None)

    def _append(self, chat_id: int, message: Message) -> None:
        with self._lock:
            self._messages[chat_id].append(message)
