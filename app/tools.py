from . import db

def check(tool, args):
    """Raise ValueError unless the action is possible right now."""
    w = db.get("world")
    if tool == "answer":
        if not args.get("text"): raise ValueError("The model returned no answer")
    elif tool == "lookup_order":
        if str(args.get("order_id")) not in w["orders"]: raise ValueError("Order not found")
    elif tool == "refund_order":
        o = w["orders"].get(str(args.get("order_id")))
        if not o or o["status"] != "paid": raise ValueError("Order is missing or already refunded")
        a = args.get("amount")
        if not isinstance(a, (int, float)) or not 0 < a <= o["amount"]:
            raise ValueError(f"Amount must be between 0 and {o['amount']}")
    elif tool == "delete_user":
        if str(args.get("user_id")) not in w["users"]: raise ValueError("User not found")
    elif tool == "send_email":
        if "@" not in str(args.get("to", "")) or not args.get("body"): raise ValueError("Needs 'to' and 'body'")
    else:
        raise ValueError("No tool can handle this request")

def run(tool, args):
    with db.lock:
        check(tool, args)
        if tool == "answer":
            return str(args["text"])
        w = db.get("world")
        if tool == "lookup_order":
            o = w["orders"][str(args["order_id"])]
            return f"Order {args['order_id']}: ${o['amount']}, {o['status']}"
        if tool == "refund_order":
            w["orders"][str(args["order_id"])]["status"] = f"refunded {args['amount']}"
            out = f"Refunded ${args['amount']} on order {args['order_id']}"
        elif tool == "delete_user":
            name = w["users"].pop(str(args["user_id"]))["name"]
            out = f"Deleted user {name}"
        else:
            w["emails"][str(len(w["emails"]) + 1)] = args
            out = f"Email to {args['to']} saved to the sandbox outbox"
        db.put("world", w)
        return out
