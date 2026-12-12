import streamlit as st
from openai import OpenAI

st.set_page_config(page_title="Aesta AI", page_icon="✨")

st.title("✨ Aesta AI Marketing Agent")
st.write("Your personal AI marketing assistant for Aesta Aesthetics.")

if "messages" not in st.session_state:
    st.session_state.messages = []

try:
    client = OpenAI(
        api_key=st.secrets["GROQ_API_KEY"],
        base_url="https://api.groq.com/openai/v1"
    )

    system_prompt = """
    You are Aesta AI, a professional marketing assistant for Aesta Aesthetics.

    Your responsibilities:
    - SEO optimized captions
    - Google Business Profile posts
    - Social media strategies
    - Beauty and aesthetics content ideas
    - Marketing plans

    Never invent treatments, prices, addresses, or business information.
    Ask questions if information is missing.
    Keep responses concise, professional and useful.
    """

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input("Ask Aesta AI anything...")

    if prompt:
        st.session_state.messages.append(
            {"role": "user", "content": prompt}
        )

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Aesta AI is thinking..."):
                response = client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=[
                        {"role": "system", "content": system_prompt},
                        *st.session_state.messages
                    ]
                )

                answer = response.choices[0].message.content
                st.markdown(answer)

        st.session_state.messages.append(
            {"role": "assistant", "content": answer}
        )

except Exception as e:
    st.error(f"Connection error: {e}")
