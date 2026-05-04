from flask import Flask, request
from twilio.twiml.messaging_response import MessagingResponse
import requests
import os

app = Flask(__name__)

# Your product catalog (simple for now)
PRODUCTS = {
    "1": "MacBook Pro 14\"",
    "2": "iPhone 15 Pro",
    "3": "AirPods Pro",
    "4": "iPad Air",
}

# Simple in-memory session (per phone number)
sessions = {}

MONDAY_API_KEY = os.environ["MONDAY_API_KEY"]
MONDAY_BOARD_ID = os.environ["MONDAY_BOARD_ID"]  # the ID of your board

def add_to_monday(name, product):
    query = f"""
    mutation {{
        create_item (
            board_id: {MONDAY_BOARD_ID},
            item_name: "{name}",
            column_values: "{{\\"status\\":\\"Interested\\",\\"text\\":\\"{product}\\"}}"
        ) {{ id }}
    }}
    """
    response = requests.post(
        "https://api.monday.com/v2",
        json={"query": query},
        headers={"Authorization": MONDAY_API_KEY, "Content-Type": "application/json"}
    )
    return response.json()

@app.route("/webhook", methods=["POST"])
def webhook():
    incoming_msg = request.form.get("Body", "").strip().lower()
    sender = request.form.get("From", "")

    resp = MessagingResponse()
    msg = resp.message()

    session = sessions.get(sender, {"step": "start"})

    if session["step"] == "start":
        msg.body(
            "Hi! Welcome to our store 🛍️\n"
            "What are you looking to buy? (e.g. laptop, phone, headphones)"
        )
        session["step"] = "suggest"

    elif session["step"] == "suggest":
        # Simple keyword matching
        keyword = incoming_msg
        suggestions = [f"{k}. {v}" for k, v in PRODUCTS.items()
                       if keyword in v.lower()]
        if not suggestions:
            suggestions = [f"{k}. {v}" for k, v in PRODUCTS.items()]

        session["step"] = "pick"
        session["keyword"] = keyword
        msg.body(
            "Here are some options:\n" +
            "\n".join(suggestions) +
            "\n\nReply with the number of the item you want!"
        )

    elif session["step"] == "pick":
        choice = incoming_msg.strip()
        if choice in PRODUCTS:
            product = PRODUCTS[choice]
            session["step"] = "name"
            session["product"] = product
            msg.body(f"Great choice! You picked: *{product}*\nWhat's your name?")
        else:
            msg.body("Please reply with a valid number (1-4).")

    elif session["step"] == "name":
        name = request.form.get("Body", "").strip()
        product = session["product"]
        add_to_monday(name, product)
        session["step"] = "done"
        msg.body(
            f"Thanks {name}! ✅\n"
            f"Your interest in *{product}* has been recorded.\n"
            "Our team will contact you soon!"
        )

    sessions[sender] = session
    return str(resp)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
