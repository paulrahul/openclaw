from dataclasses import dataclass
from typing import List, Optional


@dataclass
class Exchange:
    prompt: str
    response: str


@dataclass
class Message:
    role: str  # "user" or "claude"
    content: str


def parse_messages(buffer: str) -> List[Message]:
    messages: List[Message] = []
    current_role: Optional[str] = None
    current_lines: Optional[List[str]] = None

    for raw_line in buffer.splitlines():
        line = raw_line.rstrip()
        if line.startswith("❯"):
            if current_role and current_lines:
                messages.append(Message(current_role, "\n".join(current_lines).strip()))
            current_role = "user"
            current_lines = [line[1:].strip()]
        elif line.startswith("⏺"):
            if current_role and current_lines:
                messages.append(Message(current_role, "\n".join(current_lines).strip()))
            current_role = "claude"
            current_lines = [line[1:].strip()]
        else:
            if current_role is not None:
                if current_lines is None:
                    current_lines = []
                current_lines.append(line)

    if current_role and current_lines:
        messages.append(Message(current_role, "\n".join(current_lines).strip()))

    return messages


def parse_exchanges(buffer: str) -> List[Exchange]:
    exchanges: List[Exchange] = []
    messages = parse_messages(buffer)
    current_prompt: Optional[str] = None

    for message in messages:
        if message.role == "user":
            current_prompt = message.content
        elif message.role == "claude" and current_prompt:
            exchanges.append(Exchange(current_prompt.strip(), message.content.strip()))
            current_prompt = None

    return exchanges


def last_exchange(buffer: str) -> Optional[Exchange]:
    exchanges = parse_exchanges(buffer)
    return exchanges[-1] if exchanges else None


def last_message(buffer: str) -> Optional[Message]:
    messages = parse_messages(buffer)
    return messages[-1] if messages else None


def last_claude_message(buffer: str) -> Optional[Message]:
    messages = parse_messages(buffer)
    for message in reversed(messages):
        if message.role == "claude":
            return message
    return None
