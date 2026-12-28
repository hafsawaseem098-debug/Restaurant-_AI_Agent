import streamlit as st

from agent import INFO, MENU, HaveliAgent

st.set_page_config(page_title=INFO["name"], page_icon="🏰")
st.title(f"🏰 {INFO['name']}")
st.caption("Open 24 Hours · Demo project: please use made-up names and numbers")

with st.sidebar:
    st.header("Menu")
    for category, dishes in MENU.items():
        st.subheader(category)
        for dish, price in dishes.items():
            st.write(f"{dish}: Rs. {price:,}")

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "Welcome to Haveli Restaurant. How may I help you?"}
    ]

for message in st.session_state.messages:
    st.chat_message(message["role"]).write(message["content"])

question = st.chat_input("Type your message")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    st.chat_message("user").write(question)
    if "agent" not in st.session_state:
        st.session_state.agent = HaveliAgent(api_key=st.secrets["GEMINI_API_KEY"])
    with st.spinner("Please wait..."):
        answer = st.session_state.agent.reply(question)
    st.session_state.messages.append({"role": "assistant", "content": answer})
    st.chat_message("assistant").write(answer)
