"""
tools/search.py
Fetches job listings from the Adzuna API.
Based on your original access_jobs.py.
"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()


def fetch_jobs(keyword, location="United States", results=20):
    """
    Fetch job listings from Adzuna.

    Args:
        keyword:  job title or skill to search for
        location: city, state, or country
        results:  number of listings to return (max 50)

    Returns:
        List of job dicts from the API, or empty list on failure
    """
    url = "https://api.adzuna.com/v1/api/jobs/us/search/1"

    params = {
        "app_id": os.getenv("ADZUNA_APP_ID"),
        "app_key": os.getenv("ADZUNA_APP_KEY"),
        "what": keyword,
        "where": location,
        "results_per_page": results,
        "content-type": "application/json",
    }

    try:
        response = requests.get(url, params=params, timeout=10)

        if response.status_code == 200:
            jobs = response.json().get("results", [])
            print(f"  [Search] Found {len(jobs)} jobs for '{keyword}' in {location}")
            return jobs
        else:
            print(f"  [Search] API error: {response.status_code}")
            return []

    except requests.RequestException as e:
        print(f"  [Search] Request failed: {e}")
        return []
