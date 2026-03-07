"""Base Agent interface."""
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, Optional


class BaseAgent(ABC):
    """Abstract base class for all agents."""

    def __init__(self, agent_id: str, name: str, role: str):
        self.agent_id = agent_id
        self.name = name
        self.role = role
        self.messages: list = []  # outbound inter-agent message log
        self.inbox: list = []  # inbound messages
        self._team_context: Dict[str, str] = {}  # role -> agent_id mapping
        self._message_dispatcher: Optional[Callable[[Dict[str, Any]], None]] = None

    def set_team_context(self, context: Dict[str, str]):
        """Set team member mapping (role -> agent_id) for message routing."""
        self._team_context = context

    def set_message_dispatcher(self, dispatcher: Callable[[Dict[str, Any]], None]):
        """Register dispatcher used to deliver outbound messages to recipient inboxes."""
        self._message_dispatcher = dispatcher

    def resolve_target(self, role: str) -> str:
        """Resolve target agent ID by role name, falling back to role_001."""
        return self._team_context.get(role, f"{role}_001")

    @abstractmethod
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the agent's work given input data. Returns structured output."""
        ...

    def send_message(self, to_agent: str, message_type: str, payload: Any):
        """Send a structured message and route it through the shared dispatcher."""
        from src.config import utcnow
        msg = {
            "from_agent": self.agent_id,
            "to_agent": to_agent,
            "message_type": message_type,
            "payload": payload,
            "timestamp": utcnow().isoformat(),
        }
        self.messages.append(msg)
        if self._message_dispatcher:
            self._message_dispatcher(msg)
        return msg

    def receive_message(self, msg: Dict[str, Any]):
        """Append inbound message into agent inbox."""
        self.inbox.append(msg)

    def take_message(
        self,
        message_type: Optional[str] = None,
        predicate: Optional[Callable[[Dict[str, Any]], bool]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Pop the first matching message from inbox, or return None."""
        for idx, msg in enumerate(self.inbox):
            if message_type and msg.get("message_type") != message_type:
                continue
            if predicate and not predicate(msg):
                continue
            return self.inbox.pop(idx)
        return None
