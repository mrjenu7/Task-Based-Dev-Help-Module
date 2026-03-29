from .context_service import load_rooms, save_rooms
from fastapi import Request

async def update_room(room_id: str, request: Request):
    rooms = load_rooms()
    body = await request.json()

    if room_id not in rooms:
        return {"error": "Room not found"}

    rooms[room_id]["room_name"] = body.get("room_name", rooms[room_id]["room_name"])

    save_rooms(rooms)
    return {"message": "Room updated"}

async def delete_room(room_id: str):
    rooms = load_rooms()

    if room_id not in rooms:
        return {"error": "Room not found"}

    del rooms[room_id]

    save_rooms(rooms)
    return {"message": "Room deleted"}