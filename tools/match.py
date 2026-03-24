"""
tools/match.py
Scores job listings against user skills using TF-IDF similarity.
Based on your original match_jobs.py (with the cosine_similarity typo fixed).
"""

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def match_jobs(student_skills, df):
    """
    Score each job in the DataFrame against the student's skills.

    Args:
        student_skills: list of skill strings, e.g. ["python", "sql", "excel"]
        df:             DataFrame with a "description" column

    Returns:
        DataFrame sorted by match_score (highest first), with match_score as a percentage
    """
    # combine skills into a single string for vectorization
    student_profile = " ".join(student_skills)

    # gather job descriptions
    job_descriptions = df["description"].fillna("").tolist()

    # combine into one corpus: student profile first, then all job descriptions
    corpus = [student_profile] + job_descriptions

    # vectorize with TF-IDF (stop_words removes common words like "the", "and")
    vectorizer = TfidfVectorizer(stop_words="english")
    matrix = vectorizer.fit_transform(corpus)

    # cosine similarity between student vector (row 0) and all job vectors (rows 1+)
    scores = cosine_similarity(matrix[0:1], matrix[1:]).flatten()

    # add scores to dataframe
    df = df.copy()
    df["match_score"] = scores
    df = df.sort_values("match_score", ascending=False)
    df["match_score"] = (df["match_score"] * 100).round(1)

    return df