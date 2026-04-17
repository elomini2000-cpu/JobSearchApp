# flask application --> import libraries and modules
import os
import json
# create app, incoming data, response in JSON, loads html files
from flask import Flask, request, jsonify, render_template
# protects files
from werkzeug.utils import secure_filename
# import the AI agent
from agent.agent_loop import JobSearchAgent
# import tools for email and scheduling
from tools.emailer import send_job_digest
from tools.scheduler import start_scheduler, set_digest_schedule
# for making pdfs for job digests
from flask import send_file
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
import io
import re


# create the main app object
app = Flask(__name__)
# create an instance
agent = JobSearchAgent()
# acceptable resume formats
ALLOWED_EXTENSIONS = {"txt", "pdf"}
# checks for extension --> splits filename from right --> conv to lower case
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

# read file and take out plain text only
def extract_text_from_file(file):
    # makes sure the file is safe
    filename = secure_filename(file.filename)
    # gets the file extension
    ext = filename.rsplit(".", 1)[1].lower()
    # converts bytes to string
    if ext == "txt":
        return file.read().decode("utf-8")
    # grabs pdf handler if necessary --> opens --> store content
    elif ext == "pdf":
        import PyPDF2
        reader = PyPDF2.PdfReader(file)
        text = ""
        # loops through each page --> add text to string
        for page in reader.pages:
            text += page.extract_text() or ""
        # full resume text
        return text
    return ""
# uploads html when on homepage
@app.route("/")
def index():
    return render_template("index.html")

# handles chat messages and accepts only POST requests
@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_message = data.get("message", "").strip()

    if not user_message:
        return jsonify({"error": "No message provided"}), 400
    
    response = agent.handle_message(user_message)
    return jsonify({"response": response})

# handles resume uploads
@app.route("/upload", methods=["POST"])
def upload_resume():
    if "resume" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    
    file = request.files["resume"]
    # returns 404 errors
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400
    
    if not allowed_file(file.filename):
        return jsonify({"error" : "Only .txt and .pdf files are allowed"}), 400

    try:
        resume_text = extract_text_from_file(file)
        if not resume_text.strip():
            return jsonify({"error": "Could not extract text from the file"}), 400
        
        """
        Send resume to agent
        """
        # transate resume to a message (readable format) --> send to agent
        message = f"Here is my resume:\n\n{resume_text}"
        # sends message to agent
        response = agent.handle_message(message)
        # return respose to frontend
        return jsonify({"response" : response,
                        "resume_received" : True
                        })
    # error codes
    except Exception as e:
        return jsonify({"error" : f"Upload error: {str(e)}"}), 500
import re

def parse_resume_info(text):
    """
    Extracts name, email, phone, and skills from raw resume text.
    Uses simple pattern matching — works for most plain text resumes.
    """
    info = {"name": "", "email": "", "phone": "", "skills": []}

    # Email
    email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', text)
    if email_match:
        info["email"] = email_match.group()

    # Phone — matches formats like 704-555-0000, (704) 555-0000, 7045550000
    phone_match = re.search(r'(\(?\d{3}\)?[\s\-\.]?\d{3}[\s\-\.]?\d{4})', text)
    if phone_match:
        info["phone"] = phone_match.group()

    # Name — assumes it's on the first non-empty line of the resume
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if lines:
        first = lines[0]
        # Only use it if it looks like a name (no @, no digits, short)
        if len(first) < 50 and "@" not in first and not any(c.isdigit() for c in first):
            info["name"] = first

    # Skills — scan for known keywords
    SKILL_KEYWORDS = [
        "python", "sql", "excel", "tableau", "power bi", "r", "java",
        "javascript", "html", "css", "flask", "pandas", "numpy",
        "scikit-learn", "machine learning", "data analysis", "git",
        "aws", "azure", "communication", "leadership", "project management",
        "statistics", "economics", "customer service", "sales"
    ]
    text_lower = text.lower()
    info["skills"] = [s for s in SKILL_KEYWORDS if s in text_lower]

    return info
    
@app.route("/reset", methods=["POST"])
def reset():
    agent.reset()
    return jsonify({"message" : "Conversation has reset"})

@app.route("/digest", methods=["POST"])
def digest():
    data = request.get_json()
    email = data.get("email", "").strip()
    day = data.get("day", "monday")
    time = data.get("time", "09:00")
    count = int(data.get("count", 5))

    if not email:
        return jsonify({"error": "Email is required"}), 400 
    
    def digest_job(email, count):
        try:
            result = agent.handle_message(
                f"Find the top {count} job matches based on the student's resume."
                f"Return as a JSON list with keys: title, company, location, url, match_score."
            )
            match = re.search(r"\[.*\]", result, re.DOTALL)
            jobs = __import__("json").loads(match.group(0)) if match else []
            if jobs:
                send_job_digest(email, jobs, count)
        except Exception as e:
            print(f"[digest_job] Error:{e}")

    set_digest_schedule(email, day, time, count, digest_job)
    return jsonify({"message": f"Digest scheduled every {day} at {time} ({count} jobs)"})

# downloads apply sheet as a pdf
@app.route("/download-apply-sheet", methods=["POST"])
def download_apply_sheet():
    """
    Expects JSON:
    {
      "jobs": [
        {
          "title": "Data Analyst",
          "company": "Bank of America",
          "location": "Charlotte, NC",
          "url": "https://...",
          "match_score": 88.0,
          "required_skills": ["Python", "SQL"],
          "description": "..."
        }
      ],
      "resume_info": {
        "name": "Tessya Segre-Lewis",
        "email": "tessya@email.com",
        "phone": "704-555-0000",
        "skills": ["Python", "Excel", "SQL", "pandas"]
      }
    }
    """
    data        = request.get_json()
    jobs        = data.get("jobs", [])
    resume_info = data.get("resume_info", {})

    if not jobs:
        return jsonify({"error": "No jobs provided"}), 400

    # Student info
    student_name   = resume_info.get("name", "Student")
    student_email  = resume_info.get("email", "")
    student_phone  = resume_info.get("phone", "")
    student_skills = [s.lower() for s in resume_info.get("skills", [])]

    # Colors
    CHARCOAL = colors.HexColor("#1a1a2e")
    GOLD     = colors.HexColor("#f59e0b")
    GREY     = colors.HexColor("#6b6b8a")
    LIGHT    = colors.HexColor("#f5f5f5")
    GREEN_BG = colors.HexColor("#d1fae5")
    GREEN_FG = colors.HexColor("#065f46")
    AMBER_BG = colors.HexColor("#fef3c7")
    AMBER_FG = colors.HexColor("#92400e")
    RULE     = colors.HexColor("#e5e7eb")
    LINK     = colors.HexColor("#2563eb")

    W, H = letter
    buffer = io.BytesIO()
    c = pdf_canvas.Canvas(buffer, pagesize=letter)

    COMMON_SKILLS = [
        "python", "sql", "excel", "tableau", "power bi", "r", "java",
        "javascript", "flask", "pandas", "numpy", "scikit-learn",
        "machine learning", "data analysis", "communication", "leadership",
        "project management", "aws", "azure", "git", "html", "css"
    ]

    def section_label(label, x, y):
        c.setFillColor(GREY)
        c.setFont("Helvetica-Bold", 8)
        c.drawString(x, y, label)
        label_w = c.stringWidth(label, "Helvetica-Bold", 8)
        c.setStrokeColor(RULE)
        c.setLineWidth(0.4)
        c.line(x + label_w + 8, y + 3, W - 40, y + 3)

    def draw_page(job, idx, total):
        # Header bar
        c.setFillColor(CHARCOAL)
        c.rect(0, H - 72, W, 72, fill=1, stroke=0)

        # Logo
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 16)
        c.drawString(40, H - 30, "Entry")
        c.setFillColor(GOLD)
        c.drawString(91, H - 30, "Point")

        c.setFillColor(colors.white)
        c.setFont("Helvetica", 8)
        c.drawString(40, H - 44, "APPLICATION SHEET")

        # Student info — right aligned in header
        c.setFont("Helvetica-Bold", 10)
        c.drawRightString(W - 40, H - 26, student_name)
        c.setFont("Helvetica", 9)
        contact = "  |  ".join(filter(None, [student_email, student_phone]))
        c.drawRightString(W - 40, H - 40, contact)

        # Job counter
        c.setFillColor(GOLD)
        c.setFont("Helvetica-Bold", 9)
        c.drawRightString(W - 40, H - 56, f"Job {idx} of {total}")

        # Gold rule below header
        c.setStrokeColor(GOLD)
        c.setLineWidth(1.5)
        c.line(40, H - 82, W - 40, H - 82)

        # Job title + meta
        y = H - 108
        c.setFillColor(CHARCOAL)
        c.setFont("Helvetica-Bold", 20)
        c.drawString(40, y, job.get("title", "Unknown Role"))

        y -= 22
        c.setFont("Helvetica", 11)
        c.setFillColor(GREY)
        meta = "  ·  ".join(filter(None, [job.get("company", ""), job.get("location", "")]))
        c.drawString(40, y, meta)

        # Match score badge
        score = job.get("match_score", 0)
        badge_text = f"{score}% Match"
        badge_w = c.stringWidth(badge_text, "Helvetica-Bold", 10) + 20
        c.setFillColor(GOLD)
        c.roundRect(W - 40 - badge_w, y - 4, badge_w, 20, 4, fill=1, stroke=0)
        c.setFillColor(CHARCOAL)
        c.setFont("Helvetica-Bold", 10)
        c.drawCentredString(W - 40 - badge_w / 2, y + 3, badge_text)

        # Application link
        y -= 38
        section_label("APPLICATION LINK", 40, y)
        y -= 16
        url = job.get("url", "")
        display = url if len(url) < 85 else url[:82] + "..."
        c.setFillColor(LINK)
        c.setFont("Helvetica", 10)
        c.drawString(40, y, display if url else "No link provided")
        if url:
            link_w = c.stringWidth(display, "Helvetica", 10)
            c.linkURL(url, (40, y - 2, 40 + link_w, y + 10))

        # Skills match
        y -= 34
        section_label("SKILLS MATCH", 40, y)
        y -= 8

        required = [s.lower() for s in job.get("required_skills", [])]
        if not required and job.get("description"):
            desc = job["description"].lower()
            required = [s for s in COMMON_SKILLS if s in desc]

        if required:
            have    = [s.title() for s in required if s in student_skills]
            missing = [s.title() for s in required if s not in student_skills]

            # You have row
            y -= 18
            c.setFillColor(GREEN_BG)
            c.roundRect(40, y - 5, W - 80, 20, 3, fill=1, stroke=0)
            c.setFillColor(GREEN_FG)
            c.setFont("Helvetica-Bold", 9)
            c.drawString(48, y + 2, "You have:")
            c.setFont("Helvetica", 9)
            c.drawString(120, y + 2, ",  ".join(have) if have else "None matched")

            # Address row
            y -= 26
            c.setFillColor(AMBER_BG)
            c.roundRect(40, y - 5, W - 80, 20, 3, fill=1, stroke=0)
            c.setFillColor(AMBER_FG)
            c.setFont("Helvetica-Bold", 9)
            c.drawString(48, y + 2, "Address:")
            c.setFont("Helvetica", 9)
            c.drawString(120, y + 2, ",  ".join(missing) if missing else "Great match — nothing missing!")
        else:
            y -= 18
            c.setFillColor(GREY)
            c.setFont("Helvetica", 10)
            c.drawString(40, y, "No specific skills data available for this role.")

        # Notes section
        y -= 42
        section_label("NOTES & FOLLOW-UP", 40, y)
        y -= 8

        c.setStrokeColor(RULE)
        c.setLineWidth(0.5)
        for _ in range(7):
            y -= 24
            c.line(40, y, W - 40, y)

        # Footer
        c.setFillColor(LIGHT)
        c.rect(0, 0, W, 28, fill=1, stroke=0)
        c.setFillColor(GREY)
        c.setFont("Helvetica", 8)
        c.drawString(40, 10, "Generated by EntryPoint  ·  Road to Hire AI Accelerator 2026")
        c.drawRightString(W - 40, 10, f"Page {idx} of {total}")

    # All pages
    total = len(jobs)
    for i, job in enumerate(jobs, 1):
        draw_page(job, i, total)
        if i < total:
            c.showPage()

    c.save()
    buffer.seek(0)

    return send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="entrypoint_application_sheet.pdf"
    )

if __name__ == "__main__":
    print("\n" + "="*50)
    print(" AI Job Search Agent - Web Interface")
    print("Open http://localhost:5000 in your browser")
    print("="*50 + "\n")
    start_scheduler()
    app.run(debug=True, port=5000)



               


