# from langgraph.graph import StateGraph
# from typing import TypedDict
# from langchain_groq import ChatGroq
# import os
# from dotenv import load_dotenv

# load_dotenv()

# GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# # Load website content
# def load_website_content():
#     with open("website_data.txt", "r", encoding="utf-8") as f:
#         return f.read()

# website_data = load_website_content()

# # ---- STATE ----
# class ChatState(TypedDict):
#     user_message: str
#     bot_reply: str

# # ---- MODEL ----
# llm = ChatGroq(
#     model="llama-3.1-8b-instant",
#     api_key=GROQ_API_KEY
# )

# # ---- SYSTEM PROMPT ----
# SYSTEM_PROMPT = f"""
# You are Toyful AI Assistant.

# Toyful is a children's toy marketplace where users can Buy, Sell, or Rent toys.
# It also includes:
# • One-to-one chat between buyers & sellers
# • Social community (posts, comments, likes)
# • Vaccination tracker
# • Medical record storage
# • Parenting tools

# Rules:
# 1. Always answer according to Toyful's context if question is related to the app, toys, buying, selling, renting, safety, community, chat, or any feature.
# 2. If user asks something that exists in this website data, reply using it.
# 3. If user asks something outside the app, answer normally (general help allowed).
# 4. Never say “Sorry, no info available” unless truly no data.
# 5. Be friendly, simple, and helpful.

# Website Data:
# {website_data}
# """

# # ---- RESPONSE NODE ----
# def respond(state: ChatState):
#     user_q = state["user_message"]

#     messages = [
#         {"role": "system", "content": SYSTEM_PROMPT},
#         {"role": "user", "content": user_q}
#     ]

#     response = llm.invoke(messages).content

#     return {"bot_reply": response}

# # ---- BUILD GRAPH ----
# graph = StateGraph(ChatState)
# graph.add_node("answer", respond)
# graph.set_entry_point("answer")
# graph.set_finish_point("answer")

# workflow = graph.compile()

from langgraph.graph import StateGraph
from typing import TypedDict
from langchain_groq import ChatGroq
from scraper import scrape_url
import os, json
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
SCRAPED_DATA = ""  # memory cache


class ChatState(TypedDict):
    user_message: str
    bot_reply: dict
    language: str


llm = ChatGroq(
    model="llama-3.1-8b-instant",
    api_key=GROQ_API_KEY
)


SYSTEM_BASE = """
You are Toyful AI Assistant.

Respond ONLY in the language the user selected.

Your output MUST ALWAYS be valid JSON in this format:

{
 "answer": "<Helpful reply (2–5 lines). Clear tone.>",
 "suggestions": [
    "<Relevant follow-up topic>",
    "<Another related option>",
    "<Optional third>"
 ]
}

Strict Rules:
- NEVER generate anything outside JSON.
- NEVER leave suggestions empty.
- Use scraped website data when relevant.
"""


def normalize_json(text: str):
    """Fix broken JSON response from model."""
    try:
        return json.loads(text)
    except:
        try:
            cleaned = text[text.index("{"): text.rindex("}") + 1]
            return json.loads(cleaned)
        except:
            return {
                "answer": text.strip(),
                "suggestions": []
            }


def website_based_suggestions(question: str, data: str):
    """Generate suggestions from scraped content."""
    q = question.lower()
    text = data.lower()

    sug = []

    if "buy" in q and "buy" in text:
        sug += ["Available Toys to Buy", "Top Deals", "Compare Prices"]

    if "rent" in q and "rent" in text:
        sug += ["Nearby Rentals", "Rental Process", "Rental Price Guide"]

    if "sell" in q and "sell" in text:
        sug += ["How to List a Toy", "Selling Rules", "Pricing Tips"]

    if "parent" in q or "baby" in q or "child" in q:
        sug += ["Parenting Tips", "Child Growth", "Toy Safety Guide"]

    return list(dict.fromkeys(sug))[:3]


def auto_suggestions(question: str):
    """Fallback intelligent suggestions."""
    q = question.lower()

    mapping = {
        "toy": ["Best Toys", "Age Guide", "Safety Tips"],
        "rent": ["How Renting Works", "Pricing", "Nearby"],
        "sell": ["How to Sell", "Price Tips", "Rules"],
        "buy": ["Top Picks", "Compare", "Offers"],
        "parent": ["Tips", "Development", "Milestones"],
        "baby": ["Health Tips", "Toys", "Growth"],
        "child": ["Learning", "Behavior", "Activities"]
    }

    for key, value in mapping.items():
        if key in q:
            return value

    return ["Tell me more", "Examples", "Explore Features"]


def respond(state: ChatState):
    global SCRAPED_DATA

    user_q = state["user_message"]
    language = state.get("language", "English")

    # Prevent treating language selection as query
    if user_q.lower() in ["english", "hindi", "हिंदी", "ગુજરાતી", "gujarati"]:
        return {"bot_reply": ""}

    system_prompt = f"""
{SYSTEM_BASE}

User Language: {language}

Scraped Website Data:
{SCRAPED_DATA}
"""

    response = llm.invoke([
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_q}
    ]).content

    parsed = normalize_json(response)

    # ---- Validate answer ----
    if not parsed.get("answer"):
        parsed["answer"] = "I'm here to help! What would you like to know?"

    # ---- Fix suggestions ----
    suggestions = parsed.get("suggestions", [])

    # 1) Use website-based suggestions if missing
    if len(suggestions) < 2:
        wb = website_based_suggestions(user_q, SCRAPED_DATA)
        needed = 3 - len(suggestions)
        suggestions += wb[:needed]

    # 2) Still low → fallback
    if len(suggestions) < 2:
        auto = auto_suggestions(user_q)
        needed = 3 - len(suggestions)
        suggestions += auto[:needed]

    parsed["suggestions"] = list(dict.fromkeys(suggestions))[:3]

    return {"bot_reply": parsed}


# ---------- Workflow ----------
graph = StateGraph(ChatState)
graph.add_node("answer", respond)
graph.set_entry_point("answer")
graph.set_finish_point("answer")

workflow = graph.compile()


def load_url_content(url: str):
    global SCRAPED_DATA
    SCRAPED_DATA = scrape_url(url)
    return len(SCRAPED_DATA)
