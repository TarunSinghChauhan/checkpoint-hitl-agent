REFUND_LIMIT = 100

def assess(tool, args, confidence):
    """Rules decide first. Confidence can only make the result stricter."""
    if tool == "delete_user":
        return "high", "Deleting a user cannot be undone"
    if tool == "send_email":
        return "high", "Email leaves the company and cannot be recalled"
    if tool == "refund_order" and args.get("amount", 0) > REFUND_LIMIT:
        return "high", f"Refund is above the ${REFUND_LIMIT} limit"
    if tool not in ("lookup_order", "refund_order", "answer"):
        return "high", "Unknown tool"
    if confidence < 0.75:
        return "high", "The planner is not confident"
    return "low", "Within the automatic limits"
