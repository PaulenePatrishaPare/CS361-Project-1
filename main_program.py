from flask import Flask, render_template, request, redirect, url_for, session
import json
import zmq

# --------------------------------------------------
# Flask app setup
# --------------------------------------------------

app = Flask(__name__)
# Fine for class; in real life use env var
app.secret_key = "cs361-wellness-secret-key"


# --------------------------------------------------
# ZeroMQ helper
# --------------------------------------------------

def make_req_socket(port: int):
    """Create a REQ socket connected to the given local port."""
    context = zmq.Context.instance()
    socket = context.socket(zmq.REQ)
    socket.connect(f"tcp://localhost:{port}")
    return socket


# --------------------------------------------------
# Simple auth helper
# --------------------------------------------------

def require_login():
    """Return (username, redirect_response_or_None)."""
    username = session.get("username")
    if not username:
        return None, redirect(url_for("home"))
    return username, None


# --------------------------------------------------
# Routes
# --------------------------------------------------

@app.route("/")
def root():
    return redirect(url_for("welcome"))


@app.route("/welcome")
def welcome():
    return render_template("welcome.html")


@app.route("/home", methods=["GET", "POST"])
def home():
    """Home page with Log In form."""
    error = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        sock = make_req_socket(5554)  # profile_service
        msg = {
            "action": "authenticate",
            "username": username,
            "password": password,
        }
        sock.send(json.dumps(msg).encode())
        reply = json.loads(sock.recv().decode())
        sock.close()

        if reply.get("status") == "ok":
            session["username"] = username
            return redirect(url_for("dashboard"))
        else:
            error = "Invalid username or password."

    return render_template("home.html", error=error)


@app.route("/profile", methods=["GET", "POST"])
def create_profile():
    """
    Create Wellness Profile page.
    Implements:
      - Create username & password
      - Save profile data via profile_service
      - Log user in on success
    """
    saved = False
    error = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        first_name = request.form.get("firstName", "").strip()
        last_name = request.form.get("lastName", "").strip()
        dob = request.form.get("dob", "").strip()
        goals = request.form.get("goals", "").strip()
        email = request.form.get("email", "").strip()

        sock = make_req_socket(5554)
        msg = {
            "action": "create_user",
            "username": username,
            "password": password,
            "name": f"{first_name} {last_name}".strip(),
            "dob": dob,
            "goal": goals,
            "email": email,
        }
        sock.send(json.dumps(msg).encode())
        reply = json.loads(sock.recv().decode())
        sock.close()

        if reply.get("status") == "ok":
            saved = True
            session["username"] = username
        else:
            error = reply.get("message", "There was a problem creating your profile.")

    return render_template("create_profile.html", saved=saved, error=error)


@app.route("/log", methods=["GET", "POST"])
def log_data():
    """
    Log Activity page.

    - Quick Log: minimal checkboxes for common activities
    - Detailed Log: full control over activity type + duration + notes

    Both options log activity for the CURRENT logged-in user.
    """
    username, redirect_resp = require_login()
    if redirect_resp:
        return redirect_resp

    saved = False

    if request.method == "POST":
        mode = request.form.get("mode", "detailed")

        # --- QUICK LOG ---
        if mode == "quick":
            daily_completed = request.form.get("quick_daily") == "on"
            hydration_check = request.form.get("quick_hydration") == "on"

            # If they didn't check anything, just don't save
            if daily_completed or hydration_check:
                descriptions = []
                if daily_completed:
                    descriptions.append("Daily activity completed")
                if hydration_check:
                    descriptions.append("Hydration check")

                activity_type = "Quick log: " + " & ".join(descriptions)

                # Simple assumption: 20 minutes per completed item
                minutes = 20 * len(descriptions)

                # Optional: allow date override, otherwise activity_service
                # will default to today's date
                activity_date = request.form.get("quickDate", "")

                sock = make_req_socket(5555)  # activity_service
                msg = {
                    "action": "log_activity",
                    "username": username,
                    "minutes": minutes,
                    "activity_type": activity_type,
                    "date": activity_date,
                }
                sock.send(json.dumps(msg).encode())
                reply = json.loads(sock.recv().decode())
                sock.close()

                saved = reply.get("status") == "ok"

        # --- DETAILED LOG ---
        else:
            activity_date = request.form.get("activityDate", "")
            minutes_raw = request.form.get("duration", "0")
            activity_type = request.form.get("activityType", "").strip()
            notes = request.form.get("notes", "").strip()

            try:
                minutes = int(minutes_raw)
            except ValueError:
                minutes = 0

            if notes:
                activity_type = f"{activity_type} (Notes: {notes})"

            sock = make_req_socket(5555)  # activity_service
            msg = {
                "action": "log_activity",
                "username": username,
                "minutes": minutes,
                "activity_type": activity_type,
                "date": activity_date,
            }
            sock.send(json.dumps(msg).encode())
            reply = json.loads(sock.recv().decode())
            sock.close()

            saved = reply.get("status") == "ok"

    return render_template("log_data.html", saved=saved)


@app.route("/dashboard")
def dashboard():
    """
    Daily Wellness Dashboard.
    Asks dashboard_service for a summary + activity history
    for the CURRENT user.
    """
    username, redirect_resp = require_login()
    if redirect_resp:
        return redirect_resp

    sock = make_req_socket(5556)  # dashboard_service
    msg = {
        "action": "get_dashboard",
        "username": username,
    }
    sock.send(json.dumps(msg).encode())
    reply = json.loads(sock.recv().decode())
    sock.close()

    if reply.get("status") == "ok":
        activity_minutes = reply.get("activity_minutes", 0)
        wellness_status = reply.get("wellness_status", "Unknown")
        summary_text = reply.get("summary_text", "")
        activities = reply.get("activities", [])
    else:
        activity_minutes = 0
        wellness_status = "Unavailable"
        summary_text = "There was a problem retrieving your wellness summary."
        activities = []

    return render_template(
        "dashboard.html",
        activity_minutes=activity_minutes,
        wellness_status=wellness_status,
        summary_text=summary_text,
        activities=activities,
    )


@app.route("/reminders", methods=["GET", "POST"])
def reminders():
    username, redirect_resp = require_login()
    if redirect_resp:
        return redirect_resp

    saved = False

    if request.method == "POST":
        reminder_keys = [
            "daily_activity",
            "hydration",
            "morning_checkin",
            "log_meals",
            "evening_reflection",
        ]

        reminders = {}
        for key in reminder_keys:
            enabled = request.form.get(key) == "on"
            time_value = request.form.get(f"{key}_time", "")
            reminders[key] = {"enabled": enabled, "time": time_value}

        all_users = session.get("reminders_all_users", {})
        all_users[username] = reminders
        session["reminders_all_users"] = all_users

        saved = True

    all_users = session.get("reminders_all_users", {})
    user_reminders = all_users.get(username, {})

    return render_template("reminders.html", saved=saved, reminders=user_reminders)


@app.route("/help")
def help_page():
    return render_template("help.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# --------------------------------------------------
# Run the app
# --------------------------------------------------

if __name__ == "__main__":
    # In three other terminals, run:
    #   python profile_service.py
    #   python activity_service.py
    #   python dashboard_service.py
    #
    # Then run:
    #   python main_program.py
    #
    app.run(debug=True)