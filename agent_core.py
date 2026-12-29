"""Agent orchestration shared by web and Telegram; no channel-specific code."""
import json
import logging
import time
import re
import conversation_store as store

log = logging.getLogger("smartserve")
WELCOME = "مرحباً بك في SmartServe AI! كيف يمكنني مساعدتك اليوم؟"
FAIL = "عذراً، تعذر معالجة طلبك الآن. يرجى المحاولة لاحقاً أو طلب التحدث مع موظف."

def run_model(text, state, history, summary):
    # Deferred import permits health checks before the model is configured.
    from agent import create_agent, ask_agent
    agent = create_agent(state, history, summary)
    answer = ask_agent(agent, text)
    return {"reply": answer, "state": agent["state"], **agent["trace"]}

def memory(cid, c, history):
    """Keep last 12 messages; condense older messages incrementally into an extractive summary."""
    fresh = history[:-12]
    older = [m for m in fresh if m["id"] > c["summary_through"]]
    summary = c["memory_summary"]
    if older:
        extracts = [f'{m["role"]}: {m["content"][:180]}' for m in older]
        summary = (summary+"\n"+"\n".join(extracts))[-3000:]
        store.update(cid,memory_summary=summary,summary_through=older[-1]["id"])
    return [{"role":m["role"],"content":m["content"]} for m in history[-12:]], summary

def transfer(cid, reason, summary, priority):
    recent = store.messages(cid)[-5:]
    context = "\n".join(f'{m["role"]}: {m["content"][:180]}' for m in recent)
    handoff_summary = (summary[:700] + "\nRecent context:\n" + context)[:1500]
    store.update(cid,status="waiting_human",reason=reason,summary=handoff_summary,priority=priority,agent_state="{}",failed_count=0)

def handle(c, text):
    cid=c["id"]
    started=time.monotonic()
    tools=[];sources=[];state={}
    if store.recent_count(cid) >= 20:
        return {"conversation_id":cid,"status":c["status"],"reply":"أرسلت رسائل كثيرة. يرجى الانتظار دقيقة ثم المحاولة مجدداً.","sources":[],"tools":[],"rate_limited":True}
    history=store.messages(cid)
    store.add(cid,"user",text)
    reply=None
    if c["status"] in ("waiting_human","human"):
        pass
    elif c["status"]=="closed":
        store.update(cid,status="bot",assigned_to=None)
        c=store.get(cid)
    if c["status"]=="bot":
        norm=text.casefold().strip()
        explicit = bool(re.search(r"(بدي (?:أحكي|احكي|أتحدث|اتحدث|اكلم) مع (?:موظف|انسان)|تحدث مع موظف|التحدث مع موظف|موظف بشري|/human\b|talk to (?:a )?(?:human|agent)|speak to (?:a )?(?:human|agent))",norm)) or norm in {"موظف","human","agent","نعم حولني","حولني"}
        complaint = bool(re.search(r"(بستنى|بستنا|شكوى|غاضب|مش معقول|angry|complaint|terrible service)",norm))
        if explicit or complaint:
            kind="complaint" if complaint else "customer_request"
            transfer(cid,kind,text,"high" if complaint else "normal")
            tools=["transfer_to_human"]
            reply=("نعتذر عن الإزعاج. " if complaint else "")+"تم تحويل محادثتك لفريق الدعم. سيقوم موظف بالرد عليك هنا."
        elif norm=="/start":
            reply=WELCOME
        else:
            ctx,summary=memory(cid,c,history)
            try:
                result=run_model(text,json.loads(c["agent_state"]),ctx,summary)
            except Exception:
                log.warning("Agent unavailable")
                result={"reply":FAIL,"state":{},"failed":True}
            reply=result.get("reply") or FAIL
            sources=result.get("sources",[])
            tools=result.get("tools",[])
            state=result.get("state",{})
            request=result.get("transfer")
            failed=c["failed_count"]+1 if result.get("failed") else 0
            if request or failed>=2:
                request=request or {"reason":"repeated_failure","summary":text,"priority":"normal"}
                transfer(cid,request["reason"],request["summary"],request["priority"])
                if "transfer_to_human" not in tools: tools.append("transfer_to_human")
                reply="تم تحويل محادثتك لفريق الدعم. سيقوم موظف بالرد عليك هنا."
            else:
                store.update(cid,agent_state=json.dumps(state,ensure_ascii=False),failed_count=failed)
        if reply: store.add(cid,"assistant",reply,sources)
    current=store.get(cid)
    log.info("channel=%s conversation=%s tools=%s latency_ms=%.0f",c["channel"],cid,tools,(time.monotonic()-started)*1000)
    return {"conversation_id":cid,"status":current["status"],"reply":reply,"sources":sources,"tools":tools,
            "confirmation_required":bool(state.get("pending")) and current["status"]=="bot"}
