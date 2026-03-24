"""
groq.py
Wrapper around the Groq API for the job search agent.
Handles chat completions, tool/function calling, and error handling.

Setup:
  pip install groq
  Make sure your .env file has: GROQ_API_KEY=your_key_here
"""

import os
import json
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))
DEFAULT_MODEL = "llama-3.3-70b-versatile"


def chat(messages, system_prompt=None, tools=None, model=DEFAULT_MODEL, temperature=0.3):
    """
    Send a chat completion request to Groq.

    Returns dict with keys: "content", "tool_call", "raw"
    """
    full_messages = []
    if system_prompt:
        full_messages.append({"role": "system", "content": system_prompt})
    full_messages.extend(messages)

    request_args = {
        "model": model,
        "messages": full_messages,
        "temperature": temperature,
        "max_tokens": 4096,
    }

    if tools:
        request_args["tools"] = tools
        request_args["tool_choice"] = "auto"

    try:
        response = client.chat.completions.create(**request_args)
    except Exception as e:
        print(f"  [Groq] API error: {e}")
        return {
            "content": f"Sorry, I ran into an error talking to the AI model: {e}",
            "tool_call": None,
            "raw": None,
        }

    message = response.choices[0].message

    tool_call = None
    if message.tool_calls:
        tc = message.tool_calls[0]
        tool_call = {
            "id": tc.id,
            "name": tc.function.name,
            "arguments": json.loads(tc.function.arguments),
        }

    return {
        "content": message.content,
        "tool_call": tool_call,
        "raw": response,
    }


def send_tool_result(messages, tool_call_id, tool_name, result, system_prompt=None, tools=None, model=DEFAULT_MODEL):
    """
    Send a tool's result back to the LLM so it can interpret the data.
    """
    messages_with_result = messages + [
        {
            "role": "tool",
            "tool_call_id": tool_call_id,
            "name": tool_name,
            "content": result if isinstance(result, str) else json.dumps(result),
        }
    ]

    return chat(
        messages=messages_with_result,
        system_prompt=system_prompt,
        tools=tools,
        model=model,
    )
