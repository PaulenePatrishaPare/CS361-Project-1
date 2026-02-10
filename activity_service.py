import zmq
import json
from datetime import date

# Store per user per day:
# { username: { "YYYY-MM-DD": total_minutes } }
activity_data = {}


def handle_message(message: dict) -> dict:
    action = message.get("action")

    if action == "log_activity":
        username = message.get("username", "guest").strip() or "guest"
        minutes = int(message.get("minutes", 0))
        activity_date = message.get("date") or date.today().isoformat()

        if username not in activity_data:
            activity_data[username] = {}

        user_days = activity_data[username]
        current = user_days.get(activity_date, 0)
        user_days[activity_date] = current + minutes

        return {
            "status": "ok",
            "date": activity_date,
            "total_minutes_for_date": user_days[activity_date],
        }

    elif action == "get_history":
        username = message.get("username", "guest").strip() or "guest"
        user_days = activity_data.get(username, {})

        activities = [
            {"date": day, "minutes": mins}
            for day, mins in sorted(user_days.items())
        ]

        return {
            "status": "ok",
            "activities": activities,
        }

    else:
        return {"status": "error", "message": "Unknown action."}


def main():
    context = zmq.Context()
    socket = context.socket(zmq.REP)
    socket.bind("tcp://*:5555")
    print("Activity service listening on tcp://*:5555")

    while True:
        raw = socket.recv()
        message = json.loads(raw.decode())
        response = handle_message(message)
        socket.send(json.dumps(response).encode())


if __name__ == "__main__":
    main()