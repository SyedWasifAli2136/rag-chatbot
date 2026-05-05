from fastapi import FastAPI, WebSocket, WebSocketDisconnect, File, UploadFile, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from chatbot import TafsolChatbot
import os
import uuid
import asyncio
import json
import base64

app = FastAPI()

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

chatbot = TafsolChatbot()

# Request model for text chat
class ChatRequest(BaseModel):
    message: str

# Response model
class ChatResponse(BaseModel):
    response: str

@app.get("/", response_class=HTMLResponse)
async def serve_index():
    """Serve the index.html file"""
    try:
        with open("index.html", "r", encoding="utf-8") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="index.html not found")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "online", "service": "Tafsol AI Chatbot"}

@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Text chat endpoint"""
    try:
        response = chatbot.chat(request.message)
        return ChatResponse(response=response)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/voice-chat")
async def voice_chat(audio: UploadFile = File(...)):
    """Voice chat endpoint - returns audio response"""
    temp_input = None
    temp_output = None
    
    try:
        temp_input = f"temp_input_{uuid.uuid4()}.mp3"
        with open(temp_input, "wb") as f:
            f.write(await audio.read())
        
        text = chatbot.voice_to_text(temp_input)
        response_text = chatbot.chat(text)
        temp_output = f"temp_output_{uuid.uuid4()}.mp3"
        chatbot.text_to_voice(response_text, temp_output)
        
        os.remove(temp_input)
        temp_input = None
        
        async def cleanup():
            await asyncio.sleep(1)
            if os.path.exists(temp_output):
                os.remove(temp_output)
        
        asyncio.create_task(cleanup())
        
        return FileResponse(
            temp_output, 
            media_type="audio/mpeg",
            filename="response.mp3"
        )
        
    except Exception as e:
        if temp_input and os.path.exists(temp_input):
            os.remove(temp_input)
        if temp_output and os.path.exists(temp_output):
            os.remove(temp_output)
        raise HTTPException(status_code=500, detail=str(e))

# WebSocket endpoint for real-time chat with STREAMING
@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """WebSocket endpoint for STREAMING real-time text chat"""
    await websocket.accept()
    
    try:
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            if message_data.get("type") == "text":
                user_message = message_data.get("message", "")
                
                await websocket.send_json({
                    "type": "status",
                    "message": "processing"
                })
                
                # STREAMING: Send tokens as they arrive
                full_response = ""
                for token in chatbot.chat_stream(user_message):
                    full_response += token
                    await websocket.send_json({
                        "type": "token",
                        "content": token
                    })
                    await asyncio.sleep(0.01)  # Small delay for smooth streaming
                
                # Send done signal
                await websocket.send_json({
                    "type": "done"
                })
                
    except WebSocketDisconnect:
        print("Client disconnected")
    except Exception as e:
        await websocket.send_json({
            "type": "error",
            "message": str(e)
        })

# WebSocket endpoint for voice chat
@app.websocket("/ws/voice")
async def websocket_voice(websocket: WebSocket):
    """WebSocket endpoint for real-time voice chat"""
    await websocket.accept()
    temp_input = None
    temp_output = None
    
    try:
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            if message_data.get("type") == "voice":
                audio_base64 = message_data.get("audio", "")
                audio_bytes = base64.b64decode(audio_base64)
                
                temp_input = f"temp_input_{uuid.uuid4()}.mp3"
                with open(temp_input, "wb") as f:
                    f.write(audio_bytes)
                
                text = chatbot.voice_to_text(temp_input)
                
                await websocket.send_json({
                    "type": "transcription",
                    "text": text
                })
                
                await websocket.send_json({
                    "type": "status",
                    "message": "processing"
                })
                
                # CHUNKED STREAMING: Process response in chunks for parallel audio/text
                full_response = ""
                chunk_size = 20  # Words per audio chunk
                current_chunk = ""
                word_count = 0
                
                for token in chatbot.chat_stream(text):
                    full_response += token
                    current_chunk += token
                    
                    # Send text token immediately
                    await websocket.send_json({
                        "type": "token",
                        "content": token
                    })
                    await asyncio.sleep(0.01)
                    
                    # Count words (rough estimation)
                    if token.strip():
                        word_count += len(token.split())
                    
                    # Generate audio chunk when we have enough words
                    if word_count >= chunk_size:
                        chunk_output = f"temp_chunk_{uuid.uuid4()}.mp3"
                        chatbot.text_to_voice(current_chunk.strip(), chunk_output)
                        
                        with open(chunk_output, "rb") as f:
                            audio_chunk = base64.b64encode(f.read()).decode('utf-8')
                        
                        await websocket.send_json({
                            "type": "audio_chunk",
                            "audio": audio_chunk
                        })
                        
                        os.remove(chunk_output)
                        current_chunk = ""
                        word_count = 0
                
                # Send remaining chunk if any
                if current_chunk.strip():
                    chunk_output = f"temp_chunk_{uuid.uuid4()}.mp3"
                    chatbot.text_to_voice(current_chunk.strip(), chunk_output)
                    
                    with open(chunk_output, "rb") as f:
                        audio_chunk = base64.b64encode(f.read()).decode('utf-8')
                    
                    await websocket.send_json({
                        "type": "audio_chunk",
                        "audio": audio_chunk
                    })
                    
                    os.remove(chunk_output)
                
                await websocket.send_json({
                    "type": "audio_complete"
                })
                
                if temp_input and os.path.exists(temp_input):
                    os.remove(temp_input)
                    temp_input = None
                if temp_output and os.path.exists(temp_output):
                    os.remove(temp_output)
                    temp_output = None
                
    except WebSocketDisconnect:
        print("Client disconnected from voice chat")
    except Exception as e:
        await websocket.send_json({
            "type": "error",
            "message": str(e)
        })
    finally:
        if temp_input and os.path.exists(temp_input):
            os.remove(temp_input)
        if temp_output and os.path.exists(temp_output):
            os.remove(temp_output)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)