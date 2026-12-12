import streamlit as st
import requests
import json
import re
import base64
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

.stApp {
    background-color: #faf8f6;
}

[data-testid="stSidebar"] {
    background-color: #f1eae6;
    border-right: 1px solid #e8dcd5;
}

.main-title {
    font-size: 32px;
    font-weight: 700;
    color: #513d3b;
}

.subtitle {
    color: #927a75;
    font-size: 14px;
}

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

.stTextInput input,
.stTextArea textarea {
    border-radius: 10px;
}

h1, h2, h3 {
    color: #513d3b;
}

[data-testid="stChatMessage"] {
    border-radius: 15px;
}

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
You are Aesta AI, a professional marketing and SEO assistant
for Aesta Aesthetics.

Your responsibilities:

- SEO content writing
- Beauty and aesthetics marketing
- Social media content
- Google Business Profile posts
- Marketing strategies
- Blog writing
- Keyword research guidance

Write naturally and professionally.

Never invent:
- Business addresses
- Prices
- Treatments
- Qualifications
- Medical claims

Always prioritize useful content for humans.
"""

# ==========================================
# SESSION STATE
# ==========================================

if "chats" not in st.session_state:
    st.session_state.chats = {}

if "active_chat" not in st.session_state:
    st.session_state.active_chat = None

if "blog_data" not in st.session_state:
    st.session_state.blog_data = None
def generate_ai_image(prompt):
    account_id = st.secrets["CLOUDFLARE_ACCOUNT_ID"]
    api_token = st.secrets["CLOUDFLARE_API_TOKEN"]

    model = "@cf/black-forest-labs/flux-1-schnell"

    url = (
        f"https://api.cloudflare.com/client/v4/accounts/"
        f"{account_id}/ai/run/{model}"
    )

    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json"
    }

    payload = {
        "prompt": prompt
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=120
        )

        response.raise_for_status()
        data = response.json()

        if not data.get("success"):
            raise Exception(data.get("errors", "Cloudflare error"))

        image_base64 = data.get("result", {}).get("image")

        if not image_base64:
            raise Exception("No image returned by Cloudflare")

        return base64.b64decode(image_base64)

    except Exception as e:
        st.error(f"Image generation failed: {e}")
        return None

def create_chat():
    chat_id = str(len(st.session_state.chats)) + "_" + str(
        len(st.session_state.chats) * 7919 + 123
    )

    st.session_state.chats[chat_id] = {
        "title": "New Chat",
        "messages": []
    }

    st.session_state.active_chat = chat_id


if st.session_state.active_chat is None:
    create_chat()

# ==========================================
# SIDEBAR - CHAT HISTORY
# ==========================================

with st.sidebar:

    st.markdown(
        "<h2 style='color:#513d3b;'>✨ Aesta AI</h2>",
        unsafe_allow_html=True
    )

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
            if st.button(
                "×",
                key="delete_" + chat_id
            ):
                del st.session_state.chats[chat_id]

                if st.session_state.active_chat == chat_id:
                    st.session_state.active_chat = None

                st.rerun()

    st.divider()

    st.caption("Aesta Aesthetics | AI Marketing Agent")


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

    media_id = media["id"]

    alt_response = requests.post(
        site + f"/wp-json/wp/v2/media/{media_id}",
        json={"alt_text": alt_text},
        auth=auth,
        timeout=40
    )

    alt_response.raise_for_status()

    return {
        "id": media_id,
        "url": media["source_url"]
    }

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
# BLOG GENERATION
# ==========================================

def generate_blog(topic, primary_keyword, secondary_keywords, word_count, posts):

    available_links = []

    for post in posts:

        title = post.get("title", {}).get("rendered", "")
        link = post.get("link", "")

        available_links.append({
            "title": title,
            "url": link
        })

    prompt = f"""
Create a professional, SEO-optimized blog for Aesta Aesthetics.

TOPIC:
{topic}

PRIMARY KEYWORD:
{primary_keyword}

SECONDARY KEYWORDS:
{secondary_keywords}

WORD COUNT:
Approximately {word_count} words.

EXISTING WEBSITE ARTICLES:
{json.dumps(available_links, ensure_ascii=False)}

SEO INSTRUCTIONS:

1. Include the primary keyword naturally in the SEO title.
2. Use the primary keyword in the introduction.
3. Include secondary keywords naturally throughout the article.
4. Use relevant keywords in suitable H2 and H3 headings.
5. Avoid keyword stuffing.
6. Create a useful, engaging introduction.
7. Organize the blog with clear headings.
8. Include a conclusion.
9. Add FAQs when appropriate.
10. Use valid HTML.
11. Add 2-4 relevant internal links from the supplied website articles.
12. Use ONLY the exact URLs supplied above.
13. Never invent internal links.
14. Use natural anchor text.
15. Never make unsupported medical claims.

Return ONLY valid JSON:

{{
    "title": "Blog title",
    "content": "<h2>Heading</h2><p>Content</p>",
    "focus_keyphrase": "Primary keyword",
    "seo_title": "SEO title",
    "meta_description": "Meta description",
    "secondary_keywords": ["keyword one", "keyword two"]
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
# CHAT AND BLOG TABS
# ==========================================

chat_tab, blog_tab = st.tabs([
    "💬 AI Chat",
    "📝 SEO Blog Publisher"
])


# ==========================================
# AI CHAT
# ==========================================

with chat_tab:

    active_id = st.session_state.active_chat

    if active_id not in st.session_state.chats:
        create_chat()
        active_id = st.session_state.active_chat

    current_chat = st.session_state.chats[active_id]

    st.markdown(
        "<div class='main-title'>Aesta AI</div>"
        "<div class='subtitle'>Your creative marketing partner.</div>",
        unsafe_allow_html=True
    )

    st.divider()

    if not current_chat["messages"]:

        st.markdown("### Welcome to Aesta AI ✨")

        st.write(
            "How can I help you today? Ask me about SEO, "
            "marketing, content creation or business growth."
        )

    for message in current_chat["messages"]:

        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_input = st.chat_input("Message Aesta AI...")

    if user_input:

        current_chat["messages"].append({
            "role": "user",
            "content": user_input
        })

        if current_chat["title"] == "New Chat":
            current_chat["title"] = user_input[:30]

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
                        ] + current_chat["messages"]
                    )

                    answer = response.choices[0].message.content

                    st.markdown(answer)

                    current_chat["messages"].append({
                        "role": "assistant",
                        "content": answer
                    })

                except Exception as e:

                    st.error(f"AI Error: {e}")

        st.rerun()


# ==========================================
# SEO BLOG PUBLISHER
# ==========================================

with blog_tab:

    st.markdown("## 📝 SEO Blog Publisher")

    st.caption(
        "Create SEO-friendly blogs and publish directly to WordPress."
    )

    topic = st.text_input(
        "Blog Topic",
        placeholder="Enter your blog topic"
    )

    primary_keyword = st.text_input(
        "Primary Keyword",
        placeholder="Your main SEO keyword"
    )

    secondary_keywords = st.text_input(
        "Secondary Keywords",
        placeholder="Separate keywords with commas"
    )

    word_count = st.selectbox(
        "Blog Length",
        ["500", "800", "1000", "1500", "2000"]
    )

    if st.button("✨ Generate SEO Blog", use_container_width=True):

        if not topic.strip() or not primary_keyword.strip():

            st.warning("Please enter your topic and primary keyword.")

        else:

            try:

                with st.spinner(
                    "Researching internal links and creating your blog..."
                ):

                    posts = get_existing_posts()

                    blog = generate_blog(
                        topic,
                        primary_keyword,
                        secondary_keywords,
                        word_count,
                        posts
                    )

                    st.session_state.blog_data = blog

                st.success("Your SEO blog is ready!")

            except json.JSONDecodeError:

                st.error("AI returned an invalid response. Please try again.")

            except Exception as e:

                st.error(f"Blog generation error: {e}")

    # ======================================
    # BLOG EDITOR
    # ======================================

    if st.session_state.blog_data:

        blog = st.session_state.blog_data

        st.divider()

        st.subheader("✏️ Edit Your Blog")

        title = st.text_input(
            "Blog Title",
            value=blog["title"],
            key="edit_blog_title"
        )

        content = st.text_area(
            "Blog HTML Content",
            value=blog["content"],
            height=400,
            key="edit_blog_content"
        )

        st.subheader("👀 Blog Preview")

        st.markdown(content, unsafe_allow_html=True)

        st.divider()

        # ==================================
        # YOAST SEO FIELDS
        # ==================================

        st.subheader("🔎 Yoast SEO Settings")

        focus_keyphrase = st.text_input(
            "Focus Keyphrase",
            value=blog["focus_keyphrase"],
            key="edit_focus"
        )

        seo_title = st.text_input(
            "SEO Title",
            value=blog["seo_title"],
            key="edit_seo_title"
        )

        meta_description = st.text_area(
            "Meta Description",
            value=blog["meta_description"],
            max_chars=160,
            key="edit_meta_description"
        )

        st.caption(
            f"Meta description: {len(meta_description)}/160 characters"
        )

        st.write("Secondary Keywords:")

        st.write(", ".join(blog["secondary_keywords"]))

        st.divider()

        approved = st.checkbox(
            "I have reviewed and approved this blog and its SEO details."
        )

        # ==================================
        # WORDPRESS CONNECTION
        # ==================================

        if st.button("🔗 Test WordPress Connection"):

            try:

                site, auth = get_wp_credentials()

                response = requests.get(
                    site + "/wp-json/wp/v2/users/me",
                    params={"context": "edit"},
                    auth=auth,
                    timeout=30
                )

                if response.status_code == 200:

                    st.success("WordPress connection successful!")

                else:

                    st.error(
                        f"WordPress connection failed: {response.status_code}"
                    )

                    st.code(response.text[:1000])

            except Exception as e:

                st.error(f"Connection error: {e}")

        # ==================================
        # PUBLISH BLOG
        # ==================================

        if st.button(
            "🚀 Publish Blog with Yoast SEO",
            use_container_width=True
        ):

            if not approved:

                st.warning("Please approve the blog first.")

            elif not all([
                title.strip(),
                content.strip(),
                focus_keyphrase.strip(),
                seo_title.strip(),
                meta_description.strip()
            ]):

                st.warning("Please complete all required SEO fields.")

            else:

                try:

                    site, auth = get_wp_credentials()
                    with st.spinner("Generating 3 blog images..."):

                        featured_bytes = generate_ai_image(
                            f"Professional luxury aesthetic clinic blog featured image about {title}, premium editorial photography, realistic, elegant composition, no text"
                        )

                        image1_bytes = generate_ai_image(
                            f"Educational editorial image illustrating {topic}, luxury aesthetics clinic, realistic professional photography, no text"
                        )

                        image2_bytes = generate_ai_image(
                            f"Beautiful professional skincare and aesthetics related image about {topic}, premium editorial photography, no text"
                        )

                        if not all([featured_bytes, image1_bytes, image2_bytes]):
                            raise Exception("One or more images could not be generated.")

                        featured_image = upload_wp_image(
                            featured_bytes,
                            "blog-featured.jpg",
                            f"{primary_keyword} featured image"
                        )

                        image1 = upload_wp_image(
                            image1_bytes,
                            "blog-image-1.jpg",
                            f"{topic} educational image"
                        )

                        image2 = upload_wp_image(
                            image2_bytes,
                            "- blog-image-2.jpg",
                            f"{topic} skincare image"
                        )

                        inline_images = (
                            f'<figure><img src="{image1["url"]}" alt="{topic} educational image"></figure>'
                            f'<figure><img src="{image2["url"]}" alt="{topic} skincare image"></figure>'
                        )

                        paragraphs = content.split("</p>", 2)

                        if len(paragraphs) >= 2:
                            content = (
                                paragraphs[0] + "</p>"
                                + inline_images
                                + paragraphs[1] + "</p>"
                                + paragraphs[2]
                            )
                        else:
                            content += inline_images
                    post_data = {
                        "title": title,
                        "content": content,
                        "status": "publish",
                        "featured_media": featured_image["id"],
                        "meta": {
                            "_yoast_wpseo_focuskw": focus_keyphrase,
                            "_yoast_wpseo_title": seo_title,
                            "_yoast_wpseo_metadesc": meta_description
                        }
                    }

                    with st.spinner(
                        "Publishing your blog and saving Yoast SEO..."
                    ):

                        response = requests.post(
                            site + "/wp-json/wp/v2/posts",
                            auth=auth,
                            json=post_data,
                            timeout=60
                        )

                    if response.status_code == 201:

                        published = response.json()

                        st.success("🎉 Your blog has been published!")

                        st.markdown(
                            f"[View Published Blog]({published['link']})"
                        )

                        saved_meta = published.get("meta", {})

                        if all(
                            saved_meta.get(key) == value
                            for key, value in [
                                ("_yoast_wpseo_focuskw", focus_keyphrase),
                                ("_yoast_wpseo_title", seo_title),
                                ("_yoast_wpseo_metadesc", meta_description)
                            ]
                        ):

                            st.success(
                                "All three Yoast SEO fields were saved!"
                            )

                        else:

                            st.warning(
                                "Blog published, but Yoast metadata "
                                "could not be verified. Check the post "
                                "in WordPress."
                            )

                    else:

                        st.error(
                            f"Publishing failed: {response.status_code}"
                        )

                        st.code(response.text[:1500])

                except Exception as e:

                    st.error(f"Publishing error: {e}")
