"""
app.py
Entry point for the job search agent.
Run this file to start a conversation with the agent in your terminal.

Usage:
    python app.py
"""

from agent.agent_loop import JobSearchAgent


def main():
    print("=" * 60)
    print("  AI Job Search Agent")
    print("  For students & early-career professionals")
    print("=" * 60)
    print()
    print("  Tell me about yourself — your skills, what kind of")
    print("  roles you're looking for, and where you want to work.")
    print()
    print("  Type 'quit' to exit, 'reset' to start over.")
    print("=" * 60)
    print()

    agent = JobSearchAgent()

    while True:
        try:
            user_input = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\nGoodbye! Good luck with your job search!")
            break

        # handle special commands
        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            print("\nGoodbye! Good luck with your job search!")
            break
        if user_input.lower() == "reset":
            agent.reset()
            print("\nStarting fresh. What are you looking for?\n")
            continue

        # send to agent and print response
        print()
        response = agent.handle_message(user_input)
        print(f"Agent: {response}")
        print()


if __name__ == "__main__":
    main()