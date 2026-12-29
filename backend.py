from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Literal
from threading import RLock
import hmac
import os
import logging
from fastapi import FastAPI, Depends, HTTPException, Request, Header
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv

BASE=Path(__file__).resolve().parent
load_dotenv(BASE/".env")
from database import init_db
import conversation_store as store
import agent_core
import telegram_adapter as telegram

logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
# Prevent HTTP client INFO logs from exposing bot token in URLs.
logging.getLogger("httpx").setLevel(logging.WARNING)
log=logging.getLogger("smartserve")
locks=[RLock() for _ in range(128)]

def lock_for(channel,external):
    return locks[hash((channel,external))%len(locks)]

@asynccontextmanager
async def lifespan(app):
    init_db()
    store.init_conversations()
    yield

app=FastAPI(title="SmartServe Task 4",lifespan=lifespan)
# Clients use random session IDs, no cookies. Staff APIs require credentials.
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_methods=["GET","POST"],allow_headers=["Content-Type"])
security=HTTPBasic()

def staff(credentials: HTTPBasicCredentials=Depends(security)):
    password=os.getenv("ADMIN_PASSWORD","")
    user=os.getenv("ADMIN_USERNAME","support")
    if not password or not hmac.compare_digest(credentials.username.encode(),user.encode()) or not hmac.compare_digest(credentials.password.encode(),password.encode()):
        raise HTTPException(status_code=401,detail="Invalid login",headers={"WWW-Authenticate":'Basic realm="SmartServe Support"'})
    return user

class ChatInput(BaseModel):
    conversation_id: str=Field(min_length=32,max_length=128)
    channel: Literal["web"]="web"
    text: str=Field(min_length=1,max_length=4000)

class StaffReply(BaseModel):
    text: str=Field(min_length=1,max_length=4000)

def web_session(value):
    if not all(ch in "0123456789abcdefABCDEF-" for ch in value) or len(value)<32 or len(value)>128:
        raise HTTPException(400,"Invalid browser session")
    return value

def get_conversation(cid):
    c=store.get(cid)
    if not c: raise HTTPException(404,"Conversation not found")
    return c

@app.get("/health")
def health():
    return {"status":"ok","model_configured":bool(os.getenv("GEMINI_API_KEY")),"telegram_configured":bool(os.getenv("TELEGRAM_BOT_TOKEN")),"dashboard_configured":bool(os.getenv("ADMIN_PASSWORD"))}

@app.get("/")
def home():
    return FileResponse(BASE/"static/index.html")

@app.get("/widget.js")
def widget():
    return FileResponse(BASE/"static/widget.js",media_type="application/javascript")

@app.get("/dashboard")
def dashboard(_=Depends(staff)):
    return FileResponse(BASE/"static/dashboard.html")

@app.post("/api/chat")
def chat(data:ChatInput):
    session=web_session(data.conversation_id)
    with lock_for("web",session):
        c=store.resolve("web",session)
        result=agent_core.handle(c,data.text.strip())
        if result.get("rate_limited"): return JSONResponse(result,status_code=429)
        return result

@app.get("/api/session/{session}")
def session_history(session:str):
    session=web_session(session)
    with lock_for("web",session):
        return store.public_view(store.resolve("web",session))

@app.get("/api/conversations")
def conversations(status:str="",channel:str="",_=Depends(staff)):
    return [c for c in store.list_all() if (not status or c["status"]==status) and (not channel or c["channel"]==channel)]

@app.get("/api/conversations/{cid}")
def detail(cid:str,_=Depends(staff)):
    return store.staff_view(get_conversation(cid))

@app.post("/api/conversations/{cid}/reply")
def reply(cid:str,data:StaffReply,user=Depends(staff)):
    c=get_conversation(cid)
    with lock_for(c["channel"],c["external_id"]):
        c=get_conversation(cid)
        if c["status"] not in {"waiting_human","human"}:
            raise HTTPException(409,"Conversation is not assigned to support")
        if c["channel"]=="telegram":
            try: telegram.send(c["external_id"],data.text)
            except Exception: raise HTTPException(502,"Telegram delivery failed; retry the reply")
        store.add(cid,"staff",data.text)
        store.update(cid,status="human",assigned_to=user)
        return {"status":"human","delivered":True}

@app.post("/api/conversations/{cid}/release")
def release(cid:str,_=Depends(staff)):
    c=get_conversation(cid)
    with lock_for(c["channel"],c["external_id"]):
        if get_conversation(cid)["status"] not in {"waiting_human","human"}:
            raise HTTPException(409,"Conversation is not assigned to support")
        notice="تمت إعادة المحادثة للمساعد الذكي. كيف يمكنني مساعدتك؟"
        if c["channel"]=="telegram":
            try: telegram.send(c["external_id"],notice,quick=True)
            except Exception: raise HTTPException(502,"Telegram delivery failed; retry release")
        store.add(cid,"assistant",notice)
        store.update(cid,status="bot",assigned_to=None,priority="normal",agent_state="{}")
        return {"status":"bot"}

@app.post("/webhooks/telegram")
def webhook(update:dict, x_telegram_bot_api_secret_token:str|None=Header(default=None)):
    secret=os.getenv("TELEGRAM_WEBHOOK_SECRET","")
    if not secret or not hmac.compare_digest((x_telegram_bot_api_secret_token or "").encode(),secret.encode()):
        raise HTTPException(403,"Invalid webhook secret")
    parsed=telegram.parse(update)
    if not parsed: return {"ok":True}
    chat_id,text,callback=parsed
    update_id=update.get("update_id")
    if not isinstance(update_id,int): raise HTTPException(400,"Missing update ID")
    with lock_for("telegram",chat_id):
        if store.seen_update(update_id): return {"ok":True,"duplicate":True}
        if callback:
            try: telegram.api("answerCallbackQuery",{"callback_query_id":callback})
            except Exception: log.warning("Telegram callback acknowledgement failed")
        c=store.resolve("telegram",chat_id)
        result=agent_core.handle(c,text[:4000])
        # Mark before sending to avoid duplicated tool operations if Telegram retries.
        store.mark_update(update_id)
        if result["reply"]:
            message=result["reply"]
            if result["sources"]:
                message+="\nالمصادر: "+", ".join(s["source"]+" · "+s["section"] for s in result["sources"])
            try: telegram.send(chat_id,message,confirm=result.get("confirmation_required",False),quick=text=="/start")
            except Exception: log.warning("Telegram response delivery failed")
    return {"ok":True}
