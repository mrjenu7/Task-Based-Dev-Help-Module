def detect_intent(user_message: str) -> str:
    msg = user_message.lower()

    if any(word in msg for word in ["done", "completed", "finished"]):
        return "TASK_COMPLETE"

    if any(phrase in msg for phrase in ["not done", "undo", "uncomplete", "reopen", "reset task"]):
        return "TASK_UNDO"

    # DEBUG
    if any(word in msg for word in ["error", "bug", "issue", "exception"]):
        return "DEBUG"

    # PROJECT INFO
    if "project" in msg:
        return "PROJECT_INFO"
    

    # ✅ FIXED TECH DETECTION
    if any(word in msg for word in ["tech", "technology", "tech_stack"]):
        return "TASK_TECH"

    # TASK DETAILS
    if any(phrase in msg for phrase in ["what is task", "task details", "explain task"]):
        return "TASK_DETAILS"

    # DEFAULT → TASK HELP
    return "TASK_HELP"
