# LinkedIn Content Studio

A Streamlit app for BDMs to generate LinkedIn posts and expert comments, powered by Claude.

## Features

- **Write a Post** — paste text or fetch any article URL, choose length, style, hooks, then generate and regenerate individual posts
- **Comment on a Post** — fetch a LinkedIn post URL or paste text, generate credibility-first comments with angle controls
- **BDM Profile** — saved in sidebar, auto-applied to every generation
- **Tone Slider** — adjust formality of any post after generation
- **Regenerate** — swap out individual posts without redoing the whole batch

## Deploy to Streamlit Community Cloud

### 1. Push to GitHub

```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/linkedin-studio.git
git push -u origin main
```

### 2. Deploy on Streamlit

1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Click **New app**
3. Select your GitHub repo and set **Main file path** to `app.py`
4. Click **Advanced settings** → **Secrets** and add:

```toml
ANTHROPIC_API_KEY = "sk-ant-your-key-here"
```

5. Click **Deploy**

### Get your Anthropic API key

Visit [console.anthropic.com](https://console.anthropic.com) → API Keys → Create Key.

## Run locally

```bash
pip install -r requirements.txt
# Add your key to .streamlit/secrets.toml
streamlit run app.py
```
