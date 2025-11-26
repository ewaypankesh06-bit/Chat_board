from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from graph import workflow, load_url_content

app = FastAPI()

# -------------------- CORS --------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------- SESSION STATE --------------------
SESSION = {
    "language": None,
    "url_loaded": False,
    "first_message": True
}

class ChatModel(BaseModel):
    message: str

class URLModel(BaseModel):
    url: str

@app.get("/")
def home():
    return {"message": "Chatbot backend running"}

# -------------------- STEP 1: Load URL --------------------
@app.post("/load-url")
def load_url(req: URLModel):
    size = load_url_content(req.url)
    SESSION["url_loaded"] = True
    return {
        "message": "Website connected successfully 🔗",
        "scraped_characters": size
    }

# -------------------- STEP 2: Set Language --------------------
@app.post("/set-language")
def set_language(req: dict):
    SESSION["language"] = req.get("language", "english")
    return {
        "message": f"Language updated to {SESSION['language']}",
        "status": "ok"
    }

# -------------------- STEP 3: CHAT ENGINE --------------------
@app.post("/chat")
def chat(req: ChatModel):

    user_message = req.message.strip()

    # 0️⃣ No language selected
    if SESSION["language"] is None:
        return {
            "answer": "Please choose a language to continue.",
            "suggestions": ["English", "Hindi"]
        }

    # 1️⃣ No website connected yet
    if not SESSION["url_loaded"]:
        return {
            "answer": "Please enter a website URL first.",
            "suggestions": ["Paste URL", "Connect Site"]
        }

    # 2️⃣ First message response (no suggestion)
    if SESSION["first_message"]:
        SESSION["first_message"] = False

        result = workflow.invoke({
            "user_message": user_message,
            "language": SESSION["language"]
        })

        return {
            "answer": result["bot_reply"].get("answer", ""),
            "suggestions": []   # No chips on first message
        }

    # 3️⃣ Normal mode with suggestions
    result = workflow.invoke({
        "user_message": user_message,
        "language": SESSION["language"]
    })

    bot = result["bot_reply"]  # direct json from pipeline

    return {
        "answer": bot.get("answer", ""),
        "suggestions": bot.get("suggestions", [])
    }
