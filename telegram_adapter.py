import os
import httpx

def api(method, payload):
    token=os.getenv("TELEGRAM_BOT_TOKEN","")
    if not token:
        raise RuntimeError("Telegram token not configured")
    response=httpx.post(f"https://api.telegram.org/bot{token}/{method}",json=payload,timeout=15)
    if response.status_code!=200 or not response.json().get("ok"):
        raise RuntimeError("Telegram delivery failed")
    return response.json()

def send(chat_id,text,confirm=False,quick=False):
    # Leave buffer below Telegram's limit.
    chunks=[text[i:i+3500] for i in range(0,len(text),3500)]
    for index,chunk in enumerate(chunks):
        payload={"chat_id":chat_id,"text":chunk}
        if index==len(chunks)-1:
            if confirm:
                payload["reply_markup"]={"inline_keyboard":[[{"text":"تأكيد","callback_data":"confirm"},{"text":"إلغاء","callback_data":"cancel"}]]}
            elif quick:
                payload["reply_markup"]={"inline_keyboard":[[{"text":"الخدمات","callback_data":"services"},{"text":"الأسعار","callback_data":"prices"}],[{"text":"حجز موعد","callback_data":"book"},{"text":"موظف","callback_data":"human"}]]}
        api("sendMessage",payload)

def parse(update):
    cb=update.get("callback_query")
    if cb:
        m=cb.get("message",{})
        if m.get("chat",{}).get("type")!="private": return None
        choice={"confirm":"تأكيد","cancel":"إلغاء التأكيد","services":"شو الخدمات؟","prices":"شو الأسعار؟","book":"بدي أحجز موعد","human":"/human"}.get(cb.get("data"))
        return (str(m["chat"]["id"]),choice,cb["id"]) if choice else None
    m=update.get("message",{})
    if m.get("chat",{}).get("type")!="private" or not m.get("text"): return None
    return str(m["chat"]["id"]),m["text"],None
