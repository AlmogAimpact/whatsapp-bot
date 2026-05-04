from flask import Flask, request
from twilio.twiml.messaging_response import MessagingResponse
import requests
import json
import os

app = Flask(__name__)

PRODUCTS = {
    "1": 'MacBook Pro 14"',
    "2": "iPhone 15 Pro",
    "3": "AirPods Pro",
    "4": "iPad Air",
}

sessions = {}

MONDAY_API_KEY = os.environ["MONDAY_API_KEY"]
MONDAY_BOARD_ID = os.environ["MONDAY_BOARD_ID"]

MONDAY_HEADERS = {
    "Authorization": MONDAY_API_KEY,
    "Content-Type": "application/json",
    "API-Version": "2023-10",
}


def get_column_ids():
    query = "{ boards(ids: [%s]) { columns { id title } } }" % MONDAY_BOARD_ID
    response = requests.post(
        "https://api.monday.com/v2", json={"query": query}, headers=MONDAY_HEADERS
    )
    columns = response.json()["data"]["boards"][0]["columns"]
    col_map = {col["title"]: col["id"] for col in columns}
    print("Column IDs found:", col_map)
    return col_map


def add_to_monday(customer_name, product):
    col_map = get_column_ids()
    name_id = col_map.get("Name")
    purchase_id = col_map.get("Purchase")

    column_values = {}
    if name_id:
        column_values[name_id] = customer_name
    if purchase_id:
        column_values[purchase_id] = product

    mutation = """
    mutation ($board_id: ID!, $item_name: String!, $column_values: JSON!) {
        create_item(
            board_id: $board_id,
            item_name: $item_name,
            column_values: $column_values
        ) { id }
    }
    """
    variables = {
        "board_id": MONDAY_BOARD_ID,
        "item_name": customer_name,
        "column_values": json.dumps(column_values),
    }
    response = requests.post(
        "https://api.monday.com/v2",
        json={"query": mutation, "variables": variables},
        headers=MONDAY_HEADERS,
    )
    print("Monday response:", response.json())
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
            "Hi! Welcome to our store 🛍️\nWhat are you looking to buy? (e.g. laptop, phone, headphones)"
        )
        session["step"] = "suggest"

    elif session["step"] == "suggest":
        keyword = incoming_msg
        suggestions = [f"{k}. {v}" for k, v in PRODUCTS.items() if keyword in v.lower()]
        if not suggestions:
            suggestions = [f"{k}. {v}" for k, v in PRODUCTS.items()]
        session["step"] = "pick"
        msg.body(
            "Here are some options:\n"
            + "\n".join(suggestions)
            + "\n\nReply with the number of the item you want!"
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
            f"Thanks {name}! ✅\nYour interest in *{product}* has been recorded.\nOur team will contact you soon!"
        )

    sessions[sender] = session
    return str(resp)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
