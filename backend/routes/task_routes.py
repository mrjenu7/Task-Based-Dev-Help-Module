from fastapi import APIRouter
from services.task_service import add_task, delete_task, edit_task

router = APIRouter(prefix="/task", tags=["Task"])


@router.post("/{room_id}")
def create_task(room_id: str, data: dict):
    return add_task(room_id, data)


@router.delete("/{room_id}/{task_id}")
def remove_task(room_id: str, task_id: str):
    return delete_task(room_id, task_id)


@router.put("/{room_id}/{task_id}")
def update_task(room_id: str, task_id: str, data: dict):
    return edit_task(room_id, task_id, data)
