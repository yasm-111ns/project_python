import os
import shutil
import uuid
from typing import Dict, Set, List
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import engine, Base, get_db
import models, schemas

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Live Chat API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 МБ
ALLOWED_MIME_TYPES = {
    "image/jpeg", "image/png", "image/gif", "image/webp",
    "application/pdf", "text/plain", "application/zip"
}


class ConnectionManager:
    def __init__(self):
        self.rooms: Dict[int, Set[WebSocket]] = {}
        self.typing: Dict[int, Set[str]] = {}

    async def connect(self, room_id: int, ws: WebSocket):
        await ws.accept()
        self.rooms.setdefault(room_id, set()).add(ws)

    def disconnect(self, room_id: int, ws: WebSocket):
        if room_id in self.rooms:
            self.rooms[room_id].discard(ws)

    async def broadcast(self, room_id: int, payload: dict):
        dead = []
        for ws in self.rooms.get(room_id, set()):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(room_id, ws)

    async def broadcast_typing(self, room_id: int):
        users = list(self.typing.get(room_id, set()))
        await self.broadcast(room_id, {"type": "typing", "users": users})

manager = ConnectionManager()

def get_or_create_user(db: Session, username: str) -> models.User:
    user = db.query(models.User).filter(models.User.username == username).first()
    if not user:
        user = models.User(username=username)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user

def serialize_message(msg: models.Message) -> dict:
    file_data = None
    if msg.file:
        file_data = {
            "id": msg.file.id,
            "original_name": msg.file.original_name,
            "content_type": msg.file.content_type,
            "size": msg.file.size,
            "url": f"/api/files/{msg.file.id}"
        }
    return {
        "id": msg.id,
        "room_id": msg.room_id,
        "user_id": msg.user_id,
        "username": msg.user.username,
        "content": "" if msg.is_deleted else msg.content,
        "created_at": msg.created_at.isoformat(),
        "is_edited": bool(msg.is_edited),
        "is_deleted": bool(msg.is_deleted),
        "file": None if msg.is_deleted else file_data
    }


@app.post("/api/users", response_model=schemas.UserOut)
def create_user(data: schemas.UserCreate, db: Session = Depends(get_db)):
    return get_or_create_user(db, data.username.strip())

@app.get("/api/users", response_model=List[schemas.UserOut])
def list_users(db: Session = Depends(get_db)):
    return db.query(models.User).all()

@app.post("/api/rooms", response_model=schemas.RoomOut)
def create_room(data: schemas.RoomCreate, db: Session = Depends(get_db)):
    name = data.name.strip()
    if not name:
        raise HTTPException(400, "Пустое имя комнаты")
    room = db.query(models.Room).filter(models.Room.name == name).first()
    if not room:
        room = models.Room(name=name)
        db.add(room)
        db.commit()
        db.refresh(room)
    user = get_or_create_user(db, data.username)
    exists = db.query(models.RoomMember).filter_by(room_id=room.id, user_id=user.id).first()
    if not exists:
        db.add(models.RoomMember(room_id=room.id, user_id=user.id))
        db.commit()
    return schemas.RoomOut(
        id=room.id,
        name=room.name,
        members=[m.user.username for m in room.members]
    )

@app.get("/api/rooms", response_model=List[schemas.RoomOut])
def list_rooms(db: Session = Depends(get_db)):
    rooms = db.query(models.Room).all()
    return [
        schemas.RoomOut(
            id=r.id,
            name=r.name,
            members=[m.user.username for m in r.members]
        )
        for r in rooms
    ]

@app.post("/api/rooms/{room_id}/join")
def join_room(room_id: int, username: str = Form(...), db: Session = Depends(get_db)):
    room = db.query(models.Room).get(room_id)
    if not room:
        raise HTTPException(404, "Комната не найдена")
    user = get_or_create_user(db, username)
    exists = db.query(models.RoomMember).filter_by(room_id=room_id, user_id=user.id).first()
    if not exists:
        db.add(models.RoomMember(room_id=room_id, user_id=user.id))
        db.commit()
    return {"status": "joined"}

@app.post("/api/rooms/{room_id}/leave")
def leave_room(room_id: int, username: str = Form(...), db: Session = Depends(get_db)):
    user = db.query(models.User).filter_by(username=username).first()
    if user:
        db.query(models.RoomMember).filter_by(room_id=room_id, user_id=user.id).delete()
        db.commit()
    return {"status": "left"}

@app.get("/api/rooms/{room_id}/messages", response_model=List[schemas.MessageOut])
def get_messages(room_id: int, limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    msgs = (
        db.query(models.Message)
        .filter(models.Message.room_id == room_id)
        .order_by(models.Message.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    msgs.reverse()
    result = []
    for m in msgs:
        data = serialize_message(m)
        result.append(data)
    return result

@app.post("/api/rooms/{room_id}/messages")
def send_text_message(room_id: int, username: str = Form(...), content: str = Form(...), db: Session = Depends(get_db)):
    user = get_or_create_user(db, username)
    msg = models.Message(room_id=room_id, user_id=user.id, content=content)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return serialize_message(msg)

@app.put("/api/messages/{message_id}")
async def edit_message(message_id: int, username: str = Form(...), content: str = Form(...), db: Session = Depends(get_db)):
    msg = db.query(models.Message).get(message_id)
    if not msg or msg.user.username != username:
        raise HTTPException(403, "Нет прав на редактирование")
    msg.content = content
    msg.is_edited = 1
    db.commit()
    db.refresh(msg)
    data = serialize_message(msg)
    await manager.broadcast(msg.room_id, {"type": "message_edited", "message": data})
    return data

@app.delete("/api/messages/{message_id}")
async def delete_message(message_id: int, username: str = Form(...), db: Session = Depends(get_db)):
    msg = db.query(models.Message).get(message_id)
    if not msg or msg.user.username != username:
        raise HTTPException(403, "Нет прав на удаление")
    msg.is_deleted = 1
    msg.content = ""
    db.commit()
    db.refresh(msg)
    data = serialize_message(msg)
    await manager.broadcast(msg.room_id, {"type": "message_deleted", "message": data})
    return data


@app.post("/api/rooms/{room_id}/upload")
async def upload_file(
    room_id: int,
    username: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(400, f"Недопустимый тип файла: {file.content_type}")

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(400, "Файл превышает 10 МБ")

    ext = os.path.splitext(file.filename)[1]
    stored_name = f"{uuid.uuid4().hex}{ext}"
    stored_path = os.path.join(UPLOAD_DIR, stored_name)
    with open(stored_path, "wb") as f:
        f.write(contents)

    user = get_or_create_user(db, username)
    msg = models.Message(room_id=room_id, user_id=user.id, content="")
    db.add(msg)
    db.commit()
    db.refresh(msg)

    attachment = models.FileAttachment(
        message_id=msg.id,
        original_name=file.filename,
        content_type=file.content_type,
        size=len(contents),
        stored_path=stored_path
    )
    db.add(attachment)
    db.commit()
    db.refresh(msg)

    data = serialize_message(msg)
    await manager.broadcast(room_id, {"type": "new_message", "message": data})
    return data

@app.get("/api/files/{file_id}")
def download_file(file_id: int, db: Session = Depends(get_db)):
    att = db.query(models.FileAttachment).get(file_id)
    if not att or not os.path.exists(att.stored_path):
        raise HTTPException(404, "Файл не найден")
    return FileResponse(
        att.stored_path,
        media_type=att.content_type,
        filename=att.original_name
    )

@app.websocket("/ws/{room_id}")
async def websocket_endpoint(websocket: WebSocket, room_id: int, username: str = "anonymous", db: Session = Depends(get_db)):
    await manager.connect(room_id, websocket)
    try:
        while True:
            data = await websocket.receive_json()
            event = data.get("type")

            if event == "typing":
                is_typing = data.get("is_typing", False)
                manager.typing.setdefault(room_id, set())
                if is_typing:
                    manager.typing[room_id].add(username)
                else:
                    manager.typing[room_id].discard(username)
                await manager.broadcast_typing(room_id)

            elif event == "message":
                content = data.get("content", "").strip()
                if not content:
                    continue
                user = get_or_create_user(db, username)
                msg = models.Message(room_id=room_id, user_id=user.id, content=content)
                db.add(msg)
                db.commit()
                db.refresh(msg)
                await manager.broadcast(room_id, {"type": "new_message", "message": serialize_message(msg)})

    except WebSocketDisconnect:
        manager.disconnect(room_id, websocket)
        if room_id in manager.typing:
            manager.typing[room_id].discard(username)
        await manager.broadcast_typing(room_id)