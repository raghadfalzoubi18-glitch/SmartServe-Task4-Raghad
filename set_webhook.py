"""Run after starting a public HTTPS tunnel: python set_webhook.py https://<public-host>"""
import os
import sys
from dotenv import load_dotenv
import telegram_adapter as telegram
load_dotenv()
if len(sys.argv)!=2 or not sys.argv[1].startswith("https://"):
    raise SystemExit("Usage: python set_webhook.py https://YOUR-PUBLIC-URL")
secret=os.getenv("TELEGRAM_WEBHOOK_SECRET","")
if not secret:
    raise SystemExit("Set TELEGRAM_WEBHOOK_SECRET in .env")
telegram.api("setWebhook",{"url":sys.argv[1].rstrip("/")+"/webhooks/telegram","secret_token":secret,"allowed_updates":["message","callback_query"]})
print("Webhook registered successfully")
