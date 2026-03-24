"""
tools_registry.py
Defines what tools the agent can use and connects them to real Python functions.

Two things live here:
1. TOOL_DEFINITIONS — JSON schemas that tell the LLM what tools exist and what arguments they take
2. execute_tool() — a dispatcher that actually runs the right function when the LLM asks for it
"""

import json
import pandas as pd

# import your existing tool functions
from tools.search import fetch_jobs
from tools.filter import filter_jobs, remove_links
from tools.match import match_jobs


# --- tool definitions for the LLM (Groq function calling format) ---

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_jobs",
            "description": "Search for job listings by keyword and location. Returns a list of jobs with titles, companies, descriptions, and URLs.",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "Job title or skill to search for, e.g. 'data analyst intern' or 'python developer'",
                    },
                    "location": {
                        "type": "string",
                        "description": "City, state, or 'United States' for nationwide search",
                    },
                    "results": {
                        "type": "integer",
                        "description": "Number of results to fetch (default 20, max 50)",
                    },
                },
                "required": ["keyword"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "match_and_rank",
            "description": "Score and rank the most recently fetched job listings against a list of user skills. Uses TF-IDF similarity to find the best matches. Must call search_jobs first.",
            "parameters": {
                "type": "object",
                "properties": {
                    "skills": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of user skills, e.g. ['python', 'sql', 'data analysis', 'excel']",
                    },
                },
                "required": ["skills"],
            },
        },
    },
]


# --- shared state ---
# stores the most recent job search results so match_and_rank can access them
# this avoids passing huge dataframes through the LLM
_last_search_results = None


def execute_tool(tool_name, arguments):
    """
    Run the actual Python function for a given tool call.

    Args:
        tool_name:  which tool the LLM wants to call (matches "name" in TOOL_DEFINITIONS)
        arguments:  dict of arguments the LLM provided

    Returns:
        A string with the tool's results, formatted for the LLM to read
    """
    global _last_search_results

    if tool_name == "search_jobs":
        return _execute_search(arguments)
    elif tool_name == "match_and_rank":
        return _execute_match(arguments)
    else:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})


def _execute_search(arguments):
    """Run a job search and store results for later matching."""
    global _last_search_results

    keyword = arguments.get("keyword", "")
    location = arguments.get("location", "United States")
    results_count = arguments.get("results", 20)

    # clamp results to a reasonable range
    results_count = max(5, min(50, results_count))

    try:
        # fetch raw jobs from Adzuna
        raw_jobs = fetch_jobs(keyword, location, results_count)

        if not raw_jobs:
            _last_search_results = None
            return json.dumps({
                "success": False,
                "message": f"No jobs found for '{keyword}' in {location}. Try broader search terms.",
                "jobs": [],
            })

        # normalize the raw API response into a clean list of dicts
        cleaned_jobs = []
        for job in raw_jobs:
            cleaned_jobs.append({
                "title": job.get("title", "Unknown Title"),
                "company": job.get("company", {}).get("display_name", "Unknown Company"),
                "description": job.get("description", ""),
                "location": job.get("location", {}).get("display_name", "Unknown"),
                "redirect_url": job.get("redirect_url", ""),
                "salary_min": job.get("salary_min"),
                "salary_max": job.get("salary_max"),
                "created": job.get("created", ""),
            })

        # filter duplicates
        df = filter_jobs(cleaned_jobs)
        _last_search_results = df

        # build a summary for the LLM (don't send full descriptions — too many tokens)
        summary = []
        for _, row in df.iterrows():
            job_summary = {
                "title": row["title"],
                "company": row["company"],
                "location": row.get("location", ""),
                "description_preview": row.get("description", "")[:200] + "...",
            }
            if row.get("salary_min"):
                job_summary["salary_range"] = f"${row['salary_min']:,.0f} - ${row['salary_max']:,.0f}"
            summary.append(job_summary)

        return json.dumps({
            "success": True,
            "message": f"Found {len(df)} jobs for '{keyword}' in {location}",
            "jobs": summary,
        })

    except Exception as e:
        return json.dumps({"success": False, "message": f"Search error: {str(e)}", "jobs": []})


def _execute_match(arguments):
    """Score jobs against user skills using TF-IDF."""
    global _last_search_results

    skills = arguments.get("skills", [])

    if not skills:
        return json.dumps({"success": False, "message": "No skills provided. Ask the user for their skills."})

    if _last_search_results is None or _last_search_results.empty:
        return json.dumps({
            "success": False,
            "message": "No job listings to match against. Call search_jobs first.",
        })

    try:
        # run TF-IDF matching
        ranked_df = match_jobs(skills, _last_search_results.copy())

        # build ranked results for the LLM
        ranked_results = []
        for _, row in ranked_df.head(10).iterrows():
            result = {
                "rank": len(ranked_results) + 1,
                "title": row["title"],
                "company": row["company"],
                "match_score": f"{row['match_score']}%",
                "location": row.get("location", ""),
                "description_preview": row.get("description", "")[:300] + "...",
                "apply_url": row.get("redirect_url", ""),
            }
            if row.get("salary_min"):
                result["salary_range"] = f"${row['salary_min']:,.0f} - ${row['salary_max']:,.0f}"
            ranked_results.append(result)

        return json.dumps({
            "success": True,
            "message": f"Ranked {len(ranked_df)} jobs. Showing top {len(ranked_results)}.",
            "ranked_jobs": ranked_results,
        })

    except Exception as e:
        return json.dumps({"success": False, "message": f"Matching error: {str(e)}"}) 