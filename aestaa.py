from openai import OpenAI
import streamlit as st
import os
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

st.title("Aesta AI Marketing Agent")
st.write("Your personal AI marketing assistant.")

prompt = st.text_area("What should I do for your business?")

if st.button("Generate"):
    if prompt:
        response = client.responses.create(
   model="gpt-6.2-astra",
            input=f"""
            You are Aesta AI, an expert beauty and
            aesthetics marketing assistant.

            Help with SEO, social media, captions,
            marketing strategies and content creation.

            User request: {prompt}
            """
        )

        st.write(response.output_text)