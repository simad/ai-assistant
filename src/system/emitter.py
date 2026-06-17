
# src/system/emitter.py
import traceback
from typing import Callable, List

class EventBus:
    """
    A simple publish-subscribe event bus for decoupling agents from UI.
    Agents emit events, UI subscribes to them.
    """
    _subscribers: List[Callable] = []

    @classmethod
    def subscribe(cls, callback: Callable[[str, str], None]) -> None:
        """
        Subscribe a callback to receive events.
        Callback signature: callback(text: str, channel: str)
        """
        if callback not in cls._subscribers:
            cls._subscribers.append(callback)

    @classmethod
    def unsubscribe(cls, callback: Callable[[str, str], None]) -> None:
        """Unsubscribe a callback from receiving events."""
        if callback in cls._subscribers:
            cls._subscribers.remove(callback)

    @classmethod
    def emit(cls, text: str, channel: str = "content") -> None:
        """
        Emit an event to all subscribers.
        
        Channels:
          - 'thinking': Reasoning/chain-of-thought tokens
          - 'content': Actual response tokens  
          - 'status': System messages (tool info, model swaps)
          - 'tool_event': Tool execution events (JSON)
          - 'memory': Memory retrieval/storage events
          - 'error': Error messages (exceptions, failures)
        """
        for subscriber in cls._subscribers:
            try:
                subscriber(text, channel)
            except Exception as e:
                print(f"⚠️  EventBus subscriber error: {e}")
                traceback.print_exc()

    @classmethod
    def emit_error(cls, error: str, exception: Exception = None) -> None:
        """
        Convenience method to emit an error with consistent formatting.

        Args:
            error: A message describing what failed.
            exception: Optional exception to append to the message.
        """
        error_msg = f"{error}: {str(exception)}" if exception else str(error)
        cls.emit(error_msg, channel="error")

    @classmethod
    def clear(cls) -> None:
        """Clear all subscribers (useful for testing)."""
        cls._subscribers.clear()
