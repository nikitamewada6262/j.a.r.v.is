# Run:  streamlit run jarvis.py --server.address localhost
import os
import platform
import re
import shutil
import subprocess
import webbrowser
from pathlib import Path

import streamlit as st

try:
    import ollama
except ImportError:
    ollama = None

SYSTEM = platform.system()  # "Windows", "Darwin" (Mac) or "Linux"
HOME = Path.home()

WEBSITES = {
    "google": "https://google.com",
    "youtube": "https://youtube.com",
    "gmail": "https://mail.google.com",
    "github": "https://github.com",
    "leetcode": "https://leetcode.com",
    "whatsapp web": "https://web.whatsapp.com",
}

# Built-in Windows tools (these have no normal shortcut name to search for)
WINDOWS_TOOLS = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "paint": "mspaint.exe",
    "file explorer": "explorer.exe",
    "settings": "ms-settings:",
}

SAFE_FILES = {".pdf", ".txt", ".docx", ".xlsx", ".pptx", ".png", ".jpg", ".mp3", ".mp4"}


def launch(path):
    """Open a file, folder or program without using a shell."""
    if SYSTEM == "Windows":
        os.startfile(path)
    elif SYSTEM == "Darwin":
        subprocess.run(["open", str(path)], check=True)
    else:
        subprocess.Popen(["xdg-open", str(path)])


def find_shortcut(name):
    """Search installed apps."""
    if SYSTEM == "Windows":
        roots = [
            Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu",
            Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu",
            HOME / "Desktop",
        ]
        pattern = "*.lnk"
    elif SYSTEM == "Darwin":
        roots, pattern = [Path("/Applications"), Path("/System/Applications")], "*.app"
    else:
        return None
    apps = [p for root in roots if root.exists() for p in root.rglob(pattern)
            if "uninstall" not in p.stem.lower()]
    exact = [p for p in apps if p.stem.lower() == name]
    partial = [p for p in apps if len(name) >= 3 and name in p.stem.lower()]
    matches = exact or sorted(partial, key=lambda p: len(p.stem))
    return matches[0] if matches else None


def find_file(name):
    """Search folders and documents in your common folders."""
    folders = [HOME / d for d in ("Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos")]
    for folder in folders:
        if folder.name.lower() == name and folder.exists():
            return folder
    for folder in folders:
        if folder.exists():
            for item in folder.iterdir():
                safe = item.is_dir() or item.suffix.lower() in SAFE_FILES
                if safe and name in (item.name.lower(), item.stem.lower()):
                    return item
    return None


def open_thing(name):
    name = name.lower().strip(" .!?")
    name = re.sub(r"^(the|my) ", "", name)
    name = re.sub(r" (app|folder|please)$", "", name)
    if not name:
        return "Tell me what to open, for example: open notepad"
    try:
        if name in WEBSITES:
            webbrowser.open(WEBSITES[name])
        elif re.fullmatch(r"[\w-]+(\.[\w-]+)*\.(com|in|org|net|io)", name):
            webbrowser.open("https://" + name)
        elif SYSTEM == "Windows" and name in WINDOWS_TOOLS:
            launch(WINDOWS_TOOLS[name])
        elif target := (find_shortcut(name) or find_file(name)):
            launch(target)
        elif SYSTEM == "Linux" and shutil.which(name):
            subprocess.Popen([shutil.which(name)])
        else:
            return f"I could not find '{name}' on this computer."
    except Exception as error:
        return f"I could not open '{name}': {error}"
    return f"Opening {name}."


def get_command(text):
    """Return what to open, or None if this is a normal question."""
    match = re.match(r"^\s*(?:hey )?(?:jarvis[, ]+)?(?:please )?open\s+(.+)$", text, re.I)
    return match.group(1) if match else None


def stream_response(model, messages):
    for chunk in ollama.chat(model=model, messages=messages, stream=True):
        yield chunk["message"]["content"]


st.set_page_config(page_title="Jarvis", page_icon="🤖")
st.title("🤖 Jarvis")
st.caption("Ask me anything, or type: open youtube")

with st.sidebar:
    model = st.text_input("Ollama model", value="llama3.2")
    if st.button("Clear conversation"):
        st.session_state.messages = []

st.session_state.setdefault("messages", [])
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

SYSTEM_PROMPT = (
    "You are Jarvis, a friendly assistant. Explain everything in simple, easy words, "
    "with short sentences and one everyday example. If you are not sure, say so."
)

if prompt := st.chat_input("Ask a question or give a command"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        answer = None
        command = get_command(prompt)  # only YOUR typed text can open things
        if command:
            answer = open_thing(command)
            st.markdown(answer)
        elif ollama is None:
            st.error("Install the package first: pip install ollama")
        else:
            try:
                history = [{"role": "system", "content": SYSTEM_PROMPT}] + st.session_state.messages[-20:]
                answer = st.write_stream(stream_response(model, history))
            except Exception as error:
                st.error(f"Is Ollama running and is '{model}' installed? Details: {error}")

    if answer:
        st.session_state.messages.append({"role": "assistant", "content": answer})
