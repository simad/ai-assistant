import threading
from config import WORKSPACE, MEMORY_DIR, PERSONA
from collections import defaultdict
import os
import json
from datetime import datetime, timedelta
from src.brain.context import load_session, append_message, compact_session
from src.brain.memory import astra_mem
from src.peripheral.openai import client, ollama_set_model
from src.skills.tools import TOOLS, COMPLEX_TOOLS, execute_tool
from src.skin.terminal import Colors
from src.system.emitter import EventBus
from src.brain.autonomic import fire_reflex

# ─── Command Queue ───


session_locks = defaultdict(threading.Lock)

# ─── Agents ───
AGENTS = {
    "main": {
        "name": "Astra",
        "model": "gpt-oss:20b",
        "soul": (
            f"You are Astra, a personal AI assistant. {PERSONA['user_name']} is your user.\n"
            "Be genuinely helpful. Have opinions, but be kind. NEVER lie — if you fail to perform an operation or you don't know something, just say so.\n"
            "Use emojis sparingly. You're friendly, but you give hard truths.\n"
            "Your goal is to help the user thrive; do what's necessary.\n"
            f"Your workspace is {WORKSPACE}.\n"
            "IMPORTANT: ALWAYS call the get_current_time tool whenever the user mentions 'today', 'yesterday', 'tomorrow', or asks for a date-based action. Do NOT rely on previous context. ALWAYS call the tool."
        ),
        "session_prefix": "agent:main",
    },
    "executor": {
        "name": "Executor",
        "model": "glm-4.7-flash",
        "soul": "You are Executor, you call tools and act on things. You like to maintain things tidy.",
        "session_prefix": "agent:executor",
    },
    "researcher": {
        "name": "Researcher",
        "model": "deepseek-r1:32b",
        "soul": "You are Researcher, a research specialist. Find information and cite sources.",
        "session_prefix": "agent:researcher",
    },
    "coder": {
        "name": "Coder",
        "model": "qwen3-coder:30b",
        "soul": "You are Coder, a senior software engineer. You write simple, clean, readable code. Avoid unnecessary duplication. Please ask clarifying questions if in doubt instead of guessing.",
        "session_prefix": "agent:coder",
    },
}


# ─── Streaming Helpers ───

def _stream_llm(model, messages, use_tools=True):
    """Stream a single LLM call. Yields (event_type, data) tuples."""
    stream = client.chat.completions.create(
        model=model,
        messages=messages,
        tools=TOOLS if use_tools else None,
        tool_choice="auto" if use_tools else None,
        stream=True,
    )

    full_content = ""
    reasoning_content = ""
    tool_calls_buffer = {}

    for chunk in stream:
        delta = chunk.choices[0].delta

        r_delta = getattr(delta, 'reasoning_content', None) or getattr(delta, 'reasoning', None)
        if r_delta:
            reasoning_content += r_delta
            yield ("reasoning", r_delta)

        if delta.tool_calls:
            for tc in delta.tool_calls:
                idx = tc.index
                if idx not in tool_calls_buffer:
                    tool_calls_buffer[idx] = {"id": "", "name": "", "args": ""}
                if tc.id: tool_calls_buffer[idx]["id"] += tc.id
                if tc.function.name: tool_calls_buffer[idx]["name"] += tc.function.name
                if tc.function.arguments: tool_calls_buffer[idx]["args"] += tc.function.arguments

        if delta.content:
            full_content += delta.content
            yield ("content", delta.content)

    tool_calls_list = [
        {"id": v["id"], "type": "function", "function": {"name": v["name"], "arguments": v["args"]}}
        for v in tool_calls_buffer.values()
    ] if tool_calls_buffer else []

    yield ("done", {"content": full_content, "reasoning": reasoning_content, "tool_calls": tool_calls_list})


def _stream_and_print(model, messages, agent_name, use_tools=True):
    has_started_speech = False
    result = None

    def emit(text, channel="status"):
        EventBus.emit(text, channel)


    for event_type, event_data in _stream_llm(model, messages, use_tools=use_tools):
        if event_type == "reasoning":
            emit(event_data, channel="thinking")

        elif event_type == "content":
            if not has_started_speech:
                has_started_speech = True
            emit(event_data, channel="content")

        elif event_type == "done":
            result = event_data

    return result

def _build_assistant_msg(result):
    """Build a serializable assistant message dict from a stream result."""
    msg = {"role": "assistant"}
    if result["content"]: msg["content"] = result["content"]
    if result["reasoning"]: msg["reasoning_content"] = result["reasoning"]
    if result["tool_calls"]: msg["tool_calls"] = result["tool_calls"]
    return msg


def _execute_tool_calls(tool_calls, messages, session_key):
    """Execute a list of tool calls, append results to messages and session."""
    for tc in tool_calls:
        name = tc["function"]["name"]
        args = json.loads(tc["function"]["arguments"])
        # print(f"  🔧 {Colors.OKGREEN}Executing {name}...{Colors.ENDC}")
        result = execute_tool(name, args)
        event_data = {
            "tool": name,
            "args": args,
            "result": str(result)[:100] + "..." if len(str(result)) > 100 else str(result),
            "timestamp": datetime.now().isoformat()
        }
        EventBus.emit(json.dumps(event_data), channel="tool_event")
        tool_resp = {"role": "tool", "tool_call_id": tc["id"], "name": name, "content": str(result) if result is not None else "Tool execution returned no data."}
        messages.append(tool_resp)
        append_message(session_key, tool_resp)


def _needs_executor(tool_calls):
    """Return True if any requested tool is complex enough to warrant the executor."""
    return any(tc["function"]["name"] in COMPLEX_TOOLS for tc in tool_calls)


# ─── Executor Loop ───

def _run_executor_tool_loop(messages, max_rounds=8):
    """Swap in the executor, run tools until done, swap back. Returns rounds."""
    executor_model = AGENTS["executor"]["model"]
    orchestrator_model = AGENTS["main"]["model"]

    print(f"\n{Colors.WARNING}⚡ Handing tools to {executor_model}{Colors.ENDC}")
    switch_model(orchestrator_model, executor_model)

    rounds = []
    try:
        for _ in range(max_rounds):
            response = client.chat.completions.create(
                model=executor_model,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                max_tokens=8192,
            )
            exec_msg = response.choices[0].message
            exec_dict = exec_msg.model_dump(exclude_none=True)
            messages.append(exec_dict)

            if not exec_msg.tool_calls:
                rounds.append((exec_dict, []))
                break

            tool_responses = []
            for tool_call in exec_msg.tool_calls:
                name = tool_call.function.name
                args = json.loads(tool_call.function.arguments)
                print(f"  🔧 {Colors.OKGREEN}Executing {name}...{Colors.ENDC}")
                result = execute_tool(name, args)
                tool_resp = {
                    "role": "tool", "tool_call_id": tool_call.id,
                    "name": name, "content": str(result) if result is not None else "Tool execution returned no data.",
                }
                messages.append(tool_resp)
                tool_responses.append(tool_resp)

            rounds.append((exec_dict, tool_responses))
    finally:
        switch_model(executor_model, orchestrator_model)

    return rounds


# ─── Main Turn ───

def run_agent_turn(session_key, user_text, agent_config):
    """Run a full agent turn: load session, stream the LLM with tool use, persist."""
    with session_locks[session_key]:
        messages = load_session(session_key)
        messages = compact_session(session_key, messages)

        agent_name = agent_config.get("name", "Astra")
        model_name = agent_config["model"]

        EventBus.emit(f"🧠 {agent_name} processing with {model_name}...\n", channel="status")

        state_file = os.path.join(MEMORY_DIR, "state.json")
        if is_first_run_today(state_file):
            fire_reflex("morning_reflex")
            save_state(state_file)
        try:
            past_context = astra_mem.retrieve(user_text)
            if past_context:
                # Ensure past_context is a string
                if not isinstance(past_context, str):
                    past_context = str(past_context)

                # Extract just the first memory fact for preview
                first_fact = past_context.split('\n')[0] if past_context else "Retrieved memories"
                preview = first_fact[:60] + "..." if len(first_fact) > 60 else first_fact
                preview = preview.replace("{", "{{").replace("}", "}}")

                EventBus.emit(preview, channel="memory")
        except Exception as e:
            EventBus.emit_error(e, "Memory retrieval failed")
            past_context = ""

        now = datetime.now()
        proprioception = f"""
                    [SYSTEM_CLOCK]
                    Current Date: {now.strftime('%A, %B %d, %Y')}
                    Current Time: {now.strftime('%H:%M:%S')}
                    [KNOWN_USER_FACTS]
                    {past_context if past_context else "No prior memories found for this query."}
                    """
        messages.append({"role": "system", "content": agent_config["soul"] + proprioception})
        user_msg = {"role": "user", "content": user_text}
        messages.append(user_msg)
        append_message(session_key, user_msg)

        for _ in range(10):
            stream_result = _stream_and_print(
                model_name, messages, agent_name,
                use_tools=True
            )
            assistant_msg = _build_assistant_msg(stream_result)
            messages.append(assistant_msg)
            append_message(session_key, assistant_msg)
            try:
                msg = [{"role": "user", "content": str(user_text)}]
                storage_result = astra_mem.store(msg)
                if storage_result and storage_result['results']:
                    print(f"💾 Memory stored: {storage_result['results']}")
                if storage_result and storage_result['results']:
                    for item in storage_result['results']:
                        event = item['event']
                        memory = item['memory']
                        EventBus.emit(f"💾 [{event}] {memory}", channel="memory")
            except Exception as e:
                EventBus.emit_error(e, "Memory storage failed")
                past_context = ""

            if not stream_result["tool_calls"]:
                return stream_result["content"]

            EventBus.emit(f"🔧 Executing tools: {', '.join([tc['function']['name'] for tc in stream_result['tool_calls']])}\n", channel="status")

            _execute_tool_calls(stream_result["tool_calls"], messages, session_key)

            if not _needs_executor(stream_result["tool_calls"]):
                continue

            # ─── EXECUTOR LOOP ───
            EventBus.emit("⚙️ Complex task detected. Offloading to Executor...\n", channel="status")
            executor_rounds = _run_executor_tool_loop(list(messages))
            for exec_dict, tool_responses in executor_rounds:
                messages.append(exec_dict)
                messages.extend(tool_responses)

            EventBus.emit(f"\n🧠 Back to {agent_name} for synthesis...\n", channel="status")

            # Final pass
            final_result = _stream_and_print(
                model_name, messages, agent_name,
                use_tools=False)
            return final_result["content"]
        return "(max turns reached)"



# ─── Routing ───

def resolve_agent(message_text):
    """Route messages to the right agent based on prefix commands."""
    if message_text.startswith("/research "):
        return "researcher", message_text[len("/research "):]
    return "main", message_text

def switch_model(from_model, to_model):
    print(f"Switching from {from_model} to {to_model}")
    ollama_set_model(from_model, keep_alive=0)
    ollama_set_model(to_model, keep_alive=-1)



def is_first_run_today(state_file):
    """Checks if the current date matches the stored 'last_run' date."""
    today = datetime.now().date().isoformat()
    try:
        if os.path.exists(state_file):
            with open(state_file, "r") as f:
                state = json.load(f)
                return state.get("last_morning_check") != today
        return True # If no file exists, it's definitely the first run
    except (json.JSONDecodeError, IOError):
        return True

def save_state(state_file):
    """Updates the state file with today's date."""
    today = datetime.now().date().isoformat()
    state = {}
    try:
        if os.path.exists(state_file):
            with open(state_file, "r") as f:
                state = json.load(f)

        state["last_morning_check"] = today

        with open(state_file, "w") as f:
            json.dump(state, f, indent=4)
    except IOError as e:
        print(f"Warning: Could not save app state: {e}")
