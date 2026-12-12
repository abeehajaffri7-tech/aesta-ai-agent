import streamlit as st
import requests
from openai import OpenAI

st.set_page_config(
    page_title="Aesta AI Marketing Agent",
    page_icon="✨",
    layout="wide"
)

st.title("✨ Aesta AI Marketing Agent")
st.caption("Your AI-powered marketing assistant for Aesta Aesthetics")

# AI CONNECTION
try:
    client = OpenAI(
        api_key=st.secrets["GROQ_API_KEY"],
        base_url="https://api.groq.com/openai/v1"
    )
except Exception:
    st.error("GROQ_API_KEY is missing. Please check Streamlit Secrets.")
    st.stop()

MODEL = "openai/gpt-oss-120b"

SYSTEM_PROMPT = """
You are Aesta AI, a professional marketing assistant for Aesta Aesthetics.

Help with:
- SEO content
- Social media captions
- Google Business Profile posts
- Marketing strategies
- Beauty and aesthetics blog ideas
- Professional promotional content

Write naturally, professionally and creatively.
Never invent prices, treatments, qualifications or business details.
Avoid unsupported medical claims.
"""

# TABS
chat_tab, blog_tab = st.tabs([
    "💬 AI Chat",
    "📝 WordPress Blog Publisher"
])

# -------------------------
# AI CHAT
# -------------------------

with chat_tab:
    st.subheader("Chat with Aesta AI")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_input = st.chat_input("Ask Aesta AI anything...")

    if user_input:
        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })

        with st.chat_message("user"):
            st.markdown(user_input)

        with st.chat_message("assistant"):
            with st.spinner("Aesta AI is thinking..."):
                try:
                    response = client.chat.completions.create(
                        model=MODEL,
                        messages=[
                            {
                                "role": "system",
                                "content": SYSTEM_PROMPT
                            }
                        ] + st.session_state.messages
                    )

                    answer = response.choices[0].message.content
                    st.markdown(answer)

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": answer
                    })

                except Exception as e:
                    st.error(f"AI Error: {e}")


# -------------------------
# WORDPRESS BLOG PUBLISHER
# -------------------------

with blog_tab:
    st.subheader("📝 WordPress Blog Publisher")
    st.write("Generate, review and publish SEO-friendly blogs.")

    topic = st.text_input(
        "Blog Topic",
        placeholder="e.g. Benefits of professional skin treatments"
    )

    keywords = st.text_input(
        "SEO Keywords",
        placeholder="e.g. skin care, facial treatments, glowing skin"
    )

    word_count = st.selectbox(
        "Blog Length",
        ["500 words", "800 words", "1000 words", "1500 words"]
    )

    if st.button("✨ Generate Blog", use_container_width=True):
        if not topic.strip():
            st.warning("Please enter a blog topic.")
        else:
            with st.spinner("Aesta AI is writing your blog..."):
                try:
                    prompt = f"""
Write an SEO-friendly blog for Aesta Aesthetics.

Topic: {topic}
SEO Keywords: {keywords}
Length: {word_count}

Requirements:
- Write an engaging, professional blog.
- Use appropriate headings and subheadings.
- Naturally include the SEO keywords.
- Write in valid HTML using h2, h3, p, ul and li tags.
- Do not invent business information or make unsupported medical claims.

Return the result in exactly this format:

BLOG_TITLE: Your blog title

BLOG_CONTENT_HTML:
Your complete HTML blog content
"""

                    response = client.chat.completions.create(
                        model=MODEL,
                        messages=[
                            {
                                "role": "system",
                                "content": SYSTEM_PROMPT
                            },
                            {
                                "role": "user",
                                "content": prompt
                            }
                        ]
                    )

                    result = response.choices[0].message.content

                    title_part = result.split(
                        "BLOG_CONTENT_HTML:", 1
                    )

                    if len(title_part) != 2:
                        st.error("Could not format the blog. Please try again.")
                    else:
                        blog_title = title_part[0].replace(
                            "BLOG_TITLE:", ""
                        ).strip()

                        blog_html = title_part[1].strip()

                        st.session_state.blog_title = blog_title
                        st.session_state.blog_html = blog_html

                        st.success("Blog generated successfully!")

                except Exception as e:
                    st.error(f"Blog generation failed: {e}")

    # BLOG EDITOR
    if "blog_title" in st.session_state:
        st.divider()
        st.subheader("✏️ Edit Your Blog")

        edited_title = st.text_input(
            "Blog Title",
            value=st.session_state.blog_title
        )

        edited_content = st.text_area(
            "Blog HTML Content",
            value=st.session_state.blog_html,
            height=350
        )

        st.subheader("👀 Blog Preview")
        st.markdown(edited_content, unsafe_allow_html=True)

        st.divider()
        st.subheader("🌐 WordPress Publishing")

        approved = st.checkbox(
            "I have reviewed and approved this blog for publishing."
        )

        if st.button("🔗 Test WordPress Connection"):
            try:
                site = st.secrets["WP_SITE_URL"].rstrip("/")
                username = st.secrets["WP_USERNAME"]
                password = st.secrets["WP_APP_PASSWORD"].replace(" ", "")

                response = requests.get(
                    site + "/wp-json/wp/v2/users/me",
                    params={"context": "edit"},
                    auth=(username, password),
                    timeout=30
                )

                if response.status_code == 200:
                    st.success("WordPress connection successful!")
                else:
                    st.error(
                        f"Connection failed: {response.status_code} "
                        f"- {response.text[:300]}"
                    )

            except Exception as e:
                st.error(f"WordPress connection error: {e}")

        if st.button("🚀 Publish Blog to WordPress", use_container_width=True):
            if not approved:
                st.warning("Please approve the blog before publishing.")
            elif not edited_title.strip() or not edited_content.strip():
                st.warning("Blog title and content cannot be empty.")
            else:
                try:
                    site = st.secrets["WP_SITE_URL"].rstrip("/")
                    username = st.secrets["WP_USERNAME"]
                    password = st.secrets["WP_APP_PASSWORD"].replace(" ", "")

                    with st.spinner("Publishing your blog..."):
                        response = requests.post(
                            site + "/wp-json/wp/v2/posts",
                            auth=(username, password),
                            json={
                                "title": edited_title,
                                "content": edited_content,
                                "status": "publish"
                            },
                            timeout=60
                        )

                    if response.status_code == 201:
                        post = response.json()
                        st.success("🎉 Your blog is published!")
                        st.markdown(
                            f"[View Published Blog]({post['link']})"
                        )
                    else:
                        st.error(
                            f"Publishing failed: {response.status_code}"
                        )
                        st.code(response.text[:1000])

                except Exception as e:
                    st.error(f"Publishing error: {e}")

