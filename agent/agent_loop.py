"""
agent_loop.py
The central decision loop for the job search agent.

Flow:
  1. User sends a message
  2. Agent sends it to the LLM with tool definitions
  3. If the LLM wants to call a tool → execute it → send results back to the LLM
  4. LLM interprets the results and responds to the user
  5. Repeat

The agent keeps a conversation history so context builds over time.
"""

import json
from models.groq import chat, send_tool_result
from agent.prompts import AGENT_SYSTEM_PROMPT
from agent.tools_registry import TOOL_DEFINITIONS, execute_tool


class JobSearchAgent:
    """
    Manages the full agent loop: conversation history, tool execution, and LLM calls.

    Usage:
        agent = JobSearchAgent()
        response = agent.handle_message("Find me data analyst internships in Charlotte")
        print(response)
    """

    def __init__(self):
        # conversation history persists across turns so the LLM has context
        self.history = []
        # track the user's profile as it's revealed through conversation
        self.user_profile = {
            "skills": [],
            "location": "",
            "goal": "",
        }

    def handle_message(self, user_input):
        """
        Process one user message through the full agent loop.

        Args:
            user_input: what the user typed

        Returns:
            The agent's text response as a string
        """

        # add user message to history
        self.history.append({"role": "user", "content": user_input})

        # send to LLM with tool definitions
        response = chat(
            messages=self.history,
            system_prompt=AGENT_SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
        )

        # handle errors
        if response["raw"] is None:
            return response["content"]  # error message from groq_client

        # --- tool calling loop ---
        # the LLM might want to call multiple tools in sequence
        # (e.g., search first, then match), so we loop
        max_tool_calls = 5  # safety limit to prevent infinite loops
        tool_calls_made = 0

        while response["tool_call"] and tool_calls_made < max_tool_calls:
            tool_call = response["tool_call"]
            tool_name = tool_call["name"]
            tool_args = tool_call["arguments"]
            tool_call_id = tool_call["id"]

            print(f"  [Agent] Calling tool: {tool_name}({json.dumps(tool_args)})")

            # execute the actual tool
            tool_result = execute_tool(tool_name, tool_args)

            print(f"  [Agent] Tool returned {len(tool_result)} chars of data")

            # add the assistant's tool call to history
            # (the API needs to see the assistant message that requested the tool)
            self.history.append({
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": tool_call_id,
                        "type": "function",
                        "function": {
                            "name": tool_name,
                            "arguments": json.dumps(tool_args),
                        },
                    }
                ],
            })

            # send tool result back to the LLM
            response = send_tool_result(
                messages=self.history,
                tool_call_id=tool_call_id,
                tool_name=tool_name,
                result=tool_result,
                system_prompt=AGENT_SYSTEM_PROMPT,
                tools=TOOL_DEFINITIONS,
            )

            tool_calls_made += 1

        # we now have a final text response from the LLM
        assistant_message = response["content"] or "I'm not sure how to help with that. Could you rephrase?"

        # add assistant response to history
        self.history.append({"role": "assistant", "content": assistant_message})

        return assistant_message

    def reset(self):
        """Clear conversation history to start fresh."""
        self.history = []
        self.user_profile = {"skills": [], "location": "", "goal": ""}
        print("  [Agent] Conversation reset.")

    def get_history_length(self):
        """Check how many messages are in the conversation (useful for debugging)."""
        return len(self.history)
