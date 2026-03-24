"""
test_agent.py
Run this to verify each piece of your project works before using the full agent.
Tests go in order — if step 1 fails, fix it before moving to step 2.

Usage:
    python test_agent.py
"""

import sys
import json

# track results
passed = 0
failed = 0
total_tests = 6


def report(step, name, success, detail=""):
    """Print a test result."""
    global passed, failed
    icon = "PASS" if success else "FAIL"
    if success:
        passed += 1
    else:
        failed += 1
    print(f"  [{icon}] Step {step}: {name}")
    if detail:
        print(f"         {detail}")
    print()


# ============================================================
# STEP 1: Can Python find all your files?
# ============================================================
print("=" * 60)
print("  Step 1: Checking imports")
print("=" * 60)
print()

try:
    from tools.search import fetch_jobs
    from tools.filter import filter_jobs, remove_links
    from tools.match import match_jobs
    from models.groq import chat, send_tool_result
    from agent.prompts import AGENT_SYSTEM_PROMPT
    from agent.tools_registry import TOOL_DEFINITIONS, execute_tool
    from agent.agent_loop import JobSearchAgent
    report(1, "All imports", True, "Every file was found and loaded")
except ImportError as e:
    report(1, "All imports", False, f"Missing file or package: {e}")
    print("  FIX: Make sure your folder structure looks like this:")
    print("       job_agent/")
    print("       ├── app.py")
    print("       ├── .env")
    print("       ├── agent/")
    print("       │   ├── __init__.py  (empty file)")
    print("       │   ├── agent_loop.py")
    print("       │   ├── prompts.py")
    print("       │   └── tools_registry.py")
    print("       ├── models/")
    print("       │   ├── __init__.py  (empty file)")
    print("       │   └── groq.py")
    print("       └── tools/")
    print("           ├── __init__.py  (empty file)")
    print("           ├── search.py")
    print("           ├── filter.py")
    print("           └── match.py")
    print()
    print("  Also run: pip install -r requirements.txt")
    print()
    print("  Stopping here — fix this before continuing.")
    sys.exit(1)


# ============================================================
# STEP 2: Are your API keys loaded?
# ============================================================
print("=" * 60)
print("  Step 2: Checking API keys (.env)")
print("=" * 60)
print()

import os
from dotenv import load_dotenv
load_dotenv()

adzuna_id = os.getenv("ADZUNA_APP_ID")
adzuna_key = os.getenv("ADZUNA_APP_KEY")
groq_key = os.getenv("GROQ_API_KEY")

keys_ok = True
if not adzuna_id:
    print("  MISSING: ADZUNA_APP_ID not found in .env")
    keys_ok = False
if not adzuna_key:
    print("  MISSING: ADZUNA_APP_KEY not found in .env")
    keys_ok = False
if not groq_key:
    print("  MISSING: GROQ_API_KEY not found in .env")
    keys_ok = False

if keys_ok:
    # show just the first few characters so you can verify they're right
    report(2, "API keys loaded", True,
           f"Adzuna ID: {adzuna_id[:4]}..., Groq key: {groq_key[:4]}...")
else:
    report(2, "API keys loaded", False, "Check your .env file")
    print("  FIX: Your .env file should look like this:")
    print('       ADZUNA_APP_ID=your_id_here')
    print('       ADZUNA_APP_KEY=your_key_here')
    print('       GROQ_API_KEY=your_key_here')
    print()
    print("  Stopping here — fix this before continuing.")
    sys.exit(1)


# ============================================================
# STEP 3: Can you fetch jobs from Adzuna?
# ============================================================
print("=" * 60)
print("  Step 3: Testing Adzuna API (search.py)")
print("=" * 60)
print()

try:
    raw_jobs = fetch_jobs("software intern", "United States", 5)
    if raw_jobs and len(raw_jobs) > 0:
        sample = raw_jobs[0]
        title = sample.get("title", "???")
        company = sample.get("company", {}).get("display_name", "???")
        report(3, "Adzuna API", True, f"Got {len(raw_jobs)} jobs. First: '{title}' at {company}")
    else:
        report(3, "Adzuna API", False, "API returned 0 results — check your Adzuna keys")
        print("  FIX: Verify your Adzuna keys at https://developer.adzuna.com/")
        print("       Make sure your account is active and has API access.")
except Exception as e:
    report(3, "Adzuna API", False, f"Error: {e}")
    print("  FIX: Check your internet connection and Adzuna API credentials.")


# ============================================================
# STEP 4: Does filtering work?
# ============================================================
print("=" * 60)
print("  Step 4: Testing filter + match (filter.py, match.py)")
print("=" * 60)
print()

try:
    if raw_jobs and len(raw_jobs) > 0:
        # normalize jobs the same way tools_registry does
        cleaned = []
        for job in raw_jobs:
            cleaned.append({
                "title": job.get("title", "Unknown"),
                "company": job.get("company", {}).get("display_name", "Unknown"),
                "description": job.get("description", ""),
                "location": job.get("location", {}).get("display_name", "Unknown"),
                "redirect_url": job.get("redirect_url", ""),
            })

        df = filter_jobs(cleaned)
        df = match_jobs(["python", "sql", "data analysis"], df)

        top = df.iloc[0]
        report(4, "Filter + match", True,
               f"Top match: {top['match_score']}% — '{top['title']}' at {top['company']}")
    else:
        report(4, "Filter + match", False, "Skipped — no jobs from step 3 to test with")
except Exception as e:
    report(4, "Filter + match", False, f"Error: {e}")
    print(f"  FIX: Check the error above. Common issues:")
    print(f"       - 'cosine_similariy' typo → should be 'cosine_similarity'")
    print(f"       - Missing colon on 'if __name__ == \"__main__\"' line")


# ============================================================
# STEP 5: Can you talk to Groq?
# ============================================================
print("=" * 60)
print("  Step 5: Testing Groq API (groq_client.py)")
print("=" * 60)
print()

try:
    response = chat(
        messages=[{"role": "user", "content": "Reply with only the word 'hello'."}],
        system_prompt="You are a test assistant. Follow instructions exactly.",
    )
    if response["raw"] is not None and response["content"]:
        report(5, "Groq API", True, f"Model responded: '{response['content'][:60]}'")
    else:
        report(5, "Groq API", False, f"No response. Error: {response['content']}")
        print("  FIX: Verify your Groq key at https://console.groq.com/keys")
except Exception as e:
    report(5, "Groq API", False, f"Error: {e}")
    print("  FIX: Make sure 'groq' is installed (pip install groq)")
    print("       and your GROQ_API_KEY is valid.")


# ============================================================
# STEP 6: Does tool calling work?
# ============================================================
print("=" * 60)
print("  Step 6: Testing tool calling (full agent flow)")
print("=" * 60)
print()

try:
    response = chat(
        messages=[{"role": "user", "content": "Search for data analyst jobs in Charlotte"}],
        system_prompt=AGENT_SYSTEM_PROMPT,
        tools=TOOL_DEFINITIONS,
    )
    if response["tool_call"]:
        tc = response["tool_call"]
        report(6, "Tool calling", True,
               f"LLM wants to call: {tc['name']}({json.dumps(tc['arguments'])})")
    elif response["content"]:
        report(6, "Tool calling", False,
               f"LLM replied with text instead of a tool call: '{response['content'][:80]}'")
        print("  NOTE: This sometimes happens — the model might ask a clarifying question")
        print("        instead of calling a tool. Try running the test again.")
    else:
        report(6, "Tool calling", False, "No response at all")
except Exception as e:
    report(6, "Tool calling", False, f"Error: {e}")


# ============================================================
# SUMMARY
# ============================================================
print("=" * 60)
print(f"  Results: {passed}/{passed + failed} tests passed")
print("=" * 60)
print()

if failed == 0:
    print("  Everything works! You're ready to run:")
    print("      python app.py")
    print()
    print("  Try saying: 'I know Python and SQL, find me data analyst")
    print("  internships in Charlotte'")
else:
    print(f"  {failed} test(s) failed. Fix the issues above and run this again.")
    print("  Work through them in order — later steps depend on earlier ones.")
print()