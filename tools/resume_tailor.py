# access groq in file and create function to call AI
from models.groq import chat
# take the resume input and take out list of skills
def extract_skills(resume):
    # prompt the AI
    messages = [
        {"role": "user", 
            "content": f"""Read this resume and extract all technical and soft skills.
Return them as a simple comma separated list, nothing else. No explanation.

Resume:
{resume}"""
    }
    ]
    # call the AI
    response = chat(messages=messages, temperature=0.1)
    # return the response
    skills_text = response["content"] or ""
    # convert text to list and strip
    skills_list = [skill.strip() for skill in skills_text.split(",") if skill.strip()]
    return skills_list

# function to tailor the resume based on job description
def tailor_resume(resume, job_title, job_description):
    # prompt the AI
    messages = [
        {"role": "user", 
        "content": f"""You are a professional resume coach. Tailor the resume below 
to better match the job description. Keep the same structure and only truthful content, 
but reword bullet points to align with the job's language and keywords.
Job Title: {job_title}
Job Description: {job_description}
Resume: {resume}
Return the tailored resume, nothing else. Do not add any explanations or comments."""
        }
    ]
    # call the AI again
    response = chat(messages=messages, temperature=0.1)
    return response["content"] or resume
