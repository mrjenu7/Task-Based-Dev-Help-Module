from datetime import date
from services.context_service import load_rooms, save_rooms

def _parse_date(value):
    if not value:
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except Exception:
        return None

def _normalize_tasks(tasks):
    if tasks is None:
        return []
    if isinstance(tasks, list):
        return [str(t).strip() for t in tasks if str(t).strip()]
    if isinstance(tasks, dict):
        return [str(t).strip() for t in tasks.values() if str(t).strip()]
    if isinstance(tasks, str):
        return [tasks.strip()] if tasks.strip() else []
    return []

def _normalize_tech_stack(tech_stack):
    if not isinstance(tech_stack, dict):
        return {}
    normalized = {}
    for key, value in tech_stack.items():
        if not str(key).strip():
            continue
        items = _normalize_tech_items(value)
        if items:
            normalized[str(key).strip()] = items
    return normalized

def _normalize_project_data(project_data):
    if not isinstance(project_data, dict):
        return None, "Project data must be an object"

    project_name = str(project_data.get("project_name", "")).strip()
    description = str(project_data.get("description", "")).strip()

    start_raw = project_data.get("start_date")
    end_raw = project_data.get("end_date")
    start_date = _parse_date(start_raw)
    end_date = _parse_date(end_raw)

    if start_raw and not start_date:
        return None, "start_date must be ISO format (YYYY-MM-DD)"
    if end_raw and not end_date:
        return None, "end_date must be ISO format (YYYY-MM-DD)"
    if start_date and end_date and start_date > end_date:
        return None, "start_date must be before or equal to end_date"

    tasks = _normalize_tasks(project_data.get("tasks"))
    tech_stack = _normalize_tech_stack(project_data.get("tech_stack", {}))

    normalized = {
        "project_name": project_name,
        "description": description,
        "start_date": start_date.isoformat() if start_date else "",
        "end_date": end_date.isoformat() if end_date else "",
        "tasks": tasks,
        "tech_stack": tech_stack,
    }

    for key, value in project_data.items():
        if key not in normalized:
            normalized[key] = value

    return normalized, None

def add_project(room_id, project_data):
    rooms = load_rooms()
    room = rooms.get(room_id)

    if not room:
        return {"error": "Room not found"}

    normalized, error = _normalize_project_data(project_data)
    if error:
        return {"error": error}

    room["project"] = normalized
    save_rooms(rooms)

    return {"success": True, "project": normalized}

def edit_project(room_id, project_data):
    rooms = load_rooms()
    room = rooms.get(room_id)

    if not room:
        return {"error": "Room not found"}

    if "project" not in room:
        return {"error": "No project found"}

    normalized, error = _normalize_project_data({**room["project"], **project_data})
    if error:
        return {"error": error}

    room["project"] = normalized
    save_rooms(rooms)

    return {"success": True, "project": room["project"]}

def delete_project(room_id):
    rooms = load_rooms()
    room = rooms.get(room_id)

    if not room:
        return {"error": "Room not found"}

    room["project"] = {}
    save_rooms(rooms)

    return {"success": True}


def _normalize_tech_items(items):
    if items is None:
        return []
    if isinstance(items, str):
        items = [items]
    if not isinstance(items, list):
        return []

    cleaned = []
    for item in items:
        value = str(item).strip()
        if value:
            cleaned.append(value)
    return cleaned


def add_tech_stack(room_id, category, items):
    rooms = load_rooms()
    room = rooms.get(room_id)

    if not room:
        return {"error": "Room not found"}

    project = room.get("project")
    if not isinstance(project, dict) or not project:
        return {"error": "Project not found"}

    category = str(category or "").strip()
    if not category:
        return {"error": "Category is required"}

    tech_stack = project.get("tech_stack")
    if not isinstance(tech_stack, dict):
        tech_stack = {}
        project["tech_stack"] = tech_stack

    new_items = _normalize_tech_items(items)
    if not new_items:
        return {"error": "At least one tech item is required"}

    existing = tech_stack.get(category, [])
    if not isinstance(existing, list):
        existing = []

    existing_set = {str(item).strip() for item in existing if str(item).strip()}
    for item in new_items:
        if item not in existing_set:
            existing.append(item)
            existing_set.add(item)

    tech_stack[category] = existing
    save_rooms(rooms)

    return {"success": True, "tech_stack": tech_stack}


def remove_tech_item(room_id, category, item):
    rooms = load_rooms()
    room = rooms.get(room_id)

    if not room:
        return {"error": "Room not found"}

    project = room.get("project", {})
    tech_stack = project.get("tech_stack", {})
    if not isinstance(tech_stack, dict):
        return {"error": "Tech stack not found"}

    category_key = None
    for key in tech_stack.keys():
        if str(key).strip().lower() == str(category).strip().lower():
            category_key = key
            break

    if not category_key:
        return {"error": "Category not found"}

    items = tech_stack.get(category_key, [])
    if not isinstance(items, list):
        return {"error": "Category items invalid"}

    target = str(item).strip().lower()
    updated = [value for value in items if str(value).strip().lower() != target]

    if len(updated) == len(items):
        return {"error": "Item not found"}

    if updated:
        tech_stack[category_key] = updated
    else:
        tech_stack.pop(category_key, None)

    save_rooms(rooms)
    return {"success": True, "tech_stack": tech_stack}


def delete_tech_category(room_id, category):
    rooms = load_rooms()
    room = rooms.get(room_id)

    if not room:
        return {"error": "Room not found"}

    project = room.get("project", {})
    tech_stack = project.get("tech_stack", {})
    if not isinstance(tech_stack, dict):
        return {"error": "Tech stack not found"}

    category_key = None
    for key in tech_stack.keys():
        if str(key).strip().lower() == str(category).strip().lower():
            category_key = key
            break

    if not category_key:
        return {"error": "Category not found"}

    tech_stack.pop(category_key, None)
    save_rooms(rooms)

    return {"success": True, "tech_stack": tech_stack}
