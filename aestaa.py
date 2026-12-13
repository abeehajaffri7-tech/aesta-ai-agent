import streamlit as st
import requests
import json
import re
from requests.auth import HTTPBasicAuth
from openai import OpenAI
from html import escape

# ==========================================
# PAGE CONFIGURATION
# ==========================================
st.set_page_config(
    page_title="Aesta AI",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# CUSTOM DESIGN
# ==========================================
st.markdown("""
<style>
.stApp { background-color: #faf8f6; }
[data-testid="stSidebar"] {
    background-color: #f1eae6;
    border-right: 1px solid #e8dcd5;
}
.main-title { font-size: 32px; font-weight: 700; color: #513d3b; }
.subtitle { color: #927a75; font-size: 14px; }
.stButton button {
    border-radius: 12px;
    border: 1px solid #e5d6d0;
    background-color: #fffdfb;
    color: #594542;
}
.stButton button:hover {
    background-color: #eadbd5;
    color: #513d3b;
    border-color: #d8bdb2;
}
.stTextInput input, .stTextArea textarea { border-radius: 10px; }
h1, h2, h3 { color: #513d3b; }
[data-testid="stChatMessage"] { border-radius: 15px; }
</style>
""", unsafe_allow_html=True)

# ==========================================
# AI CONNECTION
# ==========================================
try:
    client = OpenAI(
        api_key=st.secrets["GROQ_API_KEY"],
        base_url="https://api.groq.com/openai/v1"
    )
except Exception:
    st.error("GROQ_API_KEY is missing. Check Streamlit Secrets.")
    st.stop()

MODEL = "openai/gpt-oss-120b"

SYSTEM_PROMPT = """
You are Aesta AI, the professional marketing, content and SEO assistant for Aesta Aesthetics.
You can help with SEO content, beauty/aesthetics marketing, social media, Google Business Profile,
marketing strategy, keyword research and blog writing.
Write naturally, clearly and professionally. Prioritize helpful human-focused content.
Never invent business addresses, prices, treatments, qualifications or medical claims.
Do not claim that you have published anything unless the application confirms successful publication.
When the user asks for a blog, the application will create and save a structured blog draft.
"""

# ==========================================
# SESSION STATE
# ==========================================
if "chats" not in st.session_state:
    st.session_state.chats = {}
if "active_chat" not in st.session_state:
    st.session_state.active_chat = None


def create_chat():
    chat_id = str(len(st.session_state.chats)) + "_" + str(
        len(st.session_state.chats) * 7919 + 123
    )
    st.session_state.chats[chat_id] = {
        "title": "New Chat",
        "messages": [],
        "draft_blog": None
    }
    st.session_state.active_chat = chat_id


if st.session_state.active_chat is None or st.session_state.active_chat not in st.session_state.chats:
    create_chat()

# ==========================================
# WORDPRESS FUNCTIONS
# ==========================================
def get_wp_credentials():
    site = st.secrets["WP_SITE_URL"].rstrip("/")
    username = st.secrets["WP_USERNAME"]
    password = st.secrets["WP_APP_PASSWORD"].replace(" ", "")
    return site, HTTPBasicAuth(username, password)


def upload_wp_image(image_bytes, filename, alt_text):
    site, auth = get_wp_credentials()
    response = requests.post(
        site + "/wp-json/wp/v2/media",
        data=image_bytes,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Type": "image/jpeg"
        },
        auth=auth,
        timeout=120
    )
    response.raise_for_status()
    media = response.json()

    alt_response = requests.post(
        site + f"/wp-json/wp/v2/media/{media['id']}",
        json={"alt_text": alt_text},
        auth=auth,
        timeout=40
    )
    alt_response.raise_for_status()
    return {"id": media["id"], "url": media["source_url"]}


def get_existing_posts():
    site, auth = get_wp_credentials()
    response = requests.get(
        site + "/wp-json/wp/v2/posts",
        params={
            "per_page": 100,
            "status": "publish",
            "_fields": "id,title,link"
        },
        auth=auth,
        timeout=40
    )
    response.raise_for_status()
    return response.json()

# ==========================================
# BLOG WRITING + SEO
# ==========================================
def generate_blog_from_prompt(user_prompt, posts):
    available_links = []
    for post in posts:
        available_links.append({
            "title": post.get("title", {}).get("rendered", ""),
            "url": post.get("link", "")
        })

    prompt = f"""
The user wants you to write a complete SEO-optimized blog for Aesta Aesthetics.
Follow the user's instructions below. If they do not specify a word count, aim for about 1000 words.
If they do not specify a primary keyword, infer one sensible focus keyphrase from the topic.
Use secondary keywords naturally. Write accurate, helpful content and avoid unsupported medical claims.
Use valid HTML in the content field. Add a useful introduction, clear H2/H3 headings, conclusion,
and FAQs where appropriate. Include 2-4 relevant internal links ONLY from the exact URLs below.
Never invent internal URLs. The SEO meta description must be no longer than 160 characters.

USER'S INSTRUCTIONS:
{user_prompt}

EXISTING WEBSITE ARTICLES (use only relevant exact URLs):
{json.dumps(available_links, ensure_ascii=False)}

Return ONLY valid JSON in this exact structure:
{{
  "title": "Blog title",
  "content": "<p>Introduction...</p><h2>...</h2>",
  "focus_keyphrase": "Primary focus keyphrase",
  "seo_title": "SEO title",
  "meta_description": "Meta description under 160 characters",
  "secondary_keywords": ["keyword one", "keyword two"],
  "topic": "Short topic for photo search"
}}
"""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ],
        temperature=0.5
    )
    result = response.choices[0].message.content.strip()
    result = re.sub(r"^```(?:json)?\s*", "", result)
    result = re.sub(r"\s*```$", "", result)
    return json.loads(result)

# ==========================================
# REAL PHOTO SEARCH (PIXABAY)
# ==========================================
def find_real_photos(search_term, count=3):
    """Search real photographer photos through Pixabay API. No AI image generation."""
    api_key = st.secrets.get("PIXABAY_API_KEY", "")
    if not api_key:
        return []

    response = requests.get(
        "https://pixabay.com/api/",
        params={
            "key": api_key,
            "q": search_term,
            "image_type": "photo",
            "orientation": "horizontal",
            "safesearch": "true",
            "per_page": count
        },
        timeout=40
    )
    response.raise_for_status()
    hits = response.json().get("hits", [])
    results = []
    for photo in hits[:count]:
        image_url = photo.get("largeImageURL") or photo.get("webformatURL")
        if image_url:
            results.append({
                "url": image_url,
                "photographer": photo.get("user", "Pixabay contributor"),
                "page": photo.get("pageURL", "")
            })
    return results


def download_and_upload_photo(photo, filename, alt_text):
    image_response = requests.get(photo["url"], timeout=60)
    image_response.raise_for_status()
    uploaded = upload_wp_image(image_response.content, filename, alt_text)
    return uploaded

# ==========================================
# PUBLISH BLOG
# ==========================================
def publish_blog(blog):
    site, auth = get_wp_credentials()
    title = blog["title"]
    content = blog["content"]
    topic = blog.get("topic") or title
    focus_keyphrase = blog["focus_keyphrase"]
    seo_title = blog["seo_title"]
    meta_description = blog["meta_description"][:160]

    featured_media_id = None
    photo_note = ""
    photos = find_real_photos(topic, 3)

    if photos:
        uploaded_photos = []
        for index, photo in enumerate(photos):
            alt_text = f"{topic} - real editorial photograph"
            uploaded_photos.append(
                download_and_upload_photo(
                    photo,
                    f"aesta-blog-{index + 1}.jpg",
                    alt_text
                )
            )

        featured_media_id = uploaded_photos[0]["id"]
        inline_html = "".join(
            f'<figure><img src="{item["url"]}" alt="{escape(topic)} - editorial photograph" loading="lazy"></figure>'
            for item in uploaded_photos[1:]
        )
        paragraphs = content.split("</p>", 2)
        if len(paragraphs) >= 2:
            content = paragraphs[0] + "</p>" + inline_html + paragraphs[1] + "</p>" + paragraphs[2]
        else:
            content += inline_html
        photo_note = "Real photographer photos from Pixabay were added to the post."
        credits = "".join(
            f'<p class="aesta-photo-credit">Photo: <a href="{escape(photo["page"], quote=True)}" target="_blank" rel="noopener">Pixabay / {escape(photo["photographer"])}</a></p>'
            for photo in photos
        )
        content += credits
    else:
        photo_note = "No Pixabay photos were added. Check that PIXABAY_API_KEY is saved in Streamlit Secrets."

    post_data = {
        "title": title,
        "content": content,
        "status": "publish",
        "meta": {
            "_yoast_wpseo_focuskw": focus_keyphrase,
            "_yoast_wpseo_title": seo_title,
            "_yoast_wpseo_metadesc": meta_description
        }
    }
    if featured_media_id:
        post_data["featured_media"] = featured_media_id

    response = requests.post(
        site + "/wp-json/wp/v2/posts",
        auth=auth,
        json=post_data,
        timeout=60
    )
    response.raise_for_status()
    if response.status_code not in (200, 201):
        raise Exception(f"WordPress returned status {response.status_code}: {response.text[:1000]}")
    return response.json(), photo_note

# ==========================================
# CHAT INTENT ROUTING
# ==========================================
def is_blog_request(text):
    text_lower = text.lower()
    blog_words = ["blog", "article", "SEO post", "website post"]
    action_words = ["write", "create", "draft", "generate", "likh", "bana", "tayyar"]
    return any(word in text_lower for word in blog_words) and any(word in text_lower for word in action_words)


def is_publish_request(text):
    text_lower = text.lower().strip()
    phrases = [
        "publish it", "publish this", "publish the blog", "publish blog",
        "post it", "send it live", "go live", "publish now",
        "isko publish", "publish krdo", "publish kar do", "publish kardo",
        "blog publish", "ab publish"
    ]
    return any(phrase in text_lower for phrase in phrases)


def normal_chat_reply(messages):
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": SYSTEM_PROMPT}] + messages,
        temperature=0.6
    )
    return response.choices[0].message.content

# ==========================================
# SIDEBAR - CHAT HISTORY
# ==========================================
with st.sidebar:
    st.markdown("<h2 style='color:#513d3b;'>✨ Aesta AI</h2>", unsafe_allow_html=True)
    st.caption("Your personal marketing assistant")

    if st.button("＋ New Chat", use_container_width=True):
        create_chat()
        st.rerun()

    st.divider()
    st.markdown("### Chat History")
    for chat_id, chat in list(st.session_state.chats.items()):
        col1, col2 = st.columns([5, 1])
        with col1:
            if st.button(
                chat["title"][:30],
                key="open_" + chat_id,
                use_container_width=True
            ):
                st.session_state.active_chat = chat_id
                st.rerun()
        with col2:
            if st.button("×", key="delete_" + chat_id):
                del st.session_state.chats[chat_id]
                if st.session_state.active_chat == chat_id:
                    st.session_state.active_chat = None
                st.rerun()
    st.divider()
    st.caption("Aesta Aesthetics | AI Marketing Agent")

# ==========================================
# ONE AI CHAT - WRITE, EDIT AND PUBLISH
# ==========================================
active_id = st.session_state.active_chat
current_chat = st.session_state.chats[active_id]

st.markdown(
    "<div class='main-title'>Aesta AI</div>"
    "<div class='subtitle'>Your creative marketing partner. Ask me to write it, improve it or publish it.</div>",
    unsafe_allow_html=True
)
st.divider()

if not current_chat["messages"]:
    st.markdown("### Welcome to Aesta AI ✨")
    st.write("Tell me what you need. For example: ‘Write a 1000-word SEO blog about skin rejuvenation’ — then, when you're ready, simply say ‘Publish it’. ")

for message in current_chat["messages"]:
    with st.chat_message(message["role"]):
        st.markdown(message["content"], unsafe_allow_html=(message["role"] == "assistant"))

# Show current draft details within the same chat, not a separate publisher section.
if current_chat.get("draft_blog"):
    draft = current_chat["draft_blog"]
    with st.expander("📝 Current blog draft and SEO details", expanded=False):
        st.markdown(f"### {draft['title']}")
        st.markdown(draft["content"], unsafe_allow_html=True)
        st.caption(f"Focus keyphrase: {draft['focus_keyphrase']}")
        st.caption(f"SEO title: {draft['seo_title']}")
        st.caption(f"Meta description: {draft['meta_description']}")

user_input = st.chat_input("Message Aesta AI — write, edit or publish...")

if user_input:
    current_chat["messages"].append({"role": "user", "content": user_input})
    if current_chat["title"] == "New Chat":
        current_chat["title"] = user_input[:30]

    with st.chat_message("user"):
        st.markdown(user_input)

    with st.chat_message("assistant"):
        try:
            if is_publish_request(user_input):
                if not current_chat.get("draft_blog"):
                    answer = "I don't have a blog draft in this chat yet. Tell me the topic and ask me to write the blog first."
                    st.markdown(answer)
                else:
                    with st.spinner("Publishing your blog to WordPress..."):
                        published, photo_note = publish_blog(current_chat["draft_blog"])
                    answer = (
                        "🎉 **Your blog has been published successfully!**\n\n"
                        f"**[View published blog]({published.get('link', '')})**\n\n"
                        f"{photo_note}"
                    )
                    current_chat["draft_blog"] = None
                    st.markdown(answer)

            elif is_blog_request(user_input):
                with st.spinner("Writing your SEO blog and preparing its SEO details..."):
                    try:
                        posts = get_existing_posts()
                    except Exception:
                        posts = []
                    blog = generate_blog_from_prompt(user_input, posts)
                    required = ["title", "content", "focus_keyphrase", "seo_title", "meta_description"]
                    if not all(blog.get(key) for key in required):
                        raise ValueError("The generated blog is missing one or more required SEO fields.")
                    blog.setdefault("secondary_keywords", [])
                    blog.setdefault("topic", blog["title"])
                    current_chat["draft_blog"] = blog

                answer = (
                    f"✅ **Your blog draft is ready!**\n\n"
                    f"### {blog['title']}\n\n"
                    f"{blog['content']}\n\n"
                    f"---\n"
                    f"**Focus keyphrase:** {blog['focus_keyphrase']}  \n"
                    f"**SEO title:** {blog['seo_title']}  \n"
                    f"**Meta description:** {blog['meta_description']}\n\n"
                    "Read it through. If you want it published, just say **‘Publish it’**. "
                    "You won't need to enter the topic or SEO details again."
                )
                st.markdown(answer, unsafe_allow_html=True)

            else:
                answer = normal_chat_reply(current_chat["messages"])
                st.markdown(answer)

            current_chat["messages"].append({"role": "assistant", "content": answer})

        except Exception as e:
            error_message = f"I couldn't complete that action: {e}"
            st.error(error_message)
            current_chat["messages"].append({"role": "assistant", "content": error_message})

    st.rerun()
