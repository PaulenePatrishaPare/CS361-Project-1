import zmq
import json

# users: { username: { "password": "...", "profile": {...}} }
users = {}


def handle_message(message: dict) -> dict:
    action = message.get("action")

    if action == "create_user":
        username = message.get("username", "").strip()
        password = message.get("password", "").strip()

        if not username or not password:
            return {"status": "error", "message": "Username and password required."}

        if username in users:
            return {"status": "error", "message": "Username already exists."}

        profile = {
            "name": message.get("name", "").strip(),
            "dob": message.get("dob", "").strip(),
            "goal": message.get("goal", "").strip(),
            "email": message.get("email", "").strip(),
        }

        users[username] = {"password": password, "profile": profile}
        return {"status": "ok", "message": "User created."}

    elif action == "authenticate":
        username = message.get("username", "").strip()
        password = message.get("password", "").strip()

        user = users.get(username)
        if not user or user["password"] != password:
            return {"status": "error", "message": "Invalid username or password."}

        return {"status": "ok", "message": "Authenticated."}

    elif action == "get_profile":
        username = message.get("username", "").strip()
        user = users.get(username)
        if not user:
            return {"status": "error", "message": "User not found."}
        return {"status": "ok", "profile": user["profile"]}

    else:
        return {"status": "error", "message": "Unknown action."}


def main():
    context = zmq.Context()
    socket = context.socket(zmq.REP)
    socket.bind("tcp://*:5554")
    print("Profile service listening on tcp://*:5554")

    while True:
        raw = socket.recv()
        message = json.loads(raw.decode())
        response = handle_message(message)
        socket.send(json.dumps(response).encode())


if __name__ == "__main__":
    main()
