# src/notify.py
import sys
import os
from datetime import datetime

GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
RECIPIENT_EMAIL = os.getenv("RECIPIENT_EMAIL", GMAIL_USER)

def print_failure_report(logs: str, fixes: str):
    print("\n" + "="*70)
    print("TESTS FAILED".center(70))
    print("="*70)
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Repo: {os.getenv('REPO_URL', 'unknown')}\n")

    failed = [line.split()[0] for line in logs.splitlines() if "FAILED" in line and "::" in line]
    if failed:
        print("FAILED TESTS:")
        for t in failed:
            print(f"  • {t}")
        print()

    print("LOGS:")
    print("-" * 50)
    print(logs.strip())
    print("-" * 50)

    if fixes.strip():
        print("\nAI FIX SUGGESTIONS:")
        print("-" * 50)
        print(fixes.strip())
        print("-" * 50)
    print("\nFix and re-run!\n" + "="*70 + "\n")

def send_success_email():
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return
    import smtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart

    msg = MIMEMultipart()
    msg["From"] = GMAIL_USER
    msg["To"] = RECIPIENT_EMAIL
    msg["Subject"] = "[AI Agent] Tests PASSED"
    msg.attach(MIMEText("<h2>Tests PASSED! Deployed.</h2>", "html"))

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as s:
            s.starttls()
            s.login(GMAIL_USER, GMAIL_APP_PASSWORD)
            s.send_message(msg)
        print(f"SUCCESS EMAIL → {RECIPIENT_EMAIL}")
    except:
        pass

def send_notification(success: str, logs: str = "", fixes: str = ""):
    if success.lower() == "true":
        print("\n" + "="*60)
        print("ALL TESTS PASSED!".center(60))
        print("Deploying...".center(60))
        print("="*60 + "\n")
        send_success_email()
    else:
        print_failure_report(logs, fixes)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(1)
    success = sys.argv[1]
    logs = sys.argv[2] if len(sys.argv) > 2 else ""
    fixes = sys.argv[3] if len(sys.argv) > 3 else ""
    send_notification(success, logs, fixes)