"""
GymApp FastAPI Server
Architecture: CQRS pattern (Commands = write, Queries = read)
Database: MS SQL on somee.com (cloud)
Gateway: All external API calls routed through this server
"""

# Imports: standard library + third-party packages for DB, AI, and web framework
import os
import json
import hashlib
from typing import Optional
from dotenv import load_dotenv

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pymssql
import anthropic
from transformers import pipeline

# Load environment variables from .env file (DB credentials, API keys)
load_dotenv()

# Hugging Face sentiment model - lazy-loaded on first use to keep startup fast
sentiment_model = None


# Lazy loader for the sentiment model - only loads on first request, then cached in memory
def get_sentiment_model():
    global sentiment_model
    if sentiment_model is None:
        sentiment_model = pipeline(
            "sentiment-analysis",
            model="distilbert-base-uncased-finetuned-sst-2-english"
        )
    return sentiment_model


# Initialize the FastAPI application
app = FastAPI(title="GymApp API", version="1.0.0")

# Enable CORS so the desktop client can talk to the server without restrictions
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# Create a fresh database connection - credentials pulled from environment variables
def get_connection():
    return pymssql.connect(
        server=os.getenv("DB_SERVER"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
        timeout=30
    )


# Hash a password using SHA-256 for secure storage in the database
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


# Initialize all database tables on startup - creates only what doesn't exist yet
def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # Users table - stores credentials with hashed passwords
    cursor.execute("""
        IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='users' AND xtype='U')
        CREATE TABLE users (
            id INT IDENTITY(1,1) PRIMARY KEY,
            username NVARCHAR(100) NOT NULL UNIQUE,
            password_hash NVARCHAR(200) NOT NULL,
            created_at DATETIME DEFAULT GETDATE()
        )
    """)

    # Workouts table - exercises stored as JSON for flexibility
    cursor.execute("""
        IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='workouts' AND xtype='U')
        CREATE TABLE workouts (
            id INT IDENTITY(1,1) PRIMARY KEY,
            user_id INT NOT NULL DEFAULT 1,
            date VARCHAR(20) NOT NULL,
            exercises NVARCHAR(MAX) NOT NULL,
            notes NVARCHAR(MAX),
            created_at DATETIME DEFAULT GETDATE()
        )
    """)
    # Migration: add user_id column to workouts if missing (for old DBs)
    cursor.execute("""
        IF NOT EXISTS (SELECT * FROM sys.columns WHERE name='user_id' AND object_id=OBJECT_ID('workouts'))
        ALTER TABLE workouts ADD user_id INT NOT NULL DEFAULT 1
    """)

    # Chats table - stores AI Coach conversations as JSON
    cursor.execute("""
        IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='chats' AND xtype='U')
        CREATE TABLE chats (
            id INT IDENTITY(1,1) PRIMARY KEY,
            user_id INT NOT NULL DEFAULT 1,
            title NVARCHAR(200) NOT NULL,
            messages NVARCHAR(MAX) NOT NULL,
            created_at DATETIME DEFAULT GETDATE()
        )
    """)
    # Migration: add user_id column to chats if missing (for old DBs)
    cursor.execute("""
        IF NOT EXISTS (SELECT * FROM sys.columns WHERE name='user_id' AND object_id=OBJECT_ID('chats'))
        ALTER TABLE chats ADD user_id INT NOT NULL DEFAULT 1
    """)

    # Events table - immutable audit log for Event Sourcing pattern
    cursor.execute("""
        IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='events' AND xtype='U')
        CREATE TABLE events (
            id INT IDENTITY(1,1) PRIMARY KEY,
            user_id INT NOT NULL,
            event_type NVARCHAR(50) NOT NULL,
            entity_type NVARCHAR(50) NOT NULL,
            entity_id INT,
            payload NVARCHAR(MAX),
            created_at DATETIME DEFAULT GETDATE()
        )
    """)
    conn.commit()
    conn.close()


# Pydantic models - automatic request validation and type checking for all endpoints
class UserRegister(BaseModel):
    username: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

class ExerciseModel(BaseModel):
    name: str
    muscle_group: str
    sets: int
    reps: int
    weight: float

class WorkoutCreate(BaseModel):
    user_id: int
    date: str
    exercises: list[ExerciseModel]
    notes: Optional[str] = ""

class WorkoutUpdate(BaseModel):
    date: str
    exercises: list[ExerciseModel]
    notes: Optional[str] = ""

class ChatCreate(BaseModel):
    user_id: int
    title: str
    messages: list[dict]

class AIRequest(BaseModel):
    workouts: list[dict]

class ChatRequest(BaseModel):
    messages: list[dict]
    workouts: list[dict]

class SentimentRequest(BaseModel):
    text: str


# AUTHENTICATION ENDPOINTS - register and login

@app.post("/auth/register", status_code=201)
def register(user: UserRegister):
    """COMMAND: Register a new user with hashed password"""
    # Validate input lengths before touching the database
    if len(user.username.strip()) < 3:
        raise HTTPException(status_code=400, detail="Username must be at least 3 characters")
    if len(user.password) < 4:
        raise HTTPException(status_code=400, detail="Password must be at least 4 characters")

    # Check that username doesn't already exist
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE username=%s", (user.username.strip(),))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=409, detail="Username already exists")

    # Hash the password and insert the new user
    pw_hash = hash_password(user.password)
    cursor.execute("INSERT INTO users (username, password_hash) VALUES (%s, %s)",
                   (user.username.strip(), pw_hash))
    conn.commit()
    cursor.execute("SELECT @@IDENTITY")
    new_id = int(cursor.fetchone()[0])
    conn.close()

    # Log the registration as an event for the audit trail
    log_event(new_id, "USER_REGISTERED", "user", new_id, {"username": user.username.strip()})
    return {"id": new_id, "username": user.username.strip(), "message": "Account created!"}


@app.post("/auth/login")
def login(user: UserLogin):
    """QUERY: Authenticate a user by checking their hashed password"""
    conn = get_connection()
    cursor = conn.cursor()
    pw_hash = hash_password(user.password)
    cursor.execute("SELECT id, username FROM users WHERE username=%s AND password_hash=%s",
                   (user.username.strip(), pw_hash))
    row = cursor.fetchone()
    conn.close()

    # Reject unknown user / wrong password with 401 (no info leak about which one failed)
    if not row:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    log_event(row[0], "USER_LOGIN", "user", row[0], {"username": row[1]})
    return {"id": row[0], "username": row[1], "message": "Login successful!"}


# WORKOUT COMMANDS - create, update, delete (write operations in CQRS)

@app.post("/workouts", status_code=201)
def create_workout(workout: WorkoutCreate):
    """COMMAND: Save a new workout for a user"""
    conn = get_connection()
    cursor = conn.cursor()
    # Serialize exercises list to JSON for storage in a single column
    exercises_json = json.dumps([e.model_dump() for e in workout.exercises])
    cursor.execute(
        "INSERT INTO workouts (user_id, date, exercises, notes) VALUES (%s, %s, %s, %s)",
        (workout.user_id, workout.date, exercises_json, workout.notes or "")
    )
    conn.commit()
    cursor.execute("SELECT @@IDENTITY")
    new_id = int(cursor.fetchone()[0])
    conn.close()
    log_event(workout.user_id, "WORKOUT_CREATED", "workout", new_id, {"date": workout.date})
    return {"id": new_id, "message": "Workout saved"}


@app.put("/workouts/{workout_id}")
def update_workout(workout_id: int, workout: WorkoutUpdate):
    """COMMAND: Update an existing workout by ID"""
    conn = get_connection()
    cursor = conn.cursor()
    exercises_json = json.dumps([e.model_dump() for e in workout.exercises])
    cursor.execute(
        "UPDATE workouts SET date=%s, exercises=%s, notes=%s WHERE id=%s",
        (workout.date, exercises_json, workout.notes or "", workout_id)
    )
    conn.commit()
    conn.close()
    log_event(0, "WORKOUT_UPDATED", "workout", workout_id, {"date": workout.date})
    return {"message": "Workout updated"}


@app.delete("/workouts/{workout_id}")
def delete_workout(workout_id: int):
    """COMMAND: Delete a workout by ID"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM workouts WHERE id=%s", (workout_id,))
    conn.commit()
    conn.close()
    log_event(0, "WORKOUT_DELETED", "workout", workout_id, {})
    return {"message": "Workout deleted"}


# WORKOUT QUERIES - read-only operations in CQRS

@app.get("/workouts")
def get_workouts(user_id: int):
    """QUERY: Fetch all workouts for a specific user, sorted newest first"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, date, exercises, notes FROM workouts WHERE user_id=%s ORDER BY date DESC",
        (user_id,)
    )
    rows = cursor.fetchall()
    conn.close()

    # Convert each row into a dict and parse the exercises JSON back into a list
    result = []
    for row in rows:
        result.append({
            "id": row[0], "date": row[1],
            "exercises": json.loads(row[2]),
            "notes": row[3] or ""
        })
    return result


# CHAT ENDPOINTS - save, delete, and fetch AI Coach conversations

@app.post("/chats", status_code=201)
def create_chat(chat: ChatCreate):
    """COMMAND: Save a chat conversation with the AI coach"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO chats (user_id, title, messages) VALUES (%s, %s, %s)",
        (chat.user_id, chat.title, json.dumps(chat.messages))
    )
    conn.commit()
    cursor.execute("SELECT @@IDENTITY")
    new_id = int(cursor.fetchone()[0])
    conn.close()
    log_event(chat.user_id, "CHAT_SAVED", "chat", new_id, {"title": chat.title})
    return {"id": new_id, "message": "Chat saved"}


@app.delete("/chats/{chat_id}")
def delete_chat(chat_id: int):
    """COMMAND: Delete a saved chat by ID"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM chats WHERE id=%s", (chat_id,))
    conn.commit()
    conn.close()
    return {"message": "Chat deleted"}


@app.get("/chats")
def get_chats(user_id: int):
    """QUERY: Fetch all saved chats for a user"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, title, messages, created_at FROM chats WHERE user_id=%s ORDER BY created_at DESC",
        (user_id,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [{"id": r[0], "title": r[1], "messages": json.loads(r[2]), "created_at": str(r[3])}
            for r in rows]


# Health check endpoint - useful for monitoring that the server is running
@app.get("/health")
def health():
    return {"status": "ok", "service": "GymApp API"}


# API GATEWAY - all external AI service calls go through these endpoints

@app.post("/ai/sentiment")
def analyze_sentiment(req: SentimentRequest):
    """GATEWAY: Hugging Face sentiment analysis - returns positive/negative emoji"""
    # Empty input -> neutral default, no need to call the model
    if not req.text or req.text.strip() == "":
        return {"label": "NEUTRAL", "score": 0.5, "emoji": "😐"}
    try:
        # Truncate to 512 chars (model's max input length)
        model = get_sentiment_model()
        result = model(req.text[:512])[0]
        label = result["label"]
        score = result["score"]
        emoji = "😊" if label == "POSITIVE" else "😔"
        return {"label": label, "score": round(score, 3), "emoji": emoji}
    except Exception as e:
        # On any error, fall back to neutral instead of crashing
        print(f"Sentiment analysis error: {e}")
        return {"label": "NEUTRAL", "score": 0.5, "emoji": "😐"}


@app.post("/ai/analyze")
def analyze_progress(req: AIRequest):
    """GATEWAY: Use Claude AI to analyze the user's workout progress"""
    try:
        client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        summary = _build_summary(req.workouts)
        message = client.messages.create(
            model="claude-haiku-4-5-20251001", max_tokens=1024,
            messages=[{"role": "user", "content": f"Analyze this workout history and give insights:\n{summary}"}]
        )
        return {"result": message.content[0].text}
    except Exception as e:
        # Catch API failures (no key, no internet, rate limits) and return a friendly error
        print(f"AI analyze error: {e}")
        raise HTTPException(status_code=500, detail=f"AI service unavailable: {str(e)}")


@app.post("/ai/generate")
def generate_workout(req: AIRequest):
    """GATEWAY: Use Claude AI to generate a personalized workout for today"""
    try:
        client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        summary = _build_summary(req.workouts)
        message = client.messages.create(
            model="claude-haiku-4-5-20251001", max_tokens=1024,
            messages=[{"role": "user", "content": f"Based on this history, generate today's workout:\n{summary}"}]
        )
        return {"result": message.content[0].text}
    except Exception as e:
        print(f"AI generate error: {e}")
        raise HTTPException(status_code=500, detail=f"AI service unavailable: {str(e)}")


@app.post("/ai/chat")
def chat_with_coach(req: ChatRequest):
    """GATEWAY: Use Claude AI as a fitness coach with full chat history context"""
    try:
        client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        summary = _build_summary(req.workouts)
        # The system prompt establishes the AI's role and includes user history for context
        message = client.messages.create(
            model="claude-haiku-4-5-20251001", max_tokens=1024,
            system=f"You are an expert fitness coach. User workout history:\n{summary}",
            messages=req.messages
        )
        return {"result": message.content[0].text}
    except Exception as e:
        print(f"AI chat error: {e}")
        raise HTTPException(status_code=500, detail=f"AI service unavailable: {str(e)}")


# Helper: builds a compact text summary of the user's workout history for AI prompts
def _build_summary(workouts: list) -> str:
    if not workouts:
        return "No workout history yet."
    lines = []
    # Limit to last 10 workouts to keep the prompt short and the response fast
    for w in workouts[-10:]:
        exs = w.get("exercises", [])
        ex_str = ", ".join([f"{e.get('name')} ({e.get('muscle_group')})" for e in exs])
        lines.append(f"- {w.get('date')}: {ex_str}")
    return "\n".join(lines)


# EVENT SOURCING - immutable audit log of every action taken in the system

def log_event(user_id: int, event_type: str, entity_type: str, entity_id: int = None, payload: dict = None):
    """Record every action as an immutable event (Event Sourcing pattern)"""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO events (user_id, event_type, entity_type, entity_id, payload) VALUES (%s, %s, %s, %s, %s)",
            (user_id, event_type, entity_type, entity_id, json.dumps(payload or {}))
        )
        conn.commit()
        conn.close()
    except Exception as e:
        # Event logging failures should never break the main flow - just log to console
        print(f"Event logging error: {e}")


@app.get("/events")
def get_events(user_id: int):
    """QUERY: Fetch the full event history for a user (audit trail)"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, event_type, entity_type, entity_id, payload, created_at FROM events WHERE user_id=%s ORDER BY created_at DESC",
        (user_id,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [{"id": r[0], "event_type": r[1], "entity_type": r[2],
             "entity_id": r[3], "payload": json.loads(r[4]), "created_at": str(r[5])}
            for r in rows]


# Server startup - initialize all database tables before accepting requests
@app.on_event("startup")
def startup():
    init_db()
    print("✅ GymApp server started — DB initialized")


# Entry point: run the server with uvicorn on port 8000 when executed directly
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)