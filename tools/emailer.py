# allows app to connect to email server and send messages
from itertools import count
import smtplib
# connect to env varialbe for security
import os
# gives correct formatting for email headers + body
from email.mime.text import MIMEText
# allows for different formats of email
from email.mime.multipart import MIMEMultipart
# load variable from .env file 
from dotenv import load_dotenv
# reads file and loads safely
load_dotenv()

SENDER_EMAIL = os.getenv("DIGEST_EMAIL")
SENDER_PASSWORD = os.getenv("DIGEST_PASSWORD")

# function to build and send email (internal)
def _send_email(to_email, subject, html_body):
    """
    PARAM: 
    to_email --> users email address
    subject --> email subject
    html_body --> all html
    """
    # allows different formsts of email
    msg = MIMEMultipart("alternative")
    # creates email as an object (meta data : describes content)
    msg["Subject"] = subject
    msg["From"] = SENDER_EMAIL
    msg["To"] = to_email
    #attach html to email
    msg.attach(MIMEText(html_body, "html"))

    # connects code to gmail and sends email
    """
    this: opens an encrypted connection to gmail server (SSL/server/port)
    --> logs into gmail account
    --> prepares emails to be sent

    --> context manager (close properly after sending)
    """
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        # login to email account
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        # send email --> puts it in a way SMTP underst
        server.sendmail(SENDER_EMAIL, to_email, msg.as_string())
    
def send_job_digest(to_email, jobs:list[dict], count = 5):
    """
    PARAMS:
to_email --> users email address
jobs --> list of job matches (dicts w keys: title, comp, location, url, match_score))
    """
    # sends top matches
    top_jobs = jobs[:count]
    # build empty string to add body  
    rows = ""
    # loops through job matches + numbers each (start at 1)
    for i, job in enumerate(top_jobs,1):
        # jobs.get() so no crashes if key isn't there
        
        match = job.get("match_score", "N/A")
        url = job.get("url", "#")
        # adds html styled rows to email table for each job"
        rows += f"""
        <tr>
          <td style="padding:12px 8px; border-bottom:1px solid #f0f0f0; font-size:14px;">
            <strong>{i}. {job.get('title', 'Unknown Role')}</strong><br>
            <span style="color:#666;">{job.get('company', '')} · {job.get('location', '')}</span>
          </td>
          <td style="padding:12px 8px; border-bottom:1px solid #f0f0f0; text-align:center;">
            <span style="color:#f59e0b; font-weight:600;">{match}%</span>
          </td>
          <td style="padding:12px 8px; border-bottom:1px solid #f0f0f0; text-align:center;">
            <a href="{url}" style="background:#1a1a2e; color:white; padding:6px 14px;
               border-radius:3px; text-decoration:none; font-size:12px;">Apply →</a>
          </td>
        </tr>
        """
    # full html doc as a string w metadata and styling
    html = f"""
    <html>
    <body style="font-family: sans-serif; background:#f9f9f9; padding:32px;">
      <div style="max-width:600px; margin:0 auto; background:white;
                  border-radius:8px; overflow:hidden; border:1px solid #e5e5e5;">
 
        <!-- Header -->
        <div style="background:#1a1a2e; padding:28px 32px;">
          <h1 style="color:white; margin:0; font-size:22px; letter-spacing:0.05em;">
            Entry<span style="color:#f59e0b;">Point</span>
          </h1>
          <p style="color:#9490a0; margin:6px 0 0; font-size:13px;">
            Your weekly job digest
          </p>
        </div>
 
        <!-- Body -->
        <div style="padding:28px 32px;">
          <p style="color:#333; font-size:14px; line-height:1.6;">
            Here are your top {len(top_jobs)} job matches this week, scored against your resume.
            Click any listing to apply directly.
          </p>
 
          <table style="width:100%; border-collapse:collapse; margin-top:16px;">
            <thead>
              <tr style="background:#f9f9f9;">
                <th style="padding:10px 8px; text-align:left; font-size:11px;
                           text-transform:uppercase; letter-spacing:0.1em; color:#999;">Role</th>
                <th style="padding:10px 8px; text-align:center; font-size:11px;
                           text-transform:uppercase; letter-spacing:0.1em; color:#999;">Match</th>
                <th style="padding:10px 8px; text-align:center; font-size:11px;
                           text-transform:uppercase; letter-spacing:0.1em; color:#999;">Link</th>
              </tr>
            </thead>
            <tbody>
              {rows}
            </tbody>
          </table>
        </div>
 
        <!-- Footer -->
        <div style="padding:20px 32px; border-top:1px solid #f0f0f0; background:#fafafa;">
          <p style="color:#aaa; font-size:11px; margin:0;">
            You're receiving this because you set up a weekly digest on EntryPoint.
            Built by Tessya · Road to Hire AI Accelerator 2026
          </p>
        </div>
 
      </div>
    </body>
    </html>
    """
    # send email using internal function
    _send(to_email, "Your EntryPoint Job Digest", html)
    # tracks/ confirms email was sent in terminal
    print(f"[emailer] Digest sent to {to_email} ({len(top_jobs)} jobs)")







