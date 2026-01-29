# En enkel FastAPI websocket-backend som använder OpenAI ChatCompletion (synkront anrop via asyncio.to_thread)
# OBS: Sätt miljövariabeln OPENAI_API_KEY innan du kör, eller använd annan LLM-klient.
import os
import asyncio
from typing import List
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import openai

app = FastAPI()
openai.api_key = os.environ.get("OPENAI_API_KEY")

class ConnectionManager:
    def __init__(self):
        self.active: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active:
            self.active.remove(websocket)

    async def send_json(self, websocket: WebSocket, data):
        await websocket.send_json(data)

manager = ConnectionManager()

@app.websocket("/ws/chat")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        history = [{"role": "system", "content": "Du är en hjälpsam AI som pratar svenska."}]
        while True:
            data = await websocket.receive_json()
            user_text = data.get("text", "").strip()
            if not user_text:
                continue

            # Lägg till användartext i konversationen
            history.append({"role": "user", "content": user_text})
            await manager.send_json(websocket, {"role": "assistant", "delta": "[skrivs...]"} )

            # Anropa OpenAI (eller annan provider). Anpassa model-namn efter vad du har tillgång till.
            try:
                completion = await asyncio.to_thread(
                    openai.ChatCompletion.create,
                    model="gpt-3.5-turbo",
                    messages=history,
                    max_tokens=512,
                    temperature=0.8,
                    stream=False
                )
                assistant_text = completion["choices"][0]["message"]["content"]
            except Exception as e:
                assistant_text = f"Fel vid anrop till LLM: {e}"

            history.append({"role": "assistant", "content": assistant_text})
            await manager.send_json(websocket, {"role": "assistant", "delta": assistant_text})

    except WebSocketDisconnect:
        manager.disconnect(websocket)
