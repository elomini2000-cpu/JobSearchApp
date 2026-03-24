"""
tools/filter.py
Cleans and deduplicates job listings.
Based on your original filter_jobs.py.
"""

import pandas as pd
import requests


def filter_jobs(jobs_list):
    """
    Take a list of job dicts and return a deduplicated, cleaned DataFrame.
    """
    df = pd.DataFrame(jobs_list)

    # remove identical jobs
    df = df.drop_duplicates(subset=["title", "company"])

    # clean up whitespace
    df["title"] = df["title"].str.strip()
    df["company"] = df["company"].str.strip()

    print(f"  [Filter] After filtering: {len(df)} jobs remaining")
    return df


def check_links(url, timeout=5):
    """Check if a URL is reachable."""
    try:
        response = requests.head(url, timeout=timeout, allow_redirects=True)
        return response.status_code < 400
    except Exception:
        return False


def remove_links(df):
    """Remove rows with dead links. Note: this is slow for many URLs."""
    df = df.copy()
    df["link_active"] = df["redirect_url"].apply(check_links)
    df = df[df["link_active"] == True]
    df = df.drop(columns=["link_active"])
    return df