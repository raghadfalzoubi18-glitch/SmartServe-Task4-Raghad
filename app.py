import streamlit as st
from agent import create_agent, ask_agent
from database import init_db

st.set_page_config(
    page_title="SmartServe AI",
    page_icon="🤖",
    layout="centered"
)

st.markdown("""
<style>
.stApp {
    background-color: #0F172A;
    color: #F8FAFC;
}

h1 {
    color: #38BDF8 !important;
    text-align: center;
}

.stChatMessage {
    background-color: #1E293B;
    border-radius: 15px;
    padding: 15px;
    margin-bottom: 10px;
}

.stChatMessage,
.stChatMessage p,
.stChatMessage li,
.stChatMessage ul,
.stChatMessage ol,
.stChatMessage strong,
.stChatMessage span,
.stChatMessage a,
.stChatMessage h1,
.stChatMessage h2,
.stChatMessage h3 {
    color: #FFFFFF !important;
}

</style>
""", unsafe_allow_html=True)

st.title("🤖 SmartServe AI")

st.markdown("""
<div style="text-align:center; color:#94A3B8;">
Your Intelligent Customer Service Assistant
</div>
""", unsafe_allow_html=True)

st.divider()

init_db()

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "مرحباً بك! كيف يمكنني مساعدتك اليوم؟"
        }
    ]

with st.sidebar:
    st.header("SmartServe AI")
    st.write("خدمات المساعد الذكي")

    st.write("📋 الاستفسار عن الخدمات")
    st.write("💰 معرفة الأسعار")
    st.write("📅 إدارة المواعيد")
    st.write("📦 متابعة الطلبات")
    st.write("💬 تقديم الشكاوى")
    st.write("👨‍💻 التواصل مع موظف")

    if st.button("محادثة جديدة"):
        st.session_state.messages = []
        st.session_state.pop("chat", None)
        st.rerun()

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("اكتب رسالتك هنا..."):

    st.session_state.messages.append({
        "role": "user",
        "content": prompt
    })

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):

        with st.spinner("جاري معالجة طلبك..."):

            try:
                if "chat" not in st.session_state:
                    st.session_state.chat = create_agent()

                answer = ask_agent(
                    st.session_state.chat,
                    prompt
                )

                if not answer:
                    answer = "يرجى إعادة المحاولة."

            except Exception:
                answer = "تعذر الاتصال بالمساعد الذكي. تحقق من الإعدادات."

            st.markdown(answer)

    st.session_state.messages.append({
        "role": "assistant",
        "content": answer
    })