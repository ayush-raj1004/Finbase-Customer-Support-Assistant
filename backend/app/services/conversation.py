"""Short-lived, in-memory chat history used only to understand follow-up questions."""
import re
from collections import OrderedDict

from app.services.retriever import categories_in, tokenize

FOLLOW_UP = re.compile(r"^\s*(and|also|then|so|what about|how about|is there|are there|what if)\b"
                       r"|\b(it|its|that|this|those|them|same)\b", re.I)


class ConversationStore:
    def __init__(self, max_sessions: int = 500):
        self.sessions: OrderedDict[str, str] = OrderedDict()   # conversation id -> current topic question
        self.max_sessions = max_sessions

    def resolve(self, conversation_id: str, question: str) -> str:
        """Turn 'What about senior citizens?' into a question that can be searched on its own."""
        topic = self.sessions.get(conversation_id)
        if topic:
            new_areas, old_areas = set(categories_in(question)), set(categories_in(topic))
            looks_like_follow_up = bool(FOLLOW_UP.search(question)) or len(tokenize(question)) <= 1
            if looks_like_follow_up and (not new_areas or new_areas & old_areas):
                return f"{topic.rstrip(' ?')}? {question}"
        return question

    def remember(self, conversation_id: str, question: str, standalone: str) -> None:
        # Keep the original topic while the user is still following up on it.
        topic = self.sessions.get(conversation_id) if standalone != question else question
        self.sessions[conversation_id] = topic or question
        self.sessions.move_to_end(conversation_id)
        while len(self.sessions) > self.max_sessions:
            self.sessions.popitem(last=False)

    def reset(self, conversation_id: str) -> None:
        self.sessions.pop(conversation_id, None)
