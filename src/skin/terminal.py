import asyncio
import json
from datetime import datetime
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll, HorizontalScroll
from textual.widgets import Header, Footer, Input, Static, RichLog, Markdown
from textual.color import Color
from textual.reactive import reactive
from config import WORKSPACE, PERSONA
import sys
from src.system.emitter import EventBus

class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    DIM = '\033[2m'



class ChatMessage(Markdown):
    """A single chat message that renders Markdown (including tables)."""
    def on_mount(self) -> None:
        # Markdown widgets sometimes need a little help with styling
        self.styles.height = "auto"
        self.styles.margin = (0, 0, 1, 0)

class TimelineEvent(Static):
    """A single event card in the timeline."""
    def __init__(self, tool_name: str, summary: str, **kwargs):
        icon = {
            "read_file": "📖",
            "write_file": "✍️",
            "run_command": "⚙️",
            "memory_search": "🔍",
            "query_obsidian_tasks": "📋",
        }.get(tool_name, "🔧")

        content = f"{icon} [b]{tool_name}[/b]\n[dim]{summary}[/dim]"
        super().__init__(content, markup=True, **kwargs)
        self.styles.width = 25
        self.styles.height = 6
        self.styles.border = ("solid", "cyan")
        self.styles.margin = (0, 1)

class ThinkingIndicator(Static):
    """An expandable/collapsible thinking block."""
    expanded = reactive(False)

    def __init__(self, **kwargs):
        super().__init__("", markup=True, **kwargs)
        self.raw_content = ""

    def on_click(self) -> None:
        self.expanded = not self.expanded

    def update_thinking(self, text: str) -> None:
        """Update the internal buffer and refresh the view."""
        self.raw_content = text
        self._refresh_display()

    def watch_expanded(self, expanded: bool) -> None:
        self._refresh_display()

    def _refresh_display(self) -> None:
        if not self.raw_content:
            self.update("[dim]💭 Thinking...[/dim]")
            return
        arrow = "▼" if self.expanded else "▶"
        title = f"[dim]{arrow} 💭 Reasoning[/dim]"
        if self.expanded:
            self.update(f"{title}\n[italic dim]{self.raw_content}[/italic dim]")
        else:
            preview = self.raw_content.replace("\n", " ")[:60]
            self.update(f"{title} [dim italic]{preview}...[/dim italic]")


class AstraTUI(App):
    CSS_PATH = "terminal.tcss"
    BINDINGS = [("c", "clear_log", "Clear Chat"), ("q", "quit", "Quit")]

    is_thinking = reactive(False)

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="astra-status-bar"):
            yield Static("ASTRA v2.0 // Malta", id="header")
            yield Static("IDLE", id="status-tag")
        with Horizontal(id="workspace"):
            yield Static("📂 [b]WORKSPACE[/b]", classes="sidebar-title")
            yield Static(f" [dim]{WORKSPACE}[/dim]", id="workspace-path")
        with Horizontal():
            with Vertical(id="main-chat"):
                yield VerticalScroll(id="chat-container")
                yield Input(placeholder="Send a message to Astra...", id="user-input")
        with Vertical(id="timeline-section"):
            yield Static("⏱️  [b]EVENT TIMELINE[/b]", id="timeline-header")
            yield HorizontalScroll(id="timeline-container")
        # with Vertical(id="logs-section"):
        #     yield Static("⏱️  [b]LOGS[/b]", id="logs-header")
        #     yield RichLog(id="astra_console", highlight=True, markup=True)
        yield Footer()

    # def on_ready(self) -> None:
    #     # Find the log widget
    #     console = self.query_one("#astra_console")
    #
    #     # Hijack sys.stdout and sys.stderr
    #     redirector = LogRedirector(console)
    #     sys.stdout = redirector
    #     sys.stderr = redirector
    #
    #     print("✅ Global Redirection Active: All prints now routed here.")
    def on_mount(self) -> None:
        self.theme = "rose-pine"
        self.session_key = "agent:main:repl"
        self._response_widget: ChatMessage | None = None
        self._thinking_widget: ThinkingIndicator | None = None
        self._thinking_buffer: str = ""
        self._response_buffer: str = ""
        self.set_interval(1, self._update_clock)
        self._mount_message("🧬 [b][cyan]Astra Interface Connected.[/cyan][/b]", use_markdown=False)

        EventBus.subscribe(self._on_agent_event)

    # ─── Clock ───

    def on_unmount(self) -> None:
        EventBus.unsubscribe(self._on_agent_event)

    def _update_clock(self) -> None:
        tag = self.query_one("#status-tag")
        tag.update("🕓" + datetime.now().strftime("%A, %b %d <> %H:%M:%S"))

    # ─── Chat helpers (must run on the UI thread) ───

    def _mount_message(self, content: str, is_user: bool = False, use_markdown: bool = True, is_reflex: bool = False) -> Static:
        """Mounts either a Markdown widget or a Static Rich widget."""
        container = self.query_one("#chat-container")

        # 2. Create the Body Widget
        if use_markdown:
            # This handles your tables and markdown rendering
            widget = ChatMessage(content)
            if is_user:
                widget.border_title = PERSONA["user_name"]
                widget.add_class("user-bubble")
            elif is_reflex:
                widget.border_title = "🧬 REFLEX"
                widget.add_class("reflex-bubble")
            else:
                widget.border_title = "Astra"
                widget.add_class("astra-bubble")
        else:
            # This handles system alerts or simple rich text
            widget = Static(content, markup=True)

        container.mount(widget)
        container.scroll_end(animate=False)
        return widget

    def _do_update_response(self, text: str) -> None:
        """Replace the content of the response widget. UI thread only."""
        if self._response_widget is not None:
            self._response_widget.update(text)
            self.query_one("#chat-container").scroll_end(animate=False)

    def _do_update_thinking(self, text: str) -> None:
        """Update the thinking indicator content. UI thread only."""
        if self._thinking_widget is not None:
            self._thinking_widget.update_thinking(text)
            self.query_one("#chat-container").scroll_end(animate=False)

    def _add_timeline_event(self, event: dict) -> None:
        """Add a new event card to the timeline. UI thread only."""
        container = self.query_one("#timeline-container")
        # Summarize the result intelligently
        tool = event["tool"]
        result = event["result"]
        try:
            event_widget = TimelineEvent(tool, result)
            container.mount(event_widget)
            container.scroll_end(animate=True)

            events = container.query(TimelineEvent)
            if len(events) > 20:
                events[0].remove()
        except Exception as e:
            # Log the error but don't crash the UI
            print(f"Failed to add timeline event: {e}")

    def _on_agent_event(self, text: str, channel: str = "status") -> None:
        """Thread-safe callback that routes text to the correct widget by channel."""
        if channel == "thinking":
            self._thinking_buffer += text
            snapshot = self._thinking_buffer
            self.call_from_thread(self._do_update_thinking, snapshot)

        elif channel == "content":
            if self._response_widget is None:
                is_reflex = "🧬 [REFLEX]" in text
                self.call_from_thread(self._create_streaming_bubble, text, is_reflex)
            else:
                # Normal ongoing stream
                self._response_buffer += text
                snapshot = self._response_buffer
                self.call_from_thread(self._do_update_response, snapshot)

        elif channel == "status":
            # Status messages (tool execution, model swaps, etc.) go to the status bar
            tag = self.query_one("#status-tag", Static)
            self.call_from_thread(tag.update, text.strip())

        elif channel == "tool_event":
            # Parse the event and add to timeline
            event = json.loads(text)
            self.call_from_thread(self._add_timeline_event, event)

        elif channel == "memory":
            event = {"tool": "memory", "result": text}
            self.call_from_thread(self._add_timeline_event, event)

    # ─── Input handling ───
    def _create_streaming_bubble(self, first_token: str, is_reflex: bool) -> None:
        """Mounts the Astra bubble only once content actually starts flowing."""
        self._response_buffer = first_token
        # Create the widget with the first token already in it
        new_widget = self._mount_message(first_token, is_user=False, is_reflex=is_reflex)

        # If it's a standard stream, save the reference so we can append to it
        # If it's a reflex, we leave it as None so the next message starts a new one
        if not is_reflex:
            self._response_widget = new_widget

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        from src.brain.agents import AGENTS, resolve_agent

        user_input = event.value.strip()
        if not user_input or self.is_thinking:
            return

        self.query_one("#user-input").value = ""
        self._mount_message(user_input, is_user=True, use_markdown=True)

        if user_input.lower() == "/new":
            self.session_key = f"agent:main:repl:{datetime.now().strftime('%Y%m%d%H%M%S')}"
            self._mount_message("[yellow][System] Session reset.[/yellow]", use_markdown=False)
            return

        agent_id, message_text = resolve_agent(user_input)
        agent_config = AGENTS[agent_id]
        sk = f"{agent_config['session_prefix']}:repl" if agent_id != "main" else self.session_key

        self.is_thinking = True
        self._thinking_buffer = ""
        self._response_buffer = ""

        # Mount thinking indicator (collapsed by default)
        container = self.query_one("#chat-container")
        self._thinking_widget = ThinkingIndicator(classes="thinking-indicator")
        container.mount(self._thinking_widget)

        self.run_worker(
            self._run_agent(sk, message_text, agent_config),
            thread=True,
        )

    async def _run_agent(self, sk: str, text: str, config: dict) -> None:
        """Background worker that runs the agent turn."""
        from src.brain.agents import run_agent_turn

        try:
            await asyncio.to_thread(
                run_agent_turn, sk, text, config
            )
        except Exception as e:
            self.call_from_thread(
                self._mount_message, f"[red]Error: {e}[/red]", use_markdown=False
            )
        finally:
            self._response_widget = None
            self._thinking_widget = None
            self.is_thinking = False

    # ─── Actions ───

    def action_clear_log(self) -> None:
        container = self.query_one("#chat-container")
        for widget in container.query(ChatMessage):
            widget.remove()
        for widget in container.query(ThinkingIndicator):
            widget.remove()
