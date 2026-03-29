import sys
import os
from dotenv import load_dotenv

# Load .env from backend directory
backend_dir = os.path.dirname(os.path.abspath(__file__))
env_path = os.path.join(backend_dir, ".env")
load_dotenv(env_path)

sys.path.insert(0, backend_dir)

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from routes.chat import router as chat_router
from routes.task_routes import router as task_router
from services.chat_service import (
    get_chat_history,
    get_all_rooms,
    get_chat_list,
    switch_chat,
    create_new_chat,
    delete_chat
)
from services.room_service import update_room, delete_room
from services.context_service import create_room, load_rooms
from services.project_service import (
    add_project,
    edit_project,
    delete_project,
    add_tech_stack,
    remove_tech_item,
    delete_tech_category
)
app = FastAPI()

origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    allow_origins=["*"],
)


@app.get("/")
def home():
    return {"message": "AI Dev Assistant is running"}


@app.get("/chats/{room_id}")
async def fetch_chat_list(room_id: str):
    return get_chat_list(room_id)


@app.get("/switch-chat/{room_id}/{chat_id}")
async def switch_chat_api(room_id: str, chat_id: str):
    return switch_chat(room_id, chat_id)


@app.post("/new-chat/{room_id}")
async def new_chat(room_id: str):
    rooms = load_rooms()
    room = rooms.get(room_id)

    if not room:
        return {"error": "Room not found"}

    chat_id = create_new_chat(room, rooms)
    return {"chat_id": chat_id}

@app.delete("/delete-chat/{room_id}/{chat_id}")
async def delete_chat_api(room_id: str, chat_id: str):
    result = delete_chat(room_id, chat_id)
    return result

@app.get("/history/{room_id}")
async def history(room_id: str):
    return await get_chat_history(room_id)


@app.get("/rooms")
async def rooms():
    return await get_all_rooms()


@app.get("/projects")
async def projects():
    rooms = load_rooms()
    result = []
    for room_id, room_data in rooms.items():
        project = room_data.get("project") or {}
        project_name = project.get("project_name") or room_data.get("room_name", "Untitled Project")
        result.append({
            "id": room_id,
            "title": project_name
        })
    return result


@app.post("/create-room")
async def create_new_room(request: Request):
    body = await request.json()

    room_id = body.get("room_id")
    project = body.get("project")
    room_name = body.get("room_name")
    rooms = create_room(room_id, project, room_name)

    # Find the newly created room ID
    if not room_id:
        # If no room_id was provided, find the most recently created room
        # This is a simple approach - in production you'd want a better way
        room_id = max(rooms.keys(), key=lambda x: int(x.split('_')[1]) if '_' in x and x.split('_')[1].isdigit() else 0)

    return {"message": "Room created", "room_id": room_id}

@app.put("/update-room/{room_id}")
async def update_room_api(room_id: str, request: Request):
    result = await update_room(room_id, request)
    return result

@app.delete("/delete-room/{room_id}")
async def delete_room_api(room_id: str):
    result = await delete_room(room_id)
    return result


@app.get("/project/{room_id}")
async def get_project(room_id: str):
    if not room_id or room_id == "null":
        return None

    rooms = load_rooms()
    room = rooms.get(room_id)

    if not room:
        return None

    return room.get("project")

@app.post("/project/{room_id}")
def create_project_api(room_id: str, project: dict):
    return add_project(room_id, project)


@app.put("/project/{room_id}")
def update_project_api(room_id: str, project: dict):
    return edit_project(room_id, project)


@app.delete("/project/{room_id}")
def delete_project_api(room_id: str):
    return delete_project(room_id)


@app.post("/project/{room_id}/tech-stack")
async def add_tech_stack_api(room_id: str, request: Request):
    body = await request.json()
    category = body.get("category")
    items = body.get("items") or body.get("item")
    return add_tech_stack(room_id, category, items)


@app.delete("/project/{room_id}/tech-stack/{category}")
def delete_tech_category_api(room_id: str, category: str):
    return delete_tech_category(room_id, category)


@app.delete("/project/{room_id}/tech-stack/{category}/{item}")
def delete_tech_item_api(room_id: str, category: str, item: str):
    return remove_tech_item(room_id, category, item)


app.include_router(chat_router, prefix="/chat")
app.include_router(task_router)
