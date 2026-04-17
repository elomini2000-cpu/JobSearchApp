# allows code to run in background (won't block flask)
import threading
# 'run every ____ at ____'
import schedule
# sleep()
import time
# gets current time + conv strings <--> dates
from datetime import datetime

# creates dict to store active scheduled job digest
# (keys are email(str) of WHO, values are another dict w schedule details)
_active_schedules: dict[str, dict] = {}
# stores background
_scheduler_thread = None
# prevents inf loops
_running = False

# runs scheduler in background thread every 60 sec (so it doesn't block flask)
def _run_scheduler():
    global _running
    _running = True
    while _running:
        schedule.run_pending()
        time.sleep(60)

def start_scheduler():
    global _scheduler_thread
    if _scheduler_thread is None or not _scheduler_thread.is_alive():
        _scheduler_thread = threading.Thread(target=_run_scheduler, daemon=True)
        _scheduler_thread.start()
        print("[scheduler] Background scheduler started")

def stop_scheduler():
    global _running
    _running = False

def _get_schedule_time(send_time):
    try: 
        t = datetime.strptime(send_time, "%H:%M")
        return t.strftime("%H:%M")
    except ValueError:
        try:
            t = datetime.strptime(send_time, "%I:%M %p")
            return t.strftime("%H:%M")
        except ValueError:
            return "09:00"

def set_digest_schedule(email, day, send_time, count, job_func):
    """
    PARAMS:
    - email: user email address
    - day: day of week
    - send_time: time as str
    - count: how many job listings to include in digest
    - job_func: function to call to send digest (should take email and count as args
        signature: job_func(email, count)
    """ 
    # cancel any previous schedules
    cancel_digest_schedule(email)

    formatted_time = _get_schedule_time(send_time)
    day_lower = day.lower().strip()

    # map day to schedule method
    day_map = {
        "monday": schedule.every().monday,
        "tuesday": schedule.every().tuesday,
        "wednesday": schedule.every().wednesday,
        "thursday": schedule.every().thursday,
        "friday": schedule.every().friday,
        "saturday": schedule.every().saturday,
        "sunday": schedule.every().sunday
    }
    if day_lower not in day_map:
        print(f"[scheduler] Invalid day: '{day}' - defaulting to Monday")
        day_lower = "monday"

    # schedule the job
    scheduled_job = (
        day_map[day_lower]
        .at(formatted_time)
        .do(job_func, email=email, count=count)
    )

    # store schedule details in dict to cancel later
    _active_schedules[email] = {
        "day": day_lower,
        "time": formatted_time,
        "count": count,
        "job": scheduled_job,
    }

    print(f"[scheduler] Scheduled digest for {email} every {day_lower} at {formatted_time} ({count} jobs)")
    return True

def cancel_digest_schedule(email):
    if email in _active_schedules:
        schedule.cancel_job(_active_schedules[email]["job"])
        del _active_schedules[email]
        print(f"[scheduler] Canceled digest schedule for {email}")
        return True

def get_active_schedules():
    return {
        email: {k:v for k,v in info.items() if k != "job"}
        for email, info in _active_schedules.items()
    }