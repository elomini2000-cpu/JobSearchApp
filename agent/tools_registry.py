"""
tools_registry.py
Defines what tools the agent can use and connects them to real Python functions.

Two things live here:
1. TOOL_DEFINITIONS — JSON schemas that tell the LLM what tools exist and what arguments they take
2. execute_tool() — a dispatcher that actually runs the right function when the LLM asks for it
"""

import json
import pandas as pd
# import the existing tool functions
from tools.search import fetch_jobs
from tools.filter import filter_jobs, remove_links
from tools.match import match_jobs
# add the resume tailor tool
from tools.resume_tailor import extract_skills, tailor_resume

# <--- tool definitions for the LLM (Groq function calling format) --->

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
                        "description": "The full text content of the user's resume",
                    },
                },
                "required": ["skills"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "extract_skills",
            "description": "Extract a list of skills from the user's resume text. This can be used to get skills for matching if the user doesn't provide them directly.",
            "parameters": {
                "type": "object",
                "properties": {
                    "resume_text": {
                        "type": "string",
                        "description": "The full text of the user's resume",
                    },
                },
                "required": ["resume_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "tailor_resume",
            "description": "Rewrite the user's resume to better match a specific job posting. Call this after match_and_rank to tailor the resume to each top matched job.",
            "parameters": {
                "type": "object",
                "properties": {
                    "resume_text": {
                        "type": "string",
                        "description": "The full text of the user's resume",
                    },
                    "job_title": {
                        "type": "string",
                        "description": "The title of the job to being applies to"
                },
                "job_description": {
                    "type": "string",
                    "description": "The full description of the job"
                },
                },
                "required": ["resume_text", "job_title", "job_description"],
            },
        },
    }
]



# stores the most recent job search results so match_and_rank can access them
_last_search_results = None
# allows agent to remember the resume during entire conversation
_last_resume_text = None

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
    elif tool_name == "extract_skills":
        return _execute_extract_skills(arguments)
    elif tool_name == "tailor_resume":
        return _execute_tailor_resume(arguments)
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

        # put the raw response into a  list of dicts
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

        # build a summary for AI (don't send full descriptions — too many tokens)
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

# extract skills from resume
def _execute_extract_skills(arguments):
    resume_text = arguments.get("resume_text", "")
    # what to do if field is empty
    if not resume_text:
        return json.dumps({
            "success": False,
            "message": "No resume text provided."
            })

    try:
        skills = extract_skills(resume_text)
        return json.dumps({
            "success": True, 
            "skills": skills
            })
    except Exception as e:
        return json.dumps({
            "success": False, 
            "message": f"Skill extraction error: {str(e)}"
            })

# tailor resume using groq
def _execute_tailor_resume(arguments):

    resume_text = arguments.get("resume_text", "")
    job_title = arguments.get("job_title", "")
    job_description = arguments.get("job_description", "")
    # what to do if field is empty
    if not resume_text or not job_description:
        return json.dumps({
            "success": False, 
            "message": "resume_text and job_description are required."
            })

    try:
        tailored = tailor_resume(resume_text, job_title, job_description)
        return json.dumps({
            "success": True, 
            "tailored_resume": tailored
            })
    except Exception as e:
        return json.dumps({
            "success": False, 
            "message": f"Resume tailoring error: {str(e)}"
            })

