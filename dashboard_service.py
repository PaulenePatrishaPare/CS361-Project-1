import zmq
import json
from datetime import date


def get_history_for_user(username: str):
    """Ask the activity service for this user's full activity history."""
    context = zmq.Context.instance()
    sock = context.socket(zmq.REQ)
    sock.connect("tcp://localhost:5555")  # activity_service port
    msg = {"action": "get_history", "username": username}
    sock.send(json.dumps(msg).encode())
    reply = json.loads(sock.recv().decode())
    sock.close()
    return reply


def classify_wellness(today_minutes: int) -> str:
    """Very simple classification based on today's minutes."""
    if today_minutes == 0:
        return "Low"
    elif today_minutes < 30:
        return "Moderate"
    else:
        return "High"


def main():
    context = zmq.Context()
    socket = context.socket(zmq.REP)
    socket.bind("tcp://*:5556")
    print("Dashboard service listening on tcp://*:5556")

    while True:
        raw = socket.recv()
        message = json.loads(raw.decode())
        action = message.get("action")
        username = message.get("username", "").strip() or "guest"

        if action == "get_dashboard":
            history_reply = get_history_for_user(username)

            if history_reply.get("status") != "ok":
                response = {
                    "status": "error",
                    "message": "Could not retrieve activity history."
                }
            else:
                activities = history_reply.get("activities", [])
                today_str = date.today().isoformat()
                today_minutes = 0

                for entry in activities:
                    if entry.get("date") == today_str:
                        today_minutes = entry.get("minutes", 0)
                        break

                wellness_status = classify_wellness(today_minutes)

                if today_minutes == 0:
                    summary_text = "Try to add some movement today to support your wellness."
                else:
                    summary_text = "You are making progress toward your wellness goals."

                response = {
                    "status": "ok",
                    "activity_minutes": today_minutes,
                    "wellness_status": wellness_status,
                    "summary_text": summary_text,
                    "activities": activities,
                }

        else:
            response = {"status": "error", "message": "Invalid request."}

        socket.send(json.dumps(response).encode())


if __name__ == "__main__":
    main()