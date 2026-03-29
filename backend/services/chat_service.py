import time
import re
from services.intent_service import detect_intent
from services.context_service import load_task, load_rooms, create_room, save_rooms
from services.prompt_service import build_prompt
from services.llm_service import call_llm, clean_output
from services.formatter import format_response


def _infer_dependency(task, project):
    if not task or not project:
        return None

    task_id = str(task.get("task_id", "")).strip().lower()
    if not task_id:
        return None

    tasks = project.get("tasks", {})
    if not isinstance(tasks, dict) or not tasks:
        return None

    match = re.search(r"(\d+)$", task_id)
    if not match:
        return None

    index = int(match.group(1))
    if index <= 1:
        return None

    prev_id = f"task{index - 1}"
    for key in tasks.keys():
        if str(key).strip().lower() == prev_id:
            return prev_id

    return None


def check_dependency(task, completed_tasks, project=None):
    dependency = task.get("depends_on")
    if not dependency and project:
        dependency = _infer_dependency(task, project)

    if not dependency:
        return True, None

    if isinstance(dependency, str):
        if dependency not in completed_tasks:
            return False, dependency
        return True, None

    if isinstance(dependency, list):
        for dep in dependency:
            if dep not in completed_tasks:
                return False, dep
        return True, None

    return True, None


def get_task_tech(task, project):
    tech_stack = project.get("tech_stack", {})
    task_map = project.get("task_tech_map", {})
    task_id = task.get("task_id")
    category = task_map.get(task_id)

    if not category:
        title = str(task.get("title", "")).lower()
        description = str(task.get("description", "")).lower()
        hint = f"{title} {description}"

        def _match_key(keyword):
            for key in tech_stack.keys():
                if keyword in str(key).strip().lower():
                    return key
            return None

        guessed = None
        if "database" in hint or "db" in hint:
            guessed = _match_key("database") or _match_key("db")
        elif "frontend" in hint or "ui" in hint:
            guessed = _match_key("frontend")
        elif "backend" in hint or "api" in hint:
            guessed = _match_key("backend")

        category = guessed

    if not category:
        return []
    if isinstance(tech_stack, dict):
        direct = tech_stack.get(category)
        if direct:
            return direct

        category_lower = str(category).strip().lower()
        for key, value in tech_stack.items():
            if str(key).strip().lower() == category_lower:
                return value

    return []


def format_task_details(task):
    return f"""
Task: {task.get("title")}

Overview:
{task.get("description")}
"""



def _normalize_bot_sections(data):
    if not isinstance(data, list):
        return []

    normalized = []
    for section in data:
        if not isinstance(section, dict):
            continue
        title = str(section.get("title", "Assistant")).strip() or "Assistant"
        content = str(section.get("content", "")).strip()
        if content:
            normalized.append({"title": title, "content": content})
    return normalized


def _normalize_chat_messages(raw_messages):
    if not isinstance(raw_messages, list):
        return []

    normalized = []
    for message in raw_messages:
        if not isinstance(message, dict):
            continue

        sender = message.get("sender")
        if sender == "user":
            text = str(message.get("text", "")).strip()
            if text:
                normalized.append({"sender": "user", "text": text})
            continue

        if sender == "bot":
            bot_sections = _normalize_bot_sections(message.get("data"))
            if bot_sections:
                normalized.append({"sender": "bot", "data": bot_sections})

    return normalized


def _chat_text_from_bot_message(message):
    sections = message.get("data")
    if not isinstance(sections, list):
        return ""

    chunks = []
    for section in sections:
        if not isinstance(section, dict):
            continue
        title = str(section.get("title", "Assistant")).strip() or "Assistant"
        content = str(section.get("content", "")).strip()
        if content:
            chunks.append(f"{title}:\n{content}")

    return "\n\n".join(chunks)


def build_history_messages(chat, max_messages=6):
    if not chat:
        return []

    history = []
    messages = chat.get("messages", [])
    
    # We take fewer messages and truncate long ones to stay under token limits
    for message in messages[-max_messages:]:
        sender = message.get("sender")

        if sender == "user":
            text = str(message.get("text", "")).strip()
            if text:
                # Truncate very long user messages if they accidentally contain excessive data
                if len(text) > 2000:
                    text = text[:2000] + "... (truncated)"
                history.append({"role": "user", "content": text})

        elif sender == "bot":
            bot_text = _chat_text_from_bot_message(message).strip()
            if bot_text:
                # Truncate very long bot responses (like full codebases) in history
                # This keeps the context window lean
                if len(bot_text) > 3000:
                    bot_text = bot_text[:3000] + "... (long code/response truncated for history)"
                history.append({"role": "assistant", "content": bot_text})

    return history


def ensure_room_chat_state(room, rooms=None):
    changed = False

    if not isinstance(room.get("completed_tasks"), list):
        room["completed_tasks"] = room.get("completed_tasks") or []
        changed = True

    chats = room.get("chats")
    if not isinstance(chats, list):
        chats = []
        room["chats"] = chats
        changed = True

    legacy_chats = room.get("chat")
    if isinstance(legacy_chats, list) and legacy_chats:
        chat_index = len(chats) + 1
        for legacy_chat in legacy_chats:
            if not isinstance(legacy_chat, dict):
                continue

            raw_messages = legacy_chat.get("messages", legacy_chat.get("message", []))
            messages = _normalize_chat_messages(raw_messages)
            first_user_text = next(
                (m.get("text") for m in messages if m.get("sender") == "user"),
                ""
            )
            title = str(legacy_chat.get("title", "")).strip()
            if not title:
                title = generate_chat_title(first_user_text) if first_user_text else f"Chat {chat_index}"

            chat_id = str(legacy_chat.get("chat_id", "")).strip()
            if not chat_id:
                chat_id = f"chat_{int(time.time() * 1000)}_{chat_index}"

            chats.append({
                "chat_id": chat_id,
                "title": title,
                "messages": messages
            })
            chat_index += 1

        room["chat"] = []
        changed = True

    normalized_chats = []
    for index, chat in enumerate(chats, start=1):
        if not isinstance(chat, dict):
            changed = True
            continue

        chat_id = str(chat.get("chat_id", "")).strip()
        if not chat_id:
            chat_id = f"chat_{int(time.time() * 1000)}_{index}"
            changed = True

        messages = _normalize_chat_messages(chat.get("messages", []))
        if messages != chat.get("messages", []):
            changed = True

        first_user_text = next(
            (m.get("text") for m in messages if m.get("sender") == "user"),
            ""
        )
        title = str(chat.get("title", "")).strip()
        if not title:
            title = generate_chat_title(first_user_text) if first_user_text else f"Chat {index}"
            changed = True

        normalized_chats.append({
            "chat_id": chat_id,
            "title": title,
            "messages": messages
        })

    room["chats"] = normalized_chats
    chats = room["chats"]

    if not chats:
        new_chat_id = f"chat_{int(time.time() * 1000)}"
        room["chats"] = [{
            "chat_id": new_chat_id,
            "title": "New Chat",
            "messages": []
        }]
        room["current_chat_id"] = new_chat_id
        chats = room["chats"]
        changed = True

    valid_chat_ids = {chat.get("chat_id") for chat in chats}
    current_chat_id = room.get("current_chat_id")
    if current_chat_id not in valid_chat_ids:
        room["current_chat_id"] = chats[0]["chat_id"]
        changed = True

    if rooms is not None and changed:
        save_rooms(rooms)

    return room


async def get_chat_response(user_message: str, room_id: str):
    rooms = create_room(room_id)
    room = rooms.get(room_id)

    mentioned_room_id = extract_room_from_query(user_message, rooms)
    mentioned_project_room = extract_project_from_query(user_message, rooms)

    if mentioned_project_room and mentioned_project_room != room_id:
        return [{
            "title": "Access Denied",
            "content": "You cannot access another project's data from this room."
        }]
    
    if mentioned_room_id and mentioned_room_id != room_id:
        return [{
        "title": "Access Denied",
        "content": "You cannot access data from another room."
        }]
    if not room:
        return [{"title": "Error", "content": "Room not found."}]

    

    ensure_room_chat_state(room, rooms)

    project = room.get("project", {})
    completed_tasks = room.get("completed_tasks", [])
    intent = detect_intent(user_message)

    bot_response = None

    if intent == "PROJECT_INFO":
        formatted = format_response(user_message, project_data=project)
        bot_response = [{
            "title": formatted["title"],
            "content": formatted["content"]
        }]

    task = None
    if intent in ["TASK_DETAILS", "TASK_HELP", "TASK_TECH", "TASK_COMPLETE", "TASK_UNDO"]:
        task = load_task(user_message, room)

        if not task:
            bot_response = [{
                "title": "Task Not Found",
                "content": "Please check task name or number."
            }]

        if task and not is_task_in_room(task, room):
            return [{
                "title": "Access Denied",
                "content": "This task does not belong to your current room."
            }]

    if bot_response is None and intent == "TASK_DETAILS":
        bot_response = [{
            "title": "Task Details",
            "content": format_task_details(task)
        }]

    if bot_response is None and intent == "TASK_TECH":
        tech = get_task_tech(task, project)
        bot_response = [{
            "title": "Task Technology",
            "content": f"This task uses: {', '.join(tech)}"
        }]

    if bot_response is None and intent == "TASK_COMPLETE":
        is_allowed, blocked_by = check_dependency(task, completed_tasks, project)

        if not is_allowed:
            bot_response = [{
                "title": "Completion Blocked",
                "content": f"You cannot complete {task.get('task_id')} before completing {blocked_by}."
            }]
        elif task.get("task_id") in completed_tasks:
            bot_response = [{
                "title": "Already Completed",
                "content": f"{task.get('task_id')} is already completed."
            }]
        else:
            room["completed_tasks"].append(task.get("task_id"))
            save_rooms(rooms)
            bot_response = [{
                "title": "Task Completed",
                "content": f"{task.get('task_id')} marked as completed."
            }]

    if bot_response is None and intent == "TASK_HELP":
        is_allowed, blocked_by = check_dependency(task, completed_tasks, project)

        if not is_allowed:
            bot_response = [{
                "title": "Dependency Blocked",
                "content": f"You must complete {blocked_by} before starting this task."
            }]
        else:
            extra_context = ""
            if task.get("task_id") == "task3":
                extra_context = """
Complete Task.
"""

            tech = get_task_tech(task, project)
            task_context = {
                "task_id": task.get("task_id"),
                "title": task.get("title") or task.get("task_id"),
                "description": task.get("description") or task.get("title") or task.get("task_id")
            }

            prompt = build_prompt(intent, user_message, project, task_context, tech) + extra_context
            current_chat = get_current_chat(room, rooms)

            llm_messages = [{
                "role": "system",
                "content": "You are a professional AI developer assistant. Help only with the given task. Give step-by-step full solution with code."
                
                
            }]
            llm_messages.extend(build_history_messages(current_chat))
            llm_messages.append({"role": "user", "content": prompt})

            response = call_llm(llm_messages)
            formatted = format_response(user_message, project_data=project, llm_response=response)
            bot_response = [{
                "title": formatted["title"],
                "content": formatted["content"]
            }]

    if bot_response is None and intent == "TASK_UNDO":
        task_id = task.get("task_id")
        if task_id in completed_tasks:
            room["completed_tasks"] = [
                item for item in completed_tasks if str(item).lower() != str(task_id).lower()
            ]
            save_rooms(rooms)
            bot_response = [{
                "title": "Task Reopened",
                "content": f"{task_id} marked as not completed."
            }]
        else:
            bot_response = [{
                "title": "Not Completed",
                "content": f"{task_id} is not marked as completed."
            }]

    if bot_response is None:
        formatted = format_response(user_message, fallback="Ask about a task, technology, or request help.")
        bot_response = [{
            "title": formatted["title"],
            "content": formatted["content"]
        }]

    save_chat(room, user_message, bot_response, rooms)
    return bot_response


async def get_chat_history(room_id: str):
    rooms = load_rooms()
    room = rooms.get(room_id)
    if not room:
        return []

    ensure_room_chat_state(room, rooms)
    current_chat = get_current_chat(room, rooms)
    return current_chat.get("messages", []) if current_chat else []


async def get_all_rooms():
    rooms = load_rooms()
    
    result = []
    for room_id, room_data in rooms.items():
        room_name = room_data.get("room_name", "Untitled Room")
        result.append({"id": room_id, "title": room_name})

    return result


def save_chat(room, user_message, bot_response, rooms):
    chat = get_current_chat(room, rooms)
    if not chat:
        create_new_chat(room, rooms)
        chat = get_current_chat(room, rooms)
        if not chat:
            return

    if not chat.get("messages"):
        chat["title"] = generate_chat_title(user_message)

    chat["messages"].append({"sender": "user", "text": user_message})
    chat["messages"].append({"sender": "bot", "data": bot_response})
    save_rooms(rooms)


def create_new_chat(room, rooms):
    ensure_room_chat_state(room, rooms)

    chat_ids = {chat.get("chat_id") for chat in room.get("chats", [])}
    new_chat_id = f"chat_{int(time.time() * 1000)}"
    while new_chat_id in chat_ids:
        new_chat_id = f"chat_{int(time.time() * 1000)}"

    room.setdefault("chats", []).append({
        "chat_id": new_chat_id,
        "title": "New Chat",
        "messages": []
    })
    room["current_chat_id"] = new_chat_id
    save_rooms(rooms)
    return new_chat_id


def get_current_chat(room, rooms=None):
    ensure_room_chat_state(room, rooms)

    current_chat_id = room.get("current_chat_id")
    for chat in room.get("chats", []):
        if chat.get("chat_id") == current_chat_id:
            return chat

    return None


def get_chat_list(room_id):
    rooms = load_rooms()
    room = rooms.get(room_id)
    if not room:
        return []

    ensure_room_chat_state(room, rooms)
    current_chat_id = room.get("current_chat_id")

    result = []
    for index, chat in enumerate(room.get("chats", []), start=1):
        title = str(chat.get("title", "")).strip() or f"Chat {index}"
        result.append({
            "chat_id": chat.get("chat_id"),
            "title": title,
            "is_current": chat.get("chat_id") == current_chat_id
        })

    return result


def switch_chat(room_id, chat_id):
    rooms = load_rooms()
    room = rooms.get(room_id)
    if not room:
        return []

    ensure_room_chat_state(room, rooms)

    chat = next(
        (c for c in room.get("chats", []) if c.get("chat_id") == chat_id),
        None
    )
    if not chat:
        return []

    room["current_chat_id"] = chat_id
    save_rooms(rooms)
    return chat.get("messages", [])


def generate_chat_title(user_message):
    words = str(user_message).strip().split()
    if not words:
        return "New Chat"

    title = " ".join(words[:6])
    return title[0].upper() + title[1:] if title else "New Chat"

def is_task_in_room(task, room):
    if not task:
        return False

    project_tasks = room.get("project", {}).get("tasks", {})
    task_id = str(task.get("task_id", "")).lower()
    if not task_id:
        return False

    if isinstance(project_tasks, dict):
        return task_id in {str(key).lower() for key in project_tasks.keys()}

    if isinstance(project_tasks, list):
        for index, _ in enumerate(project_tasks, start=1):
            if f"task{index}" == task_id:
                return True
        return False

    return False

def extract_room_from_query(user_message, rooms):
    msg = user_message.lower()

    for room_id, room_data in rooms.items():
        room_name = room_data.get("room_name", "").lower()
        if room_name and room_name in msg:
            return room_id

    return None

def delete_chat(room_id, chat_id):
    rooms = load_rooms()
    room = rooms.get(room_id)

    if not room:
        return {"error": "Room not found"}

    ensure_room_chat_state(room, rooms)

    chats = room.get("chats", [])
    updated_chats = [chat for chat in chats if chat.get("chat_id") != chat_id]

    if len(chats) == len(updated_chats):
        return {"error": "Chat not found"}

    room["chats"] = updated_chats

    if room.get("current_chat_id") == chat_id:
        if updated_chats:
            room["current_chat_id"] = updated_chats[0]["chat_id"]
        else:
            new_chat_id = f"chat_{int(time.time() * 1000)}"
            room["chats"] = [{
                "chat_id": new_chat_id,
                "title": "New Chat",
                "messages": []
            }]
            room["current_chat_id"] = new_chat_id

    save_rooms(rooms)

    return {
        "success": True,
        "current_chat_id": room.get("current_chat_id")
    }

def extract_project_from_query(user_message, rooms):
    msg = user_message.lower()

    for room_id, room_data in rooms.items():
        project = room_data.get("project", {})
        project_name = project.get("project_name", "").lower()

        if project_name and project_name in msg:
            return room_id

    return None
