"""Local integration tests. The live Gemini and Telegram services are mocked."""
import tempfile
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import database
import backend
import agent_core

class Task4Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        database.DB_NAME=str(Path(self.temp.name)/"test.db")
        self.env=patch.dict(os.environ,{"ADMIN_USERNAME":"support","ADMIN_PASSWORD":"test-password","TELEGRAM_WEBHOOK_SECRET":"test-secret"})
        self.env.start()
        self.model=patch.object(agent_core,"run_model",side_effect=self.fake_model)
        self.model.start()
        self.client=TestClient(backend.app)
        self.client.__enter__()
        self.auth=("support","test-password")
        self.a="a"*48
        self.b="b"*48

    def tearDown(self):
        self.client.__exit__(None,None,None)
        self.model.stop()
        self.env.stop()
        self.temp.cleanup()

    def fake_model(self,text,state,history,summary):
        if "آخر سؤال" in text:
            user=[m["content"] for m in history if m["role"]=="user"]
            return {"reply":user[-1] if user else "لا توجد رسائل سابقة","state":state,"tools":[],"sources":[]}
        if "سياسة" in text:
            return {"reply":"إلغاء الموعد قبل 48 ساعة: استرداد كامل","state":state,"tools":["search_knowledge_base"],"sources":[{"source":"cancellation_policy.md","section":"إلغاء المواعيد"}]}
        return {"reply":"رد تجريبي: "+text,"state":state,"tools":[],"sources":[]}

    def chat(self,text,session=None):
        return self.client.post("/api/chat",json={"conversation_id":session or self.a,"channel":"web","text":text})

    def test_health_and_sources(self):
        self.assertEqual(self.client.get("/health").status_code,200)
        r=self.chat("شو سياسة الإلغاء؟").json()
        self.assertEqual(r["sources"][0]["source"],"cancellation_policy.md")
        self.assertIn("search_knowledge_base",r["tools"])

    def test_memory_restart_and_isolation(self):
        self.chat("سؤالي عن الموقع")
        self.chat("سؤالي عن الصيانة",self.b)
        self.client.__exit__(None,None,None)
        self.client=TestClient(backend.app); self.client.__enter__()
        self.assertEqual(self.chat("شو كان آخر سؤال؟").json()["reply"],"سؤالي عن الموقع")
        self.assertEqual(self.chat("شو كان آخر سؤال؟",self.b).json()["reply"],"سؤالي عن الصيانة")

    def test_handoff_full(self):
        r=self.chat("بدي أحكي مع موظف").json()
        cid=r["conversation_id"]
        self.assertEqual(r["status"],"waiting_human")
        self.assertIn("transfer_to_human",r["tools"])
        self.assertIsNone(self.chat("مرحبا؟").json()["reply"])
        self.assertEqual(self.client.get("/api/conversations").status_code,401)
        self.assertEqual(self.client.post(f"/api/conversations/{cid}/reply",auth=self.auth,json={"text":"أهلاً معك قسم الدعم"}).json()["status"],"human")
        data=self.client.get("/api/session/"+self.a).json()
        self.assertEqual(data["messages"][-1]["role"],"staff")
        self.assertIsNone(self.chat("شكراً").json()["reply"])
        self.assertEqual(self.client.post(f"/api/conversations/{cid}/release",auth=self.auth).json()["status"],"bot")
        self.assertIsNotNone(self.chat("تمام").json()["reply"])

    def test_rate_limit(self):
        for i in range(20): self.assertEqual(self.chat(str(i)).status_code,200)
        self.assertEqual(self.chat("21").status_code,429)
        self.assertEqual(self.chat("other",self.b).status_code,200)

    def test_telegram_webhook(self):
        update={"update_id":1,"message":{"chat":{"id":123,"type":"private"},"text":"/start"}}
        self.assertEqual(self.client.post("/webhooks/telegram",json=update).status_code,403)
        with patch.object(backend.telegram,"send") as send:
            headers={"X-Telegram-Bot-Api-Secret-Token":"test-secret"}
            r=self.client.post("/webhooks/telegram",headers=headers,json=update)
            self.assertEqual(r.status_code,200);send.assert_called_once()
            self.assertTrue(self.client.post("/webhooks/telegram",headers=headers,json=update).json()["duplicate"])
            update["update_id"]=2;update["message"]["text"]="صرلي يومين بستنى حدا يرد علي!!"
            self.client.post("/webhooks/telegram",headers=headers,json=update)
            c=self.client.get("/api/conversations?channel=telegram",auth=self.auth).json()[0]
            self.assertEqual(c["priority"],"high");self.assertEqual(c["status"],"waiting_human")
            self.client.post(f'/api/conversations/{c["id"]}/reply',json={"text":"معك الموظف"},auth=self.auth)
            self.assertEqual(send.call_count,3)

    def test_summary(self):
        for i in range(12): self.chat("question "+str(i))
        c=backend.store.resolve("web",self.a)
        self.assertTrue(c["memory_summary"])
        self.assertGreater(c["summary_through"],0)

if __name__=="__main__": unittest.main()
