import streamlit as st
import anthropic
import json
import re

# ── Page config ────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="LinkedIn Content Studio",
    page_icon="💼",
    layout="centered",
    initial_sidebar_state="expanded",
)

# ── Constants ──────────────────────────────────────────────────────────────
STYLE_PRESETS = {
    "Thought Leader": "Bold opinions, contrarian takes, industry predictions",
    "Storyteller":    "Personal anecdotes, lessons learned, narrative arcs",
    "Educator":       "How-tos, frameworks, actionable insights",
    "Provocateur":    "Challenging assumptions, sparking debate",
    "Connector":      "Community-building, celebrating others, inclusive tone",
}

POST_HOOKS = ["Question", "Insight", "Opinion", "Statistic", "Story"]

POST_LENGTHS = {
    "Short (50–100 words)":         "50–100 words — punchy and scroll-stopping",
    "Standard (150–250 words)":     "150–250 words — balanced depth",
    "Long-form (300–400 words)":    "300–400 words — thought leadership depth",
}

COMMENT_ANGLES = {
    "Add a fresh angle":        "Extend with a perspective they missed",
    "Respectfully challenge":   "Push back with evidence or a counter-view",
    "Validate with experience": "Agree and reinforce with your own expertise",
    "Ask a sharp question":     "Probe deeper to show strategic thinking",
    "Back it with data":        "Ground the discussion in stats or research",
}

TONE_OPTIONS = ["Very Formal", "Professional", "Balanced", "Conversational", "Casual"]

INDUSTRIES = ["Sales", "Consulting", "Finance", "Technology", "Marketing",
              "HR & Talent", "Real Estate", "Legal"]

# ── Helpers ────────────────────────────────────────────────────────────────
def get_client() -> anthropic.Anthropic:
    """Return Anthropic client using the key from Streamlit secrets."""
    return anthropic.Anthropic(api_key=st.secrets["ANTHROPIC_API_KEY"])


def call_claude(messages: list, system: str = "", max_tokens: int = 4000) -> str:
    """Call Claude and return the full text response."""
    client = get_client()
    kwargs = dict(
        model="claude-sonnet-4-6",
        max_tokens=max_tokens,
        messages=messages,
    )
    if system:
        kwargs["system"] = system
    response = client.messages.create(**kwargs)
    return "".join(block.text for block in response.content if hasattr(block, "text"))


def call_claude_with_search(prompt: str, max_tokens: int = 2000) -> str:
    """Call Claude with web search tool enabled."""
    client = get_client()
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=max_tokens,
        tools=[{"type": "web_search_20250305", "name": "web_search"}],
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(
        block.text for block in response.content
        if hasattr(block, "text") and block.type == "text"
    )


def parse_json(raw: str, kind: str = "array"):
    """Strip markdown fences and parse JSON array or object."""
    clean = re.sub(r"```json\s*|\s*```", "", raw).strip()
    pattern = r"\[[\s\S]*\]" if kind == "array" else r"\{[\s\S]*\}"
    match = re.search(pattern, clean)
    if not match:
        raise ValueError("No JSON found in response")
    return json.loads(match.group())


def profile_context(profile: dict) -> str:
    """Build a BDM profile string to inject into prompts."""
    if not profile.get("industry") and not profile.get("role"):
        return ""
    style_desc = STYLE_PRESETS.get(profile.get("style", ""), "")
    lines = ["BDM PROFILE:"]
    if profile.get("name"):
        lines.append(f"- Name: {profile['name']}")
    if profile.get("industry"):
        lines.append(f"- Industry: {profile['industry']}")
    if profile.get("role"):
        lines.append(f"- Role & Expertise: {profile['role']}")
    if profile.get("style"):
        lines.append(f"- Writing style: {profile['style']} — {style_desc}")
    if profile.get("style_notes"):
        lines.append(f"- Style notes: {profile['style_notes']}")
    return "\n".join(lines)


# ── Session state defaults ─────────────────────────────────────────────────
def init_state():
    defaults = {
        "profile":          {},
        "posts":            [],
        "comments":         [],
        "fetched_article":  None,
        "fetched_post":     None,
        "regen_index":      None,
        "tweak_index":      None,
        "tweak_tone":       "Balanced",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()


# ── Sidebar — BDM Profile ──────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 👤 Your BDM Profile")
    st.caption("Set once. Applied to every generation.")

    p = st.session_state.profile

    name = st.text_input("Your Name (optional)", value=p.get("name", ""),
                         placeholder="e.g. Alex Chen")
    industry = st.selectbox("Industry", [""] + INDUSTRIES,
                            index=([""] + INDUSTRIES).index(p.get("industry", "")) if p.get("industry") in INDUSTRIES else 0)
    role = st.text_input("Role & Expertise", value=p.get("role", ""),
                         placeholder="e.g. Senior BDM, 10 yrs in enterprise SaaS")
    style = st.selectbox("Default Writing Style", [""] + list(STYLE_PRESETS.keys()),
                         index=([""] + list(STYLE_PRESETS.keys())).index(p.get("style", "")) if p.get("style") in STYLE_PRESETS else 0)
    if style:
        st.caption(f"_{STYLE_PRESETS[style]}_")
    style_notes = st.text_input("Personal Style Notes (optional)", value=p.get("style_notes", ""),
                                placeholder="e.g. British English, no bullet points…")

    if st.button("💾 Save Profile", use_container_width=True, type="primary"):
        st.session_state.profile = {
            "name": name, "industry": industry,
            "role": role, "style": style, "style_notes": style_notes,
        }
        st.success("Profile saved!")

    profile_complete = bool(st.session_state.profile.get("industry") and
                            st.session_state.profile.get("role"))
    if profile_complete:
        st.success(f"✓ Profile active — {st.session_state.profile.get('name') or st.session_state.profile.get('industry', '')}")
    else:
        st.info("Complete your profile for personalised results.")


# ── Header ─────────────────────────────────────────────────────────────────
st.markdown("# 💼 LinkedIn Content Studio")
st.markdown("Write original posts or craft expert comments that position you as the authority in the room.")
st.divider()


# ── Tabs ───────────────────────────────────────────────────────────────────
tab_post, tab_comment = st.tabs(["✏️  Write a Post", "💬  Comment on a Post"])


# ═══════════════════════════════════════════════════════════════════════════
# TAB 1 — WRITE A POST
# ═══════════════════════════════════════════════════════════════════════════
with tab_post:

    # ── Content source ─────────────────────────────────────────────────────
    st.markdown("### Content Source")
    input_mode = st.radio("Input type", ["Paste text", "Article URL"],
                          horizontal=True, label_visibility="collapsed")

    article_content = ""

    if input_mode == "Paste text":
        article_text = st.text_area(
            "Article or Prompt",
            height=180,
            placeholder="Paste an article, blog post, key ideas, or just describe a topic…",
            label_visibility="collapsed",
        )
        article_content = article_text

    else:
        url_col, btn_col = st.columns([4, 1])
        with url_col:
            article_url = st.text_input("Article URL", placeholder="https://…",
                                        label_visibility="collapsed")
        with btn_col:
            fetch_article = st.button("Fetch", use_container_width=True)

        if fetch_article and article_url:
            with st.spinner("Fetching article…"):
                try:
                    raw = call_claude_with_search(
                        f"""Fetch and summarise the article at: {article_url}

Return ONLY a JSON object, no markdown fences:
{{"title":"article title","summary":"3-5 sentence summary","keyTakeaways":["point 1","point 2","point 3"]}}"""
                    )
                    st.session_state.fetched_article = parse_json(raw, "object")
                except Exception as e:
                    st.error(f"Couldn't fetch that URL. Try pasting the text instead. ({e})")

        if st.session_state.fetched_article:
            fa = st.session_state.fetched_article
            st.success(f"✓ **{fa.get('title', 'Article fetched')}**")
            st.caption(fa.get("summary", ""))
            article_content = (
                f"Title: {fa.get('title')}\n"
                f"Summary: {fa.get('summary')}\n"
                f"Key takeaways: {'; '.join(fa.get('keyTakeaways', []))}"
            )

    st.divider()

    # ── Generation settings ────────────────────────────────────────────────
    st.markdown("### Settings")

    col1, col2 = st.columns(2)

    with col1:
        post_length = st.radio("Post Length", list(POST_LENGTHS.keys()), index=1)
        num_posts   = st.slider("Number of Posts", 1, 6, 3)

    with col2:
        hooks = st.multiselect(
            "Engagement Hooks",
            POST_HOOKS,
            default=["Question", "Insight", "Opinion"],
            help="The type of opening hook to use across your posts",
        )
        # Override style for this session only if no profile style set
        override_style = st.selectbox(
            "Writing Style (override)",
            ["Use profile default"] + list(STYLE_PRESETS.keys()),
        )

    # ── Generate ───────────────────────────────────────────────────────────
    st.divider()
    gen_btn = st.button("✨ Generate Posts", type="primary", use_container_width=True)

    if gen_btn:
        if not article_content.strip():
            st.error("Paste an article, enter a URL, or describe a topic first.")
        elif not hooks:
            st.error("Select at least one engagement hook.")
        else:
            prof = st.session_state.profile
            active_style = (
                override_style if override_style != "Use profile default"
                else prof.get("style", "Thought Leader")
            )
            style_desc = STYLE_PRESETS.get(active_style, "")
            length_spec = POST_LENGTHS[post_length]

            prompt = f"""Write exactly {num_posts} distinct LinkedIn posts based on the content below.

{profile_context(prof)}

WRITING STYLE: {active_style} — {style_desc}
HOOKS TO USE (distribute across posts): {', '.join(hooks)}
LENGTH: {length_spec}

RULES:
1. Scroll-stopping first line — no "I" to start, no "Great news!"
2. Short paragraphs (1–3 lines), generous white space
3. End with a question or CTA to drive comments
4. Specific and human — not marketing copy
5. Each post takes a DIFFERENT angle
6. End with 2–3 hashtags

CONTENT:
{article_content}

Return ONLY a JSON array, no markdown fences:
[{{"hookType":"Question|Insight|Opinion|Statistic|Story","content":"full post text including hashtags","tags":["tag1","tag2"]}}]"""

            with st.spinner(f"Generating {num_posts} posts…"):
                try:
                    raw = call_claude(
                        messages=[{"role": "user", "content": prompt}],
                        system="You are an expert LinkedIn ghostwriter for senior BDMs. Write authentically and specifically — never generic or corporate.",
                    )
                    st.session_state.posts = parse_json(raw)
                except Exception as e:
                    st.error(f"Generation failed: {e}")

    # ── Display posts ──────────────────────────────────────────────────────
    if st.session_state.posts:
        st.divider()
        st.markdown(f"### Your Posts &nbsp; <span style='font-size:14px;color:#999'>{len(st.session_state.posts)} generated · regenerate any post individually below</span>", unsafe_allow_html=True)

        for i, post in enumerate(st.session_state.posts):
            with st.container(border=True):
                # Header row
                h_col1, h_col2, h_col3 = st.columns([2, 1, 1])
                with h_col1:
                    st.markdown(f"**Post {i+1}** &nbsp; `{post.get('hookType','')}`", unsafe_allow_html=True)
                with h_col2:
                    tags = " ".join(f"#{t}" for t in post.get("tags", []))
                    st.caption(tags)
                with h_col3:
                    regen = st.button("↻ Regenerate", key=f"regen_{i}")

                # Content
                content = post.get("content", "")
                st.text_area(
                    f"post_content_{i}",
                    value=content,
                    height=max(120, min(400, len(content) // 2)),
                    label_visibility="collapsed",
                    key=f"post_text_{i}",
                )
                st.caption(f"{len(content)} characters")

                # ── Tone tweak ─────────────────────────────────────────────
                with st.expander("🎚️ Adjust tone"):
                    tone_col, apply_col = st.columns([3, 1])
                    with tone_col:
                        new_tone = st.select_slider(
                            "Tone",
                            options=TONE_OPTIONS,
                            value="Balanced",
                            key=f"tone_slider_{i}",
                            label_visibility="collapsed",
                        )
                    with apply_col:
                        apply_tone = st.button("Apply", key=f"apply_tone_{i}")

                    if apply_tone:
                        with st.spinner("Rewriting tone…"):
                            try:
                                tweaked = call_claude(
                                    messages=[{"role": "user", "content": f"""Rewrite this LinkedIn post with a tone of "{new_tone}". Keep the same core message, structure, and approximate length. Return ONLY the rewritten post text — no JSON, no commentary.

ORIGINAL:
{content}"""}]
                                )
                                st.session_state.posts[i]["content"] = tweaked.strip()
                                st.rerun()
                            except Exception as e:
                                st.error(f"Tone tweak failed: {e}")

                # ── Regenerate ─────────────────────────────────────────────
                if regen:
                    existing_hooks = [p.get("hookType") for p in st.session_state.posts]
                    prof = st.session_state.profile
                    active_style = prof.get("style", "Thought Leader")
                    length_spec  = POST_LENGTHS[post_length]

                    with st.spinner("Regenerating post…"):
                        try:
                            raw = call_claude(
                                messages=[{"role": "user", "content": f"""Write ONE new LinkedIn post based on this content. Use a DIFFERENT angle and hook from these already used: {', '.join(existing_hooks)}.

{profile_context(prof)}
WRITING STYLE: {active_style}
LENGTH: {length_spec}

CONTENT: {article_content}

Return ONLY a JSON object, no markdown:
{{"hookType":"Question|Insight|Opinion|Statistic|Story","content":"full post text","tags":["tag1","tag2"]}}"""}]
                            )
                            st.session_state.posts[i] = parse_json(raw, "object")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Regeneration failed: {e}")


# ═══════════════════════════════════════════════════════════════════════════
# TAB 2 — COMMENT ON A POST
# ═══════════════════════════════════════════════════════════════════════════
with tab_comment:

    st.markdown("### Post to Comment On")

    url_c, btn_c = st.columns([4, 1])
    with url_c:
        li_url = st.text_input("LinkedIn Post URL",
                               placeholder="https://www.linkedin.com/posts/…",
                               label_visibility="collapsed")
    with btn_c:
        fetch_li = st.button("Fetch", key="fetch_li", use_container_width=True)

    if fetch_li and li_url:
        with st.spinner("Fetching post…"):
            try:
                raw = call_claude_with_search(
                    f"""Search for and summarise this LinkedIn post: {li_url}
Return ONLY a JSON object, no markdown:
{{"author":"name or Unknown","summary":"2-3 sentence summary","keyPoints":["p1","p2","p3"],"topic":"one-line topic"}}"""
                )
                st.session_state.fetched_post = parse_json(raw, "object")
            except Exception:
                st.warning("Couldn't auto-fetch (LinkedIn requires login). Paste the post text below.")

    if st.session_state.fetched_post:
        fp = st.session_state.fetched_post
        st.success(f"✓ **{fp.get('topic', 'Post detected')}**")
        st.caption(fp.get("summary", ""))

    st.markdown("**Or paste post text directly**")
    post_text = st.text_area(
        "Post text",
        height=150,
        placeholder="Paste the LinkedIn post you want to comment on…",
        label_visibility="collapsed",
    )

    st.divider()
    st.markdown("### Comment Settings")

    cc1, cc2 = st.columns(2)
    with cc1:
        angles = st.multiselect(
            "Comment Angles",
            list(COMMENT_ANGLES.keys()),
            default=["Add a fresh angle", "Validate with experience"],
        )
        num_comments = st.slider("Number of Comments", 1, 5, 3)
    with cc2:
        st.markdown("**Angle descriptions**")
        for angle, desc in COMMENT_ANGLES.items():
            if angle in angles:
                st.caption(f"**{angle}:** {desc}")

    st.divider()
    comment_btn = st.button("✨ Generate Comments", type="primary",
                            use_container_width=True, key="gen_comments")

    if comment_btn:
        fp = st.session_state.fetched_post
        source = (
            f"Topic: {fp.get('topic')}\nAuthor: {fp.get('author')}\n"
            f"Summary: {fp.get('summary')}\nKey points: {'; '.join(fp.get('keyPoints', []))}"
            if fp else post_text.strip()
        )
        if not source:
            st.error("Provide post content — fetch the URL or paste the text.")
        elif not angles:
            st.error("Select at least one comment angle.")
        else:
            angle_labels = ", ".join(angles)
            prof = st.session_state.profile

            prompt = f"""Write {num_comments} LinkedIn comments for a BDM responding to this post.

{profile_context(prof)}
ANGLES TO USE (distribute): {angle_labels}

POST:
{source}

NON-NEGOTIABLE RULES:
1. NEVER open with "Great post", "Love this", "Thanks for sharing"
2. Demonstrate domain knowledge — reference real trends, frameworks, data, or experience
3. Be specific — vague comments destroy credibility
4. 3–5 sentences max
5. End with a sharp observation or genuine question
6. Each comment takes a DIFFERENT angle

Return ONLY a JSON array, no markdown:
[{{"angle":"label","credibilitySignal":"Domain expertise|Market insight|Data point|Strategic framing|Lived experience","content":"comment text","whyItWorks":"one sentence on why this positions the BDM well"}}]"""

            with st.spinner(f"Generating {num_comments} comments…"):
                try:
                    raw = call_claude(
                        messages=[{"role": "user", "content": prompt}],
                        system="You craft LinkedIn comments that position BDMs as credible authorities. Authority is shown through specificity and domain knowledge, never empty praise.",
                    )
                    st.session_state.comments = parse_json(raw)
                except Exception as e:
                    st.error(f"Generation failed: {e}")

    # ── Display comments ───────────────────────────────────────────────────
    if st.session_state.comments:
        st.divider()
        st.markdown(f"### Your Comments")

        for i, comment in enumerate(st.session_state.comments):
            with st.container(border=True):
                cm1, cm2 = st.columns([2, 2])
                with cm1:
                    st.markdown(f"**Comment {i+1}** &nbsp; `{comment.get('angle','')}`", unsafe_allow_html=True)
                with cm2:
                    sig = comment.get("credibilitySignal", "")
                    if sig:
                        st.caption(f"🎯 {sig}")

                content = comment.get("content", "")
                st.text_area(
                    f"comment_content_{i}",
                    value=content,
                    height=max(100, min(300, len(content) // 2)),
                    label_visibility="collapsed",
                    key=f"comment_text_{i}",
                )
                st.caption(f"{len(content)} chars")

                why = comment.get("whyItWorks", "")
                if why:
                    st.info(f"💡 **Why this works:** {why}")
