import React, { useEffect, useRef, useState } from "react";
import { API_BASE, WS_BASE, apiFetch } from "./api";
import "./App.css";

export default function App() {
  const [username, setUsername] = useState("");
  const [loggedIn, setLoggedIn] = useState(false);

  const [rooms, setRooms] = useState([]);
  const [newRoomName, setNewRoomName] = useState("");
  const [currentRoom, setCurrentRoom] = useState(null);

  const [messages, setMessages] = useState([]);
  const [text, setText] = useState("");
  const [editingMsg, setEditingMsg] = useState(null);

  const [users, setUsers] = useState([]);
  const [typingUsers, setTypingUsers] = useState([]);

  const wsRef = useRef(null);
  const bottomRef = useRef(null);
  const typingTimeout = useRef(null);

  const handleLogin = async (e) => {
    e.preventDefault();
    const name = username.trim();
    if (!name) return;
    await apiFetch("/api/users", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: name }),
    });
    setUsername(name);
    setLoggedIn(true);
    loadRooms();
    loadUsers();
  };

  const loadRooms = async () => {
    const data = await apiFetch("/api/rooms");
    setRooms(data);
  };

  const loadUsers = async () => {
    const data = await apiFetch("/api/users");
    setUsers(data);
  };


  const createRoom = async (e) => {
    e.preventDefault();
    if (!newRoomName.trim()) return;
    const room = await apiFetch("/api/rooms", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: newRoomName.trim(), username }),
    });
    setNewRoomName("");
    await loadRooms();
    enterRoom(room);
  };

 
  const enterRoom = async (room) => {
    await apiFetch(`/api/rooms/${room.id}/join`, {
      method: "POST",
      body: new URLSearchParams({ username }),
    });
    setCurrentRoom(room);
    setMessages([]);
    setTypingUsers([]);

   
    const history = await apiFetch(`/api/rooms/${room.id}/messages?limit=50&offset=0`);
    setMessages(history);

    if (wsRef.current) wsRef.current.close();
    const ws = new WebSocket(
      `${WS_BASE}/ws/${room.id}?username=${encodeURIComponent(username)}`
    );
    wsRef.current = ws;

    ws.onmessage = (event) => {
      const payload = JSON.parse(event.data);
      if (payload.type === "new_message") {
        setMessages((prev) => [...prev, payload.message]);
      } else if (payload.type === "message_edited" || payload.type === "message_deleted") {
        setMessages((prev) =>
          prev.map((m) => (m.id === payload.message.id ? payload.message : m))
        );
      } else if (payload.type === "typing") {
        setTypingUsers(payload.users.filter((u) => u !== username));
      }
    };
  };


  const leaveRoom = async () => {
    if (!currentRoom) return;
    await apiFetch(`/api/rooms/${currentRoom.id}/leave`, {
      method: "POST",
      body: new URLSearchParams({ username }),
    });
    if (wsRef.current) wsRef.current.close();
    setCurrentRoom(null);
    setMessages([]);
    loadRooms();
  };


  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, typingUsers]);

 
  const sendMessage = (e) => {
    e.preventDefault();
    if (!text.trim() || !wsRef.current) return;
    wsRef.current.send(JSON.stringify({ type: "message", content: text }));
    setText("");
    sendTyping(false);
  };


  const sendTyping = (isTyping) => {
    if (!wsRef.current || wsRef.current.readyState !== 1) return;
    wsRef.current.send(JSON.stringify({ type: "typing", is_typing: isTyping }));
  };

  const handleInputChange = (val) => {
    setText(val);
    sendTyping(true);
    clearTimeout(typingTimeout.current);
    typingTimeout.current = setTimeout(() => sendTyping(false), 1500);
  };


  const handleFileUpload = async (e) => {
    const file = e.target.files[0];
    if (!file || !currentRoom) return;
    const formData = new FormData();
    formData.append("username", username);
    formData.append("file", file);
    try {
      await apiFetch(`/api/rooms/${currentRoom.id}/upload`, {
        method: "POST",
        body: formData,
      });
    } catch (err) {
      alert(err.message);
    }
    e.target.value = "";
  };


  const startEdit = (msg) => {
    setEditingMsg(msg);
    setText(msg.content);
  };

  const saveEdit = async (e) => {
    e.preventDefault();
    if (!editingMsg) return;
    await apiFetch(`/api/messages/${editingMsg.id}`, {
      method: "PUT",
      body: new URLSearchParams({ username, content: text }),
    });
    setEditingMsg(null);
    setText("");
  };

  
  const deleteMessage = async (msgId) => {
    await apiFetch(`/api/messages/${msgId}`, {
      method: "DELETE",
      body: new URLSearchParams({ username }),
    });
  };

  if (!loggedIn) {
    return (
      <div className="login-box">
        <h2>Live Chat</h2>
        <form onSubmit={handleLogin} className="login-form">
          <input
            placeholder="Введите ваше имя"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
          <button type="submit">Войти</button>
        </form>
      </div>
    );
  }

  return (
    <div className="chat-layout">
     
     <aside className="sidebar">
        <h3>Вы: {username}</h3>
        <form onSubmit={createRoom} className="room-form">
          <input
            placeholder="Новая комната"
            value={newRoomName}
            onChange={(e) => setNewRoomName(e.target.value)}
          />
          <button type="submit">Создать</button>
        </form>
        <h4>Комнаты</h4>
        <ul>
          {rooms.map((r) => (
            <li
              key={r.id}
              className={currentRoom?.id === r.id ? "active" : ""}
              onClick={() => enterRoom(r)}
            >
              # {r.name} ({r.members.length})
            </li>
          ))}
        </ul>
        <h4>Пользователи онлайн</h4>
        <ul>
          {users.map((u) => (
            <li key={u.id}>{u.username}</li>
          ))}
        </ul>
      </aside>

  
      <main className="chat-main">
        {currentRoom ? (
          <>
            <header className="chat-header">
              <div>
                <strong># {currentRoom.name}</strong>{" "}
                <small>({currentRoom.members.join(", ")})</small>
              </div>
              <button className="ghost" onClick={leaveRoom}>Выйти</button>
            </header>

            <div className="messages">
              {messages.map((m) => (
                <div key={m.id} className={`msg ${m.username === username ? "own" : ""}`}>
                  <div className="msg-meta">
                    <b>{m.username}</b>{" "}
                    <span>{new Date(m.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span>
                    {m.is_edited && <i> (изменено)</i>}
                  </div>

                  {m.is_deleted ? (
                    <div className="deleted">Сообщение удалено</div>
                  ) : (
                    <>
                      {m.content && <div className="msg-text">{m.content}</div>}
                      {m.file && (
                        <div className="file-box">
                          {m.file.content_type.startsWith("image/") ? (
                            <img
                              src={`${API_BASE}${m.file.url}`}
                              alt={m.file.original_name}
                              className="preview"
                            />
                          ) : (
                            <span>Файл: {m.file.original_name}</span>
                          )}
                          <a href={`${API_BASE}${m.file.url}`} download>
                            Скачать ({(m.file.size / 1024).toFixed(1)} КБ)
                          </a>
                        </div>
                      )}
                    </>
                  )}

                  {m.username === username && !m.is_deleted && (
                    <div className="msg-actions">
                      {!m.file && (
                        <button onClick={() => startEdit(m)}>Изменить</button>
                      )}
                      <button onClick={() => deleteMessage(m.id)}>Удалить</button>
                    </div>
                  )}
                </div>
              ))}
              <div ref={bottomRef} />
            </div>

            {typingUsers.length > 0 && (
              <div className="typing-indicator">
                Печатает: {typingUsers.join(", ")}...
              </div>
            )}

            <form className="chat-input" onSubmit={editingMsg ? saveEdit : sendMessage}>
              <input
                value={text}
                onChange={(e) => handleInputChange(e.target.value)}
                placeholder={editingMsg ? "Редактировать сообщение..." : "Написать сообщение..."}
              />
              {editingMsg && (
                <button type="button" className="ghost" onClick={() => { setEditingMsg(null); setText(""); }}>
                  Отмена
                </button>
              )}
              <label className="attach">
                Файл
                <input type="file" hidden onChange={handleFileUpload} />
              </label>
              <button type="submit">{editingMsg ? "Сохранить" : "Отправить"}</button>
            </form>
          </>
        ) : (
          <div className="placeholder">Выберите или создайте комнату</div>
        )}
      </main>
    </div>
  );
}