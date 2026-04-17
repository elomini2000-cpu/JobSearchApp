"""
this is the logic behind the agent's 'decision making'
"""
# translates python to use APIs
import json
# imports from qroq to communicate with LLM
from models.groq import chat, send_tool_result
# gets prompt
from agent.prompts import AGENT_SYSTEM_PROMPT
# shows the tools the agent can use and how to run them
from agent.tools_registry import TOOL_DEFINITIONS, execute_tool


class JobSearchAgent:
    """
    the blueprint for the agent --> data, functions, and behavior
    --> ex: create agent, send it a message, print response:
        agent = JobSearchAgent()
        response = agent.handle_message("Find me data analyst internships in Charlotte")
        print(response)
    """
    # initial set up for the agent / runs automaticaly when called
    def __init__(self):
        # allows agent to have 'memory' of previous inputs
        self.history = []
        # will keep track of relevant user info
        self.user_profile = {
            "skills": [],
            "location": "",
            "goal": "",
        }

    def handle_message(self, user_input):
        """
        function that processes each user message
    
            user_input: what the user typed
        
            then returns the agent's text response as a string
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
            # error message from groq_client
            return response["content"] 

        # ---> tool calling loop <---
        # the LLM might want to call multiple tools in sequence
        # safety limit to prevent infinite loops
        max_tool_calls = 5  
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
