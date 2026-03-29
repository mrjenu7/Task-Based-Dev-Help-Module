import json
import re
import os
import time

def load_project():
    project_file = os.path.join(BASE_DIR, "data", "project.json")
    if not os.path.exists(project_file):
        return {}

    try:
        with open(project_file) as f:
            return json.load(f)
    except Exception as e:
        print(f"Failed to read project.json: {e}")
        return {}


def load_all_tasks():
    tasks_file = os.path.join(BASE_DIR, "data", "tasks.json")
    if not os.path.exists(tasks_file):
        return []

    try:
        with open(tasks_file, "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"Failed to read tasks.json: {e}")
        return []


def _build_task_from_project(task_id, task_entry):
    if isinstance(task_entry, dict):
        title = str(task_entry.get("title", "")).strip() or task_id
        description = str(task_entry.get("description", "")).strip() or title
        keywords = task_entry.get("keywords", [])
        if not isinstance(keywords, list):
            keywords = [str(keywords)]

        task = {
            "task_id": task_id,
            "title": title,
            "description": description,
            "keywords": keywords
        }

        depends_on = task_entry.get("depends_on")
        if depends_on:
            task["depends_on"] = depends_on

        return task

    if isinstance(task_entry, str):
        title = task_entry.strip() or task_id
        return {
            "task_id": task_id,
            "title": title,
            "description": title,
            "keywords": [task_id.lower(), title.lower()]
        }

    return None


def _merge_task_with_static(task):
    if not task or not isinstance(task, dict):
        return task

    if task.get("depends_on") and task.get("description") and task.get("keywords"):
        return task

    static_tasks = load_all_tasks()
    task_id = str(task.get("task_id", "")).strip().lower()
    if not task_id:
        return task

    static_match = next(
        (t for t in static_tasks if str(t.get("task_id", "")).strip().lower() == task_id),
        None
    )
    if not static_match:
        return task

    for key in ["title", "description", "keywords", "depends_on"]:
        if not task.get(key) and static_match.get(key):
            task[key] = static_match.get(key)

    return task


def load_task(user_message, room=None):
    user_message = user_message.lower()
    match = re.search(r"task\d+", user_message)
    if not match:
        return None

    task_id = match.group()

    if room:
        room_tasks = room.get("project", {}).get("tasks", {})
        if isinstance(room_tasks, dict):
            for room_task_id, room_task_entry in room_tasks.items():
                if str(room_task_id).lower() == task_id:
                    room_task = _build_task_from_project(str(room_task_id), room_task_entry)
                    return _merge_task_with_static(room_task)
        if isinstance(room_tasks, list):
            for index, entry in enumerate(room_tasks, start=1):
                room_task_id = f"task{index}"
                if room_task_id.lower() == task_id:
                    room_task = _build_task_from_project(room_task_id, entry)
                    return _merge_task_with_static(room_task)

    tasks = load_all_tasks()
    for task in tasks:
        if str(task.get("task_id", "")).lower() == task_id:
            return task

    return None


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOMS_FILE = os.path.join(BASE_DIR, "services", "rooms.json")


def load_rooms():
    if not os.path.exists(ROOMS_FILE):
        return {}

    with open(ROOMS_FILE, "r") as f:
        return json.load(f)


def create_room(room_id=None, project_data=None, room_name=None):
    rooms = load_rooms()

    if not room_id:
        room_id = f"room_{int(time.time() * 1000)}"

    if room_id in rooms:
        return rooms

    project = project_data if project_data is not None else load_project()  # Load global project if none provided

    rooms[room_id] = {
        "room_name": room_name or "New Room",
        "project": project,
        "completed_tasks": [],
        "chats": [],
        "current_chat_id": None
    }

    save_rooms(rooms)
    return rooms


def save_rooms(data):
    with open(ROOMS_FILE, "w") as f:
        json.dump(data, f, indent=2)
