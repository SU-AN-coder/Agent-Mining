"""Base Agent interface."""
from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseAgent(ABC):
    """Abstract base class for all agents."""

    def __init__(self, agent_id: str, name: str, role: str):
        self.agent_id = agent_id
        self.name = name
        self.role = role
        self.messages: list = []  # inter-agent message log

    @abstractmethod
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the agent's work given input data. Returns structured output."""
        ...

    def send_message(self, to_agent: str, message_type: str, payload: Any):
        """Record a structured message to another agent."""
        from datetime import datetime
        msg = {
            "from_agent": self.agent_id,
            "to_agent": to_agent,
            "message_type": message_type,
            "payload": payload,
            "timestamp": datetime.utcnow().isoformat(),
        }
        self.messages.append(msg)
        return msg
