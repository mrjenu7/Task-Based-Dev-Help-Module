import re

from services.context_service import load_rooms, save_rooms


def _find_task_key(tasks, task_id):
    target = str(task_id).strip().lower()
    for key in tasks.keys():
        if str(key).strip().lower() == target:
            return key
    return None


def _next_task_id(tasks):
    max_index = 0
    for key in tasks.keys():
        match = re.search(r"(\d+)$", str(key).lower())
        if match:
            max_index = max(max_index, int(match.group(1)))
    return f"task{max_index + 1}"


def _build_task_payload(task_data):
    if isinstance(task_data, str):
        title = task_data.strip()
        if not title:
            return None
        return {"title": title, "description": title}

    if not isinstance(task_data, dict):
        return None

    title = str(task_data.get("title", "")).strip()
    if not title:
        return None

    payload = {"title": title}

    description = str(task_data.get("description", "")).strip()
    if description:
        payload["description"] = description
    else:
        payload["description"] = title

    depends_on = task_data.get("depends_on")
    if depends_on:
        payload["depends_on"] = depends_on

    keywords = task_data.get("keywords")
    if isinstance(keywords, list):
        payload["keywords"] = keywords

    return payload


def add_task(room_id, task_data):
    rooms = load_rooms()
    room = rooms.get(room_id)

    if not room:
        return {"error": "Room not found"}

    project = room.get("project")
    if not isinstance(project, dict) or not project:
        return {"error": "Project not found"}

    tasks = project.get("tasks", {})
    if not isinstance(tasks, dict):
        tasks = {}

    payload = _build_task_payload(task_data)
    if not payload:
        return {"error": "Task title is required"}

    new_id = _next_task_id(tasks)
    tasks[new_id] = payload

    project["tasks"] = tasks
    save_rooms(rooms)

    return {"success": True, "task_id": new_id, "task": payload}


def delete_task(room_id, task_id):
    rooms = load_rooms()
    room = rooms.get(room_id)

    if not room:
        return {"error": "Room not found"}

    project = room.get("project", {})
    tasks = project.get("tasks", {})
    if not isinstance(tasks, dict):
        return {"error": "Task not found"}

    existing_key = _find_task_key(tasks, task_id)
    if not existing_key:
        return {"error": "Task not found"}

    del tasks[existing_key]

    task_map = project.get("task_tech_map", {})
    if isinstance(task_map, dict):
        task_map.pop(existing_key, None)

    completed_tasks = room.get("completed_tasks", [])
    if isinstance(completed_tasks, list):
        room["completed_tasks"] = [
            item for item in completed_tasks if str(item).lower() != str(existing_key).lower()
        ]

    save_rooms(rooms)
    return {"success": True, "deleted_task_id": existing_key}


def edit_task(room_id, task_id, task_data):
    rooms = load_rooms()
    room = rooms.get(room_id)

    if not room:
        return {"error": "Room not found"}

    project = room.get("project", {})
    tasks = project.get("tasks", {})
    if not isinstance(tasks, dict):
        return {"error": "Task not found"}

    existing_key = _find_task_key(tasks, task_id)
    if not existing_key:
        return {"error": "Task not found"}

    existing_entry = tasks.get(existing_key)
    existing_title = ""
    if isinstance(existing_entry, dict):
        existing_title = str(existing_entry.get("title", "")).strip()
    elif isinstance(existing_entry, str):
        existing_title = existing_entry.strip()

    if isinstance(task_data, str):
        task_data = {"title": task_data}

    if not isinstance(task_data, dict):
        return {"error": "Invalid task payload"}

    title = str(task_data.get("title", existing_title)).strip()
    if not title:
        return {"error": "Task title is required"}

    updated_task = {
        "title": title,
        "description": str(task_data.get("description", "")).strip() or title
    }

    depends_on = task_data.get("depends_on")
    if depends_on:
        updated_task["depends_on"] = depends_on
    elif isinstance(existing_entry, dict) and existing_entry.get("depends_on"):
        updated_task["depends_on"] = existing_entry.get("depends_on")

    keywords = task_data.get("keywords")
    if isinstance(keywords, list):
        updated_task["keywords"] = keywords
    elif isinstance(existing_entry, dict) and isinstance(existing_entry.get("keywords"), list):
        updated_task["keywords"] = existing_entry.get("keywords")

    tasks[existing_key] = updated_task

    save_rooms(rooms)
    return {"success": True, "task_id": existing_key, "task": updated_task}
