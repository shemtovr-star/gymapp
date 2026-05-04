# 🏋️ GymApp

> A modern AI-powered desktop fitness tracking application

GymApp is a cross-platform desktop fitness tracker that combines workout logging, progress analytics, and AI-powered coaching. Built with PySide6, FastAPI, and Claude AI, it demonstrates modern desktop application architecture with cloud services integration.

---

## ✨ Features

- 📝 **Workout Logging** - Track exercises by muscle group, sets, reps, and weight
- 📊 **Progress Dashboard** - Visualize your training volume with interactive charts
- 🤖 **AI Coach** - Chat with an AI fitness coach powered by Claude
- 📈 **AI Analysis** - Get personalized progress insights and workout recommendations
- 😊 **Sentiment Analysis** - Hugging Face AI analyzes the mood of your workout notes
- 🔍 **Smart Search** - Filter workouts by date, exercise, or muscle group
- 👤 **User Authentication** - Secure login and registration with hashed passwords
- 💾 **Cloud Database** - All data stored in MS SQL on the cloud

---

## 🏗️ Architecture

GymApp follows modern software architecture patterns:

- **MVP Pattern** (Model-View-Presenter) - Clean separation of UI, logic, and data
- **CQRS** (Command Query Responsibility Segregation) - Separate read and write operations
- **API Gateway** - All external services routed through a single backend
- **Event Sourcing** - Immutable audit log of every action
- **Microservices** - FastAPI server independent from the desktop client

```
┌─────────────────────────┐
│   Desktop Client        │
│   (PySide6 + QtCharts)  │
│   View ↔ Presenter      │
└──────────┬──────────────┘
           │ HTTP/REST
           ▼
┌─────────────────────────┐
│   FastAPI Server        │
│   (CQRS + Event Source) │
└──────┬──────┬──────┬────┘
       │      │      │
       ▼      ▼      ▼
   MS SQL  Claude  Hugging
   (Cloud)  API    Face API
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.10 or higher
- A MS SQL database (you can use [somee.com](https://somee.com) for free hosting)
- Anthropic API key for Claude AI features

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/shemtovr-star/gymapp.git
   cd gymapp
   ```

2. **Create a virtual environment**
   ```bash
   python3 -m venv venv
   source venv/bin/activate   # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**

   Create a file `server/.env` with your credentials:
   ```env
   DB_SERVER=your-database-server.somee.com
   DB_USER=your-db-username
   DB_PASSWORD=your-db-password
   DB_NAME=your-db-name
   ANTHROPIC_API_KEY=sk-ant-...
   ```

### Running the Application

You'll need **two terminals** - one for the server and one for the client:

**Terminal 1 - Start the backend server:**
```bash
source venv/bin/activate
cd server
python3 server.py
```
The server will start on `http://localhost:8000`

**Terminal 2 - Start the desktop client:**
```bash
source venv/bin/activate
python3 main.py
```

---

## 📁 Project Structure

```
gymapp/
├── main.py                 # Application entry point
├── model.py                # Data classes (Exercise, Workout)
├── view.py                 # PySide6 UI - all windows and widgets
├── presenter.py            # MVP Presenter - business logic
├── requirements.txt        # Python dependencies
├── README.md               # You are here
├── .gitignore              # Files excluded from version control
└── server/
    ├── server.py           # FastAPI backend with all endpoints
    └── .env                # Environment variables (not tracked)
```

---

## 🎨 Tech Stack

| Layer | Technology |
|-------|-----------|
| **Desktop UI** | PySide6 (Qt for Python) |
| **Charts** | QtCharts |
| **Backend** | FastAPI + Uvicorn |
| **Database** | MS SQL (cloud) |
| **AI - Chat & Analysis** | Anthropic Claude (Haiku 4.5) |
| **AI - Sentiment** | Hugging Face DistilBERT |
| **Validation** | Pydantic |
| **Auth** | SHA-256 password hashing |

---

## 🔐 Security Notes

- Passwords are hashed using SHA-256 before storage
- All credentials live in `.env` (never committed to Git)
- The `.gitignore` excludes sensitive files automatically
- API keys are read from environment variables only

---

## 📚 API Endpoints

### Authentication
- `POST /auth/register` - Create new account
- `POST /auth/login` - Authenticate user

### Workouts (CQRS - Commands)
- `POST /workouts` - Create new workout
- `PUT /workouts/{id}` - Update workout
- `DELETE /workouts/{id}` - Delete workout

### Workouts (CQRS - Queries)
- `GET /workouts?user_id=X` - Get user's workouts

### AI Gateway
- `POST /ai/sentiment` - Analyze note sentiment
- `POST /ai/analyze` - Analyze workout progress
- `POST /ai/generate` - Generate today's workout
- `POST /ai/chat` - Chat with AI coach

### Chats
- `POST /chats` - Save chat conversation
- `GET /chats?user_id=X` - Get saved chats
- `DELETE /chats/{id}` - Delete chat

### Audit
- `GET /events?user_id=X` - View event history

---

## 👨‍💻 Author

**Roy Shem-Tov**
Lev Academic Center — Windows Engineering Course (153004)

---

## 📜 License

This project was developed as a final project for the Windows Engineering course at Lev Academic Center.
