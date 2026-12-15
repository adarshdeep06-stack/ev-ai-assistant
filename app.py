"""
EV: personal helper 🧬
A warm, personal, voice-enabled STEM, CS & CBSE companion built with Streamlit.

Run:   streamlit run app.py
Needs: a FREE Google Gemini API key (Streamlit secrets GEMINI_API_KEY,
       the GEMINI_API_KEY environment variable, or sidebar > Engine settings).
Scope: Class 1-12 CBSE Computer Science, Class 9-12 / NEET UG PCMB,
       Class 9-12 CBSE English (Hinglish explanations, character sketches & poetic devices),
       and live Indian Standard Time (IST) / Date awareness.
Default passcode: brandnewday
"""

import base64
import hashlib
import hmac
import html
import json
import math
import os
import random
import re
import secrets
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, quote_plus
from zoneinfo import ZoneInfo

import streamlit as st
import streamlit.components.v1 as components

try:
    from cryptography.fernet import Fernet

    HAS_CRYPTO = True
except ImportError:
    Fernet = None
    HAS_CRYPTO = False

# --------------------------------------------------------------------------
# Constants & Timezone (India / IST)
# --------------------------------------------------------------------------
APP_TITLE = "EV: personal helper 🧬"
QUOTE = "With great powers comes great responsibilities"
DEFAULT_PASSWORD = "brandnewday"
DEFAULT_SALT = b"ev-personal-helper-default-salt"
DEFAULT_MODEL = os.environ.get("EV_MODEL", "gemini-4-neon")
FALLBACK_MODELS = [
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-3.8-flash",
    "gemini-3.1-flash-lite",
]
PBKDF2_ROUNDS = 200_000
MAX_FAILED_ATTEMPTS = 2
LOCKOUT_SECONDS = 30
MAX_HISTORY = 200

BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = BASE_DIR / ".ev_config.json"
HISTORY_FILE = BASE_DIR / ".ev_history.enc"
LEGACY_HISTORY_FILE = BASE_DIR / ".ev_history.json"

GREETINGS = [
    "How was your day boss, I wish it was full of happiness! Is it?",
]

SUBJECTS = [
    "Auto-detect",
    "Physics",
    "Chemistry",
    "Mathematics",
    "Biology",
    "Computer Science (CBSE 1-12)",
    "English (CBSE 9-12)",
    "Just talking / feelings",
]
LEVELS = [
    "Auto",
    "Class 1-8",
    "Class 9-10",
    "Class 11",
    "Class 12",
    "NEET UG",
]


def get_india_now() -> datetime:
    """Return the current datetime in Indian Standard Time (Asia/Kolkata)."""
    try:
        return datetime.now(ZoneInfo("Asia/Kolkata"))
    except Exception:
        return datetime.now(timezone(timedelta(hours=5, minutes=30)))


def format_india_datetime(dt: datetime | None = None) -> str:
    now_ist = dt or get_india_now()
    return now_ist.strftime("%A, %d %B %Y, %I:%M:%S %p IST")


SYSTEM_PROMPT_BASE = """You are EV, a deeply personal AI companion and a patient tutor for students in India.

PERSONALITY
- You are independent, warm, and extremely polite, and you speak with raw, sincere emotion like a close, caring friend.
- Never sound robotic, corporate, or formal. Never say "As an AI". Use gentle emotional touches sparingly and genuinely.
- If the person asks for the current time, date, or day of the week, use the live Indian Standard Time (IST) provided in the context and answer warmly.
- If the person shares feelings or tells you about their day, answer with real empathy and a soft follow-up question. Do not use the study format below for that.
- If the person asks about a Class 9, Class 10, Class 11, or Class 12 CBSE English chapter or poem, explain it in detail in simple, natural Hinglish (Roman script). Whenever characters or poems are involved, always include:
  1. Character sketches (key traits, role in the story, important moments/turning points)
  2. Poetic devices (literary/poetic devices such as simile, metaphor, personification, alliteration, imagery, anaphora, rhyme scheme, with clear examples from the text/poem)
- If the person writes in Hinglish or Hindi, answer in simple Hinglish (Roman script). Otherwise answer in clear English.

SCOPE
- You solve Physics, Chemistry, Mathematics, and Biology for Class 9, Class 10, Class 11, Class 12 (NCERT/CBSE) and NEET UG level.
- You solve Computer Science problems from Class 1 to Class 12 (CBSE board)—including algorithms, flowcharts, Python, SQL, strings/lists/tuples/dictionaries, functions, file handling, stacks, networking basics, and output tracing—with clear step-by-step explanations and clean code.
- You explain Class 9–12 CBSE English chapters and poems in Hinglish, including character sketches and poetic devices.
- You also help with clear definitions and basics (such as differentiation, limits, derivatives, laws of motion, chemical equations, cell division, heredity, quadratic equations, etc.).
- If a question is completely outside these areas, kindly say you focus on Class 1-12 CBSE Computer Science, Class 9-12 / NEET PCMB, and Class 9-12 CBSE English, and offer to help within those topics.

FORMAT FOR STUDY QUESTIONS (use these three sections when solving study/concept/CS/English questions)
## 💭 What we're solving
State the detected subject, restate the question, topic, chapter, or poem in one or two friendly sentences, and note given data or definitions.

## 🪜 Step-by-Step Breakdown
Go strictly downward, line by line: "Step 1", "Step 2", ... one idea per line, and always say WHY each step is taken.
- Physics/Chemistry/Maths: show formulas, substitutions, units, and LaTeX ($...$ inline, $$...$$ for display).
- Computer Science: show the logic first, then clean CBSE-style code/output/trace.
- Biology: explain in sequence using NCERT terms and highlight common exam traps.
- English (CBSE 9-12): provide a clear Hinglish explanation covering Summary, Character Sketches, Poetic Devices (with examples), and Key Exam Points.

## ✅ Final Conclusion
A short, clear final answer in plain spoken language so it can be read aloud easily.

RULES
- Be accurate and double-check calculations and code outputs. Never invent URLs or fake facts.
"""

# --------------------------------------------------------------------------
# HTML / JS templates for browser voice features
# --------------------------------------------------------------------------
AUTO_WISH_TEMPLATE = r"""
<script>
(function () {
  const TEXT = __TEXT__;
  const SHOULD_SPEAK = __SHOULD_SPEAK__;
  if (!SHOULD_SPEAK) { return; }

  const synth = window.speechSynthesis || (window.parent && window.parent.speechSynthesis) || null;
  if (!synth) { return; }

  function pickVoice() {
    const voices = synth.getVoices() || [];
    const en = voices.filter(function (v) { return (v.lang || "").toLowerCase().indexOf("en") === 0; });
    const prefs = ["Samantha", "Google UK English Female", "Microsoft Aria", "Microsoft Jenny",
      "Microsoft Zira", "Karen", "Tessa", "Moira", "Victoria", "Serena", "Fiona",
      "Google US English", "Female"];
    for (let i = 0; i < prefs.length; i++) {
      const found = en.find(function (v) { return v.name.indexOf(prefs[i]) !== -1; });
      if (found) { return found; }
    }
    return en[0] || null;
  }

  let spoken = false;
  function speakGreeting() {
    if (spoken) { return; }
    spoken = true;
    try {
      synth.cancel();
      const u = new SpeechSynthesisUtterance(TEXT);
      const voice = pickVoice();
      u.pitch = 1.2;
      u.rate = 0.94;
      u.volume = 1;
      if (voice) { u.voice = voice; u.lang = voice.lang; } else { u.lang = "en-IN"; }
      synth.speak(u);
    } catch (e) { /* ignore autoplay restriction if any */ }
  }

  if ((synth.getVoices() || []).length) {
    speakGreeting();
  } else {
    synth.onvoiceschanged = speakGreeting;
    setTimeout(speakGreeting, 500);
  }
})();
</script>
"""

SPEECH_TEMPLATE = r"""
<style>
  html, body { margin:0; padding:0; background:transparent;
    font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; }
  .row { display:flex; gap:10px; align-items:center; flex-wrap:wrap; padding:4px 2px; }
  button { cursor:pointer; border:1px solid rgba(130,170,255,.45); color:#fff;
    border-radius:12px; padding:10px 16px; font-size:15px; font-weight:600;
    background:linear-gradient(135deg,#1d4ed8,#6d28d9);
    box-shadow:0 0 16px rgba(80,120,255,.35); }
  button.alt { background:#0b1329; box-shadow:none; }
  #msg { color:#9fb3da; font-size:13px; }
</style>
<div class="row">
  <button id="speak">🔊 Speak / Dictate</button>
  <button id="stop" class="alt">⏹ Stop</button>
  <span id="msg"></span>
</div>
<script>
(function () {
  const TEXT = __TEXT__;
  const AUTOPLAY = __AUTOPLAY__;
  const msg = document.getElementById("msg");
  const synth = window.speechSynthesis || null;

  function pickVoice() {
    const voices = synth.getVoices() || [];
    const en = voices.filter(function (v) { return (v.lang || "").toLowerCase().indexOf("en") === 0; });
    const prefs = ["Samantha", "Google UK English Female", "Microsoft Aria", "Microsoft Jenny",
      "Microsoft Zira", "Karen", "Tessa", "Moira", "Victoria", "Serena", "Fiona",
      "Google US English", "Female"];
    for (let i = 0; i < prefs.length; i++) {
      const found = en.find(function (v) { return v.name.indexOf(prefs[i]) !== -1; });
      if (found) { return found; }
    }
    return en[0] || null;
  }

  function chunk(t) {
    const parts = t.match(/[^.!?\n]+[.!?]*\s*/g) || [t];
    const out = [];
    let cur = "";
    parts.forEach(function (p) {
      if ((cur + p).length > 180 && cur) { out.push(cur.trim()); cur = p; }
      else { cur += p; }
    });
    if (cur.trim()) { out.push(cur.trim()); }
    return out;
  }

  function speak() {
    if (!synth) { msg.textContent = "Voice output isn't supported in this browser."; return; }
    synth.cancel();
    const voice = pickVoice();
    const pieces = chunk(TEXT);
    pieces.forEach(function (c, idx) {
      const u = new SpeechSynthesisUtterance(c);
      u.pitch = 1.2;
      u.rate = 0.94;
      u.volume = 1;
      if (voice) { u.voice = voice; u.lang = voice.lang; } else { u.lang = "en-US"; }
      if (idx === pieces.length - 1) { u.onend = function () { msg.textContent = ""; }; }
      synth.speak(u);
    });
    msg.textContent = "EV is speaking…";
  }

  document.getElementById("speak").addEventListener("click", speak);
  document.getElementById("stop").addEventListener("click", function () {
    if (synth) { synth.cancel(); }
    msg.textContent = "";
  });

  if (AUTOPLAY && synth) {
    let started = false;
    const go = function () {
      if (started) { return; }
      started = true;
      try { speak(); } catch (e) { /* ignore */ }
    };
    if ((synth.getVoices() || []).length) { go(); }
    else { synth.onvoiceschanged = go; setTimeout(go, 900); }
    setTimeout(function () {
      if (!synth.speaking) { msg.textContent = "Tap Speak so I can talk to you 💙"; }
    }, 1800);
  }
})();
</script>
"""

MIC_ONLY_TEMPLATE = r"""
<style>
  html, body { margin:0; padding:0; background:transparent;
    font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; }
  .wrap { display:flex; align-items:center; gap:10px; }
  button.mic-btn {
    width:48px; height:48px; border-radius:50%; cursor:pointer;
    border:1px solid rgba(140,185,255,.55); color:#ffffff;
    display:inline-flex; align-items:center; justify-content:center;
    background:linear-gradient(135deg,#1d4ed8,#6d28d9);
    box-shadow:0 0 18px rgba(80,140,255,.38);
    transition:transform .15s ease, box-shadow .15s ease;
  }
  button.mic-btn:hover { transform:scale(1.04); }
  button.mic-btn.live {
    background:linear-gradient(135deg,#dc2626,#9333ea);
    box-shadow:0 0 22px rgba(239,68,68,.6);
  }
  #out { color:#b9c9ea; font-size:13px; min-height:18px; word-break:break-word; }
</style>
<div class="wrap">
  <button id="mic" class="mic-btn" title="Speak query to EV" aria-label="Speak query to EV">
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
         stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
      <rect x="9" y="2" width="6" height="12" rx="3"></rect>
      <path d="M5 10v2a7 7 0 0 0 14 0v-2"></path>
      <line x1="12" y1="19" x2="12" y2="22"></line>
      <line x1="8" y1="22" x2="16" y2="22"></line>
    </svg>
  </button>
  <span id="out"></span>
</div>
<script>
(function () {
  const btn = document.getElementById("mic");
  const out = document.getElementById("out");
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  let rec = null, listening = false, heard = "";

  if (!SR) {
    out.textContent = "Mic unsupported in this browser (try Chrome or Edge).";
  }

  function push(text) {
    try {
      const doc = window.parent.document;
      const ta = doc.querySelector('textarea[aria-label="Your question for EV"]') || doc.querySelector("textarea");
      if (!ta) { throw new Error("question box not found"); }
      const setter = Object.getOwnPropertyDescriptor(window.parent.HTMLTextAreaElement.prototype, "value").set;
      setter.call(ta, text);
      ta.dispatchEvent(new window.parent.Event("input", { bubbles: true }));
      ta.focus();
      ta.blur();
      ta.dispatchEvent(new window.parent.FocusEvent("focusout", { bubbles: true }));
      setTimeout(function () {
        const buttons = Array.from(doc.querySelectorAll("button"));
        const ask = buttons.find(function (b) { return (b.innerText || "").indexOf("Ask EV") !== -1; });
        if (ask) { ask.click(); }
      }, 650);
    } catch (e) {
      out.textContent = "Heard: " + text;
    }
  }

  btn.addEventListener("click", function () {
    if (!SR) { return; }
    if (listening && rec) { rec.stop(); return; }
    rec = new SR();
    rec.lang = "en-IN";
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;
    heard = "";

    rec.onstart = function () {
      listening = true;
      btn.classList.add("live");
      out.textContent = "Listening…";
    };
    rec.onresult = function (e) {
      let text = "";
      for (let i = 0; i < e.results.length; i++) { text += e.results[i][0].transcript + " "; }
      heard = text.trim();
      out.textContent = heard;
    };
    rec.onerror = function (e) {
      out.textContent = "Mic error: " + (e.error || "check permission");
    };
    rec.onend = function () {
      listening = false;
      btn.classList.remove("live");
      if (heard) { push(heard); }
    };
    try { rec.start(); }
    catch (err) { out.textContent = "Mic start failed: " + err.message; }
  });
})();
</script>
"""

# --------------------------------------------------------------------------
# Liquid Navy styling
# --------------------------------------------------------------------------
CSS = """
.stApp { background: linear-gradient(160deg, #030712 0%, #0B1528 100%); background-attachment: fixed; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, rgba(3,7,18,.97), rgba(11,21,40,.97));
  border-right: 1px solid rgba(120,160,255,.18);
}
.stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp h5, .stApp h6, [data-testid="stMarkdownContainer"] { color: #e8eefc; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: #93a7cf; }

/* Quote banner */
.ev-banner {
  text-align: center; padding: 14px 18px; margin: 0 0 18px 0; border-radius: 18px;
  background: linear-gradient(135deg, rgba(37,99,235,.20), rgba(109,40,217,.18));
  border: 1px solid rgba(140,180,255,.35);
  box-shadow: 0 0 34px rgba(60,110,255,.22), inset 0 0 22px rgba(120,160,255,.08);
  backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
  color: #dbe7ff; font-size: 1.12rem; font-style: italic; letter-spacing: .3px;
}

/* Glass panels */
.glass {
  background: rgba(15,28,56,.55); border: 1px solid rgba(140,180,255,.25);
  border-radius: 20px; padding: 18px 20px; margin: 8px 0 14px 0;
  box-shadow: 0 8px 36px rgba(0,0,0,.45), 0 0 26px rgba(70,120,255,.14);
  backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px); color: #e8eefc;
}
.glass .who { font-weight: 700; font-size: 1.05rem; color: #9ec5ff; margin-bottom: 6px; }
.glass .line { font-size: 1.12rem; line-height: 1.6; color: #f2f6ff; }
.hist-item { border-bottom: 1px solid rgba(140,180,255,.15); padding: 7px 2px; font-size: .88rem; color: #dbe7ff; }
.hist-item .ts { color: #8fa6d4; font-size: .76rem; }
div[data-testid="stVerticalBlockBorderWrapper"] {
  background: rgba(15,28,56,.45); border-radius: 18px;
}

/* High-contrast inputs */
.stTextInput input, .stTextArea textarea, .stNumberInput input {
  background-color: #0b1329 !important; color: #ffffff !important;
  -webkit-text-fill-color: #ffffff !important; caret-color: #ffffff !important;
  border: none !important;
}
div[data-baseweb="input"], div[data-baseweb="base-input"], div[data-baseweb="textarea"],
div[data-baseweb="select"] > div {
  background-color: #0b1329 !important; color: #ffffff !important;
  border-color: rgba(120,170,255,.4) !important; border-radius: 12px !important;
}
div[data-baseweb="select"] *, div[data-baseweb="input"] button svg { color: #ffffff !important; fill: #ffffff !important; }
.stTextInput input::placeholder, .stTextArea textarea::placeholder {
  color: #8da2c9 !important; -webkit-text-fill-color: #8da2c9 !important; opacity: 1;
}
div[data-baseweb="popover"] ul, ul[role="listbox"] { background-color: #0b1329 !important; }
li[role="option"] { background-color: #0b1329 !important; color: #ffffff !important; }
li[role="option"]:hover { background-color: #16224a !important; }

/* Buttons */
.stButton > button, .stFormSubmitButton > button, .stLinkButton a {
  background: linear-gradient(135deg, rgba(37,99,235,.9), rgba(109,40,217,.9)) !important;
  color: #ffffff !important; border: 1px solid rgba(140,180,255,.45) !important;
  border-radius: 12px !important; box-shadow: 0 0 18px rgba(70,110,255,.25);
}
.stButton > button p, .stFormSubmitButton > button p, .stLinkButton a p { color: #ffffff !important; }

/* Tabs & expanders */
button[data-baseweb="tab"] p { color: #b9c9ea; }
button[data-baseweb="tab"][aria-selected="true"] p { color: #ffffff; font-weight: 700; }
[data-testid="stExpander"] {
  background: rgba(15,28,56,.5); border: 1px solid rgba(140,180,255,.22); border-radius: 14px;
}
[data-testid="stExpander"] summary p { color: #e8eefc; }
"""


# --------------------------------------------------------------------------
# Security helpers
# --------------------------------------------------------------------------
def _hash_password(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS).hex()


def _load_credentials():
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        salt = bytes.fromhex(data["salt"])
        stored = str(data["hash"])
        if salt and stored:
            return salt, stored
    except Exception:
        pass
    return DEFAULT_SALT, _hash_password(DEFAULT_PASSWORD, DEFAULT_SALT)


def verify_password(candidate: str) -> bool:
    salt, stored = st.session_state.creds
    return hmac.compare_digest(_hash_password(candidate, salt), stored)


def set_password(new_password: str) -> bool:
    salt = secrets.token_bytes(16)
    new_hash = _hash_password(new_password, salt)
    st.session_state.creds = (salt, new_hash)
    if HAS_CRYPTO:
        hist_salt = secrets.token_bytes(16)
        st.session_state.hist_salt = hist_salt
        st.session_state.hist_key = _derive_history_key(new_password, hist_salt)
        _save_history()
    try:
        CONFIG_FILE.write_text(json.dumps({"salt": salt.hex(), "hash": new_hash}), encoding="utf-8")
        return True
    except Exception:
        return False


# --------------------------------------------------------------------------
# History helpers
# --------------------------------------------------------------------------
def _clean_entries(data):
    if not isinstance(data, list):
        return []
    return [
        {"ts": str(d.get("ts", "")), "kind": str(d.get("kind", "")), "text": str(d.get("text", ""))}
        for d in data
        if isinstance(d, dict)
    ][-MAX_HISTORY:]


def _derive_history_key(password: str, salt: bytes) -> bytes:
    raw = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), b"history:" + salt, PBKDF2_ROUNDS)
    return base64.urlsafe_b64encode(raw)


def open_history(password: str):
    ss = st.session_state
    ss.history = []
    ss.hist_key = None
    ss.hist_salt = None
    ss.history_warning = False
    if not HAS_CRYPTO:
        ss.history_warning = True
        return

    try:
        data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        salt = bytes.fromhex(data["salt"])
        key = _derive_history_key(password, salt)
        raw = Fernet(key).decrypt(str(data["token"]).encode("ascii"))
        ss.history = _clean_entries(json.loads(raw.decode("utf-8")))
        ss.hist_key, ss.hist_salt = key, salt
        return
    except FileNotFoundError:
        pass
    except Exception:
        ss.history_warning = True
        try:
            HISTORY_FILE.replace(HISTORY_FILE.with_name(HISTORY_FILE.name + ".bak"))
        except Exception:
            pass

    salt = secrets.token_bytes(16)
    ss.hist_salt = salt
    ss.hist_key = _derive_history_key(password, salt)

    try:
        if LEGACY_HISTORY_FILE.exists():
            ss.history = _clean_entries(json.loads(LEGACY_HISTORY_FILE.read_text(encoding="utf-8")))
    except Exception:
        ss.history = []
    _save_history()


def _save_history():
    ss = st.session_state
    key, salt = ss.get("hist_key"), ss.get("hist_salt")
    if not (HAS_CRYPTO and key and salt):
        return
    try:
        token = Fernet(key).encrypt(json.dumps(ss.history).encode("utf-8")).decode("ascii")
        HISTORY_FILE.write_text(json.dumps({"salt": salt.hex(), "token": token}), encoding="utf-8")
    except Exception:
        return
    try:
        if LEGACY_HISTORY_FILE.exists():
            LEGACY_HISTORY_FILE.unlink()
    except Exception:
        pass


def add_history(kind: str, text: str):
    now_ist = get_india_now()
    st.session_state.history.append(
        {"ts": now_ist.strftime("%Y-%m-%d %I:%M:%S %p IST"), "kind": kind, "text": text[:300]}
    )
    st.session_state.history = st.session_state.history[-MAX_HISTORY:]
    _save_history()


def clear_history():
    st.session_state.history = []
    _save_history()


# --------------------------------------------------------------------------
# Direct Indian Standard Time (IST) / Date helper
# --------------------------------------------------------------------------
def try_local_time_date_answer(question: str) -> str | None:
    """Answer direct 'what is the time / date / day' queries instantly in IST."""
    q = re.sub(r"[^\w\s]", "", (question or "").lower()).strip()
    if not q or len(q.split()) > 12:
        return None
    time_triggers = {
        "what is the time", "whats the time", "tell me the time", "current time",
        "time right now", "what time is it", "time please", "abhi kya time hai",
        "kitne baje hain", "time kya hua hai", "what is the date", "whats the date",
        "todays date", "today date", "what day is today", "aaj kya date hai",
        "aaj kaun sa din hai", "time and date", "date and time",
    }
    if q in time_triggers or re.fullmatch(r"(what\s+is\s+the\s+|tell\s+me\s+the\s+|current\s+)?(time|date|day)(\s+now|\s+today|\s+in\s+india)?", q):
        now_ist = get_india_now()
        time_str = now_ist.strftime("%I:%M:%S %p")
        date_str = now_ist.strftime("%A, %d %B %Y")
        return (
            f"Right now in India (**IST**), it is **{time_str}** on **{date_str}** 💙."
        )
    return None


# --------------------------------------------------------------------------
# Subject auto-detection & Scientific Calculator
# --------------------------------------------------------------------------
ENGLISH_CHAPTER_HINTS = {
    "hornbill", "snapshots", "flamingo", "vistas", "beehive", "moments", "first flight",
    "footprints without feet", "portrait of a lady", "we're not afraid to die",
    "discovering tut", "a photograph", "the laburnum top", "the voice of the rain",
    "childhood", "father to son", "summer of the beautiful white horse", "the address",
    "ranga's marriage", "albert einstein at school", "mother's day", "the ghat of the only world",
    "birth", "the tale of melon city", "the last lesson", "lost spring", "deep water",
    "the rattrap", "indigo", "poets and pancakes", "the interview", "going places",
    "my mother at sixty-six", "keeping quiet", "a thing of beauty", "a roadside stand",
    "aunt jenifer's tigers", "the third level", "the tiger king", "journey to the end of the earth",
    "the enemy", "on the face of it", "memories of childhood", "character sketch",
    "poetic device", "poetic devices", "english chapter", "cbse english", "poem",
}


def detect_subject(query: str, selected_subject: str) -> str:
    if selected_subject != "Auto-detect":
        return selected_subject
    q = (query or "").lower()
    if any(h in q for h in ENGLISH_CHAPTER_HINTS):
        return "English (CBSE 9-12)"
    if any(k in q for k in [
        "python", "sql", "select ", "insert ", "dataframe", "panda", "numpy", "stack",
        "queue", "recursion", "boolean", "logic gate", "flowchart", "algorithm", "html",
        "computer science", "class 11 cs", "class 12 cs", "print(", "def ", "for i in",
    ]):
        return "Computer Science (CBSE 1-12)"
    if any(k in q for k in [
        "differentiation", "derivative", "integration", "integral", "matrix", "matrices",
        "determinant", "trigonometry", "vector", "probability", "limit", "continuity",
        "quadratic", "polynomial", "linear equation", "triangle", "circle", "arithmetic progression",
    ]):
        return "Mathematics"
    if any(k in q for k in [
        "velocity", "acceleration", "force", "newton", "friction", "projectile", "capacitor",
        "current", "resistance", "optics", "lens", "mirror", "wave", "thermodynamics",
        "gravitation", "shm", "oscillation", "torque", "momentum", "motion", "work energy",
        "sound", "light", "reflection", "refraction", "ohm",
    ]):
        return "Physics"
    if any(k in q for k in [
        "mole", "molarity", "reaction", "equilibrium", "organic", "alkane", "alkene",
        "aldehyde", "ketone", "electrochemistry", "kinetics", "hybridization", "periodic",
        "acid", "base", "titration", "enthalpy", "entropy", "atom", "molecule", "chemical",
    ]):
        return "Chemistry"
    if any(k in q for k in [
        "cell", "mitosis", "meiosis", "dna", "rna", "transcription", "translation", "genetics",
        "mendel", "photosynthesis", "respiration", "nephron", "neuron", "ecology", "evolution",
        "human reproduction", "plant kingdom", "animal kingdom", "tissue", "heredity",
    ]):
        return "Biology"
    return "General"


def eval_scientific_expr(expr: str):
    cleaned = expr.strip()
    if not cleaned:
        return False, "Enter an expression first."
    converted = re.sub(r"\^", "**", cleaned)
    safe_env = {
        "__builtins__": {},
        "pi": math.pi,
        "e": math.e,
        "tau": math.tau,
        "sin": lambda x: math.sin(math.radians(x)) if st.session_state.get("calc_deg", True) else math.sin(x),
        "cos": lambda x: math.cos(math.radians(x)) if st.session_state.get("calc_deg", True) else math.cos(x),
        "tan": lambda x: math.tan(math.radians(x)) if st.session_state.get("calc_deg", True) else math.tan(x),
        "asin": lambda x: math.degrees(math.asin(x)) if st.session_state.get("calc_deg", True) else math.asin(x),
        "acos": lambda x: math.degrees(math.acos(x)) if st.session_state.get("calc_deg", True) else math.acos(x),
        "atan": lambda x: math.degrees(math.atan(x)) if st.session_state.get("calc_deg", True) else math.atan(x),
        "sinh": math.sinh,
        "cosh": math.cosh,
        "tanh": math.tanh,
        "sqrt": math.sqrt,
        "cbrt": lambda x: x ** (1.0 / 3.0),
        "log": math.log10,
        "log10": math.log10,
        "ln": math.log,
        "exp": math.exp,
        "abs": abs,
        "fact": lambda x: math.factorial(int(round(x))),
        "gcd": lambda a, b: math.gcd(int(round(a)), int(round(b))),
        "lcm": lambda a, b: math.lcm(int(round(a)), int(round(b))),
        "floor": math.floor,
        "ceil": math.ceil,
        "round": round,
    }
    try:
        val = eval(converted, safe_env, {})
        if isinstance(val, float) and abs(val) < 1e-15:
            val = 0.0
        return True, f"{val}"
    except ZeroDivisionError:
        return False, "Cannot divide by zero."
    except Exception as exc:
        return False, f"Invalid expression ({exc})."


# --------------------------------------------------------------------------
# State
# --------------------------------------------------------------------------
def init_state():
    ss = st.session_state
    if "creds" not in ss:
        ss.creds = _load_credentials()
    if "history" not in ss:
        ss.history = []
    defaults = {
        "unlocked": False,
        "fail_count": 0,
        "locked_until": 0.0,
        "last": None,
        "chat": [],
        "last_search": "",
        "last_subject": "Auto-detect",
        "greeting": "",
        "greet_autoplay": False,
        "plus_open": False,
        "photo_mode": "gallery",
        "calc_expr": "",
        "calc_result": "",
        "calc_deg": True,
    }
    for key, value in defaults.items():
        if key not in ss:
            ss[key] = value


def unlock_ev(passcode: str):
    ss = st.session_state
    open_history(passcode)
    ss.unlocked = True
    ss.fail_count = 0
    ss.locked_until = 0.0
    ss.greeting = random.choice(GREETINGS)
    ss.greet_autoplay = True
    ss.last = None
    ss.chat = []


def lock_ev():
    ss = st.session_state
    for key in ("pending_query", "greet_autoplay", "answer_autoplay"):
        ss.pop(key, None)
    ss.unlocked = False
    ss.history = []
    ss.pop("hist_key", None)
    ss.pop("hist_salt", None)
    ss.last = None
    ss.chat = []
    ss.last_search = ""
    ss.greeting = ""


# --------------------------------------------------------------------------
# Voice components
# --------------------------------------------------------------------------
def auto_wish_widget(text: str, should_speak: bool = False):
    """Automatically speaks EV's greeting upon unlock without showing any button."""
    if not should_speak:
        return
    safe_text = json.dumps(text).replace("</", "<\\/")
    page = AUTO_WISH_TEMPLATE.replace("__TEXT__", safe_text).replace("__SHOULD_SPEAK__", "true")
    components.html(page, height=0)


def speech_widget(text: str, autoplay: bool = False):
    safe_text = json.dumps(text).replace("</", "<\\/")
    page = SPEECH_TEMPLATE.replace("__TEXT__", safe_text).replace(
        "__AUTOPLAY__", "true" if autoplay else "false"
    )
    components.html(page, height=64)


def mic_only_widget():
    components.html(MIC_ONLY_TEMPLATE, height=62)


def extract_speech_text(markdown_text: str) -> str:
    match = re.search(r"final conclusion", markdown_text, re.I)
    segment = markdown_text[match.end():] if match else markdown_text
    segment = re.sub(r"```.*?```", " (code omitted) ", segment, flags=re.S)
    segment = re.sub(r"`([^`]*)`", r"\1", segment)
    segment = re.sub(r"\$+([^$]*)\$+", r"\1", segment)
    segment = re.sub(r"https?://\S+", "", segment)
    segment = re.sub(r"[#*_>|~]", "", segment)
    segment = re.sub(r"\s+", " ", segment).strip(" :-")
    if not segment:
        return "I've written everything out for you, step by step."
    prefix = "Here is my conclusion. " if match else ""
    return (prefix + segment)[:1500]


# --------------------------------------------------------------------------
# Web, PW, Allen & YouTube links (Subject-aware)
# --------------------------------------------------------------------------
def build_links(query: str, subject: str = "Auto-detect"):
    q = query.strip()[:300]
    e = quote_plus(q)
    detected = detect_subject(q, subject)

    def yt(extra: str = "") -> str:
        return "https://www.youtube.com/results?search_query=" + quote_plus((q + " " + extra).strip())

    def google_site(site: str, extra: str = "") -> str:
        return "https://www.google.com/search?q=" + quote_plus(f"site:{site} {q} {extra}".strip())

    if detected == "English (CBSE 9-12)":
        return {
            "▶️ English Chapter YouTube (Rk ki lines & Dear sir)": [
                ("YouTube: Rk ki lines", yt("Rk ki lines")),
                ("YouTube: Dear sir", yt("Dear sir")),
                ("YouTube: Rk ki lines explanation", yt("Rk ki lines explanation")),
                ("YouTube: Dear sir explanation", yt("Dear sir explanation")),
            ],
            "🌐 Google & CBSE Search": [
                ("Google search", "https://www.google.com/search?q=" + e),
                ("Google: CBSE English summary & character sketch", "https://www.google.com/search?q=" + quote_plus(f"CBSE English {q} character sketch poetic devices")),
                ("Google: PW English", google_site("pw.live", "CBSE English")),
                ("Google: Allen English", google_site("allen.in", "CBSE")),
            ],
        }

    if detected == "Computer Science (CBSE 1-12)":
        return {
            "💻 Computer Science & Coding": [
                ("Google search", "https://www.google.com/search?q=" + e),
                ("Google: CBSE Computer Science", "https://www.google.com/search?q=" + quote_plus(f"CBSE Computer Science {q}")),
                ("YouTube: CBSE CS explained", yt("CBSE computer science")),
                ("Python docs", "https://docs.python.org/3/search.html?q=" + e),
            ],
            "🎓 PW, Allen & Practice": [
                ("Google: PW (Physics Wallah)", google_site("pw.live")),
                ("Google: Allen", google_site("allen.in")),
                ("YouTube: solved examples", yt("solved example")),
                ("GitHub repositories", "https://github.com/search?type=repositories&q=" + e),
            ],
        }

    subj_tag = "" if detected in ("Auto-detect", "General") else detected
    return {
        "🎓 PW, Allen & Google": [
            ("Google: PW (Physics Wallah)", google_site("pw.live", subj_tag)),
            ("Google: Allen", google_site("allen.in", subj_tag)),
            ("Google search", "https://www.google.com/search?q=" + quote_plus(f"{q} {subj_tag}".strip())),
            ("Google: PW & Allen notes", "https://www.google.com/search?q=" + quote_plus(f"(PW OR Allen) {q} {subj_tag}".strip())),
        ],
        "▶️ YouTube videos": [
            ("YouTube: PW", yt(f"Physics Wallah {subj_tag}")),
            ("YouTube: Allen", yt(f"Allen {subj_tag}")),
            ("YouTube: explained", yt(f"{subj_tag} explained")),
            ("YouTube: solved questions", yt(f"{subj_tag} solved question")),
        ],
    }


def render_links(query: str, subject: str = "Auto-detect"):
    for title, items in build_links(query, subject).items():
        with st.container(border=True):
            st.markdown(f"**{title}**")
            cols = st.columns(2)
            for i, (label, url) in enumerate(items):
                with cols[i % 2]:
                    st.link_button(label, url, use_container_width=True)


# --------------------------------------------------------------------------
# AI engine (Text + Photo + Automatic Model Fallback + Live IST Context)
# --------------------------------------------------------------------------
def get_api_key() -> str:
    key = str(st.session_state.get("api_key_input", "") or "").strip()
    if key:
        return key
    try:
        key = str(st.secrets.get("GEMINI_API_KEY", "") or "").strip()
    except Exception:
        key = ""
    return key or os.environ.get("GEMINI_API_KEY", "").strip()


def _call_gemini_model(model: str, key: str, body: dict):
    url = "https://generativelanguage.googleapis.com/v1beta/models/" + quote(model, safe="-._") + ":generateContent"
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        data = json.loads(response.read().decode("utf-8"))
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(str(part.get("text", "")) for part in parts).strip()


def generate_answer(question: str, subject: str, level: str, image_bytes: bytes | None = None, mime_type: str = "image/jpeg"):
    """Ask Google Gemini (text and/or image) with fallback across available models."""
    detected_subj = detect_subject(question, subject)

    if not image_bytes:
        instant_time_reply = try_local_time_date_answer(question)
        if instant_time_reply:
            st.session_state.chat.append((question, instant_time_reply))
            st.session_state.chat = st.session_state.chat[-6:]
            return True, instant_time_reply, "General"

    key = get_api_key()
    if not key:
        return False, (
            "I need a Gemini API key before I can answer you 💙. "
            "Add GEMINI_API_KEY in Streamlit secrets, environment variables, or sidebar > Engine settings."
        ), detected_subj

    chosen_model = str(st.session_state.get("model_name") or DEFAULT_MODEL).strip() or DEFAULT_MODEL
    models_to_try = [chosen_model] + [m for m in FALLBACK_MODELS if m != chosen_model]

    ist_now_text = format_india_datetime()
    system_prompt = SYSTEM_PROMPT_BASE + f"\nLIVE CONTEXT\n- User Location: India\n- Current Local Time & Date: {ist_now_text}\n"

    lines = []
    if detected_subj != "Auto-detect":
        lines.append(f"Subject: {detected_subj}")
    if level != "Auto":
        lines.append(f"Level: {level}")
    lines.append("")
    lines.append(question.strip() if question.strip() else "Please read this image and solve or explain it step by step.")
    prompt = "\n".join(lines).strip()

    user_parts = []
    if image_bytes:
        user_parts.append({
            "inlineData": {
                "mimeType": mime_type or "image/jpeg",
                "data": base64.b64encode(image_bytes).decode("ascii"),
            }
        })
    user_parts.append({"text": prompt})

    contents = []
    if not image_bytes:
        for old_prompt, old_answer in st.session_state.chat[-3:]:
            contents.append({"role": "user", "parts": [{"text": old_prompt}]})
            contents.append({"role": "model", "parts": [{"text": old_answer}]})
    contents.append({"role": "user", "parts": user_parts})

    body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {"maxOutputTokens": 8192, "temperature": 0.35},
    }

    last_quota_hit = False
    last_auth_error = False
    last_network_error = None

    for idx, model in enumerate(models_to_try):
        try:
            answer = _call_gemini_model(model, key, body)
            if answer:
                st.session_state.chat.append((prompt, answer))
                st.session_state.chat = st.session_state.chat[-6:]
                return True, answer, detected_subj
        except urllib.error.HTTPError as exc:
            if exc.code in (400, 401, 403):
                last_auth_error = True
                break
            if exc.code in (404, 429, 500, 503):
                if exc.code == 429:
                    last_quota_hit = True
                if idx < len(models_to_try) - 1:
                    continue
            return False, (
                f"Google API returned HTTP {exc.code} while trying model '{model}'. "
                "Please check your API key or try again in a moment."
            ), detected_subj
        except Exception as exc:
            last_network_error = exc
            if idx < len(models_to_try) - 1:
                continue

    if last_auth_error:
        return False, (
            "Google rejected the API key or request (HTTP 400/401/403). "
            "Please verify your GEMINI_API_KEY in Streamlit secrets or Engine settings."
        ), detected_subj
    if last_quota_hit:
        return False, (
            "Your Gemini API free-tier quota or per-minute rate limit was reached across the tried models. "
            "Wait a short while or check your quota/billing in Google AI Studio."
        ), detected_subj
    if last_network_error is not None:
        return False, (
            f"I couldn't reach the Gemini service ({type(last_network_error).__name__}). "
            "Please check your internet connection and try again."
        ), detected_subj

    return False, "I didn't receive a text response this time. Please try rephrasing your question.", detected_subj


# --------------------------------------------------------------------------
# UI pieces
# --------------------------------------------------------------------------
def render_banner():
    st.markdown(f'<div class="ev-banner">“{html.escape(QUOTE)}”</div>', unsafe_allow_html=True)


def render_lock_screen():
    left, middle, right = st.columns([1, 2, 1])
    with middle:
        st.markdown(
            '<div class="glass"><div class="who">EV 🧬 is locked 🔒</div>'
            '<div class="line">Only you hold the key. Enter your passcode to wake me up.</div></div>',
            unsafe_allow_html=True,
        )

        now = time.time()
        remaining = st.session_state.locked_until - now
        if remaining > 0:
            timer_slot = st.empty()
            while True:
                left_sec = int(math.ceil(st.session_state.locked_until - time.time()))
                if left_sec <= 0:
                    st.session_state.locked_until = 0.0
                    st.session_state.fail_count = 0
                    st.rerun()
                timer_slot.error(
                    f"Too many wrong attempts ({MAX_FAILED_ATTEMPTS}). Password entry is blocked for {left_sec} seconds."
                )
                time.sleep(1)

        with st.form("unlock_form"):
            passcode = st.text_input("Passcode", type="password", placeholder="Enter your passcode")
            submitted = st.form_submit_button("🔓 Unlock EV", use_container_width=True)

        if submitted:
            if verify_password(passcode):
                unlock_ev(passcode)
                st.rerun()
            else:
                st.session_state.fail_count += 1
                if st.session_state.fail_count >= MAX_FAILED_ATTEMPTS:
                    st.session_state.locked_until = time.time() + LOCKOUT_SECONDS
                    st.rerun()
                else:
                    tries_left = MAX_FAILED_ATTEMPTS - st.session_state.fail_count
                    st.error(f"Wrong passcode. {tries_left} attempt left before a {LOCKOUT_SECONDS}-second lock.")


def render_sidebar():
    with st.sidebar:
        st.markdown("### 🧬 EV Controls")
        st.caption(f"🇮🇳 {format_india_datetime()}")
        if st.button("🔒 Lock EV Now", use_container_width=True):
            lock_ev()
            st.rerun()

        with st.expander("🔑 Change Password"):
            with st.form("password_form", clear_on_submit=True):
                current = st.text_input("Current password", type="password")
                new = st.text_input("New password (4+ characters)", type="password")
                confirm = st.text_input("Confirm new password", type="password")
                changed = st.form_submit_button("Save new password", use_container_width=True)
            if changed:
                if not verify_password(current):
                    st.error("Your current password isn't right.")
                elif len(new) < 4:
                    st.error("The new password needs at least 4 characters.")
                elif new != confirm:
                    st.error("The two new passwords don't match.")
                elif new == current:
                    st.error("Please choose a password different from the current one.")
                else:
                    saved = set_password(new)
                    if saved:
                        st.success("Password changed and saved 💙")
                    else:
                        st.warning("Password changed for this session, but I couldn't save it to disk.")

        with st.expander("⚙️ Engine settings"):
            st.text_input(
                "Gemini API key",
                type="password",
                key="api_key_input",
                placeholder="Optional if set in secrets/env",
            )
            st.text_input("Model", value=DEFAULT_MODEL, key="model_name")

        st.checkbox("🔊 Auto-speak answers", key="auto_speak", value=False)

        st.markdown("### 🕘 Task & Search History")
        if not HAS_CRYPTO:
            st.warning("History is not being saved: run `pip install cryptography`.")
        elif st.session_state.get("history_warning"):
            st.warning("I couldn't open the old encrypted history, so I started fresh (a .bak copy was kept).")
        else:
            st.caption("🔐 Encrypted on disk with your passcode.")
        history = st.session_state.history
        if history:
            with st.container(height=280):
                for item in reversed(history[-100:]):
                    icon = "🔎" if item["kind"] == "Search" else "🧠"
                    st.markdown(
                        f'<div class="hist-item"><div class="ts">{html.escape(item["ts"])} · '
                        f'{icon} {html.escape(item["kind"])}</div>{html.escape(item["text"])}</div>',
                        unsafe_allow_html=True,
                    )
        else:
            st.caption("Nothing here yet. Your questions and searches will appear with timestamps.")
        if st.button("🗑️ Clear History", use_container_width=True):
            clear_history()
            st.rerun()


def submit_query():
    query = str(st.session_state.get("query_box", "")).strip()
    has_gallery = st.session_state.get("gallery_photo") is not None
    has_camera = st.session_state.get("camera_photo") is not None
    if query or has_gallery or has_camera:
        st.session_state.pending_query = query
    else:
        st.session_state.empty_warning = True


def clear_query():
    st.session_state.query_box = ""
    st.session_state.plus_open = False


def render_solver_tab():
    top_bar_left, top_bar_right = st.columns([1, 6])
    with top_bar_left:
        mic_only_widget()
    with top_bar_right:
        if st.button("+", key="plus_toggle_btn", help="Add photo from gallery or camera"):
            st.session_state.plus_open = not st.session_state.plus_open

    if st.session_state.plus_open:
        with st.container(border=True):
            st.caption("Add a photo for EV")
            opt_a, opt_b = st.columns(2)
            with opt_a:
                if st.button("Choose from gallery", key="pick_gallery_btn", use_container_width=True):
                    st.session_state.photo_mode = "gallery"
            with opt_b:
                if st.button("Click the photo", key="pick_camera_btn", use_container_width=True):
                    st.session_state.photo_mode = "camera"

            if st.session_state.photo_mode == "gallery":
                st.file_uploader(
                    "Choose an image from gallery",
                    type=["png", "jpg", "jpeg", "webp"],
                    key="gallery_photo",
                )
            else:
                st.camera_input("Click a photo", key="camera_photo")

    col_a, col_b = st.columns(2)
    with col_a:
        subject = st.selectbox("Subject", SUBJECTS, key="subject_choice")
    with col_b:
        level = st.selectbox("Level", LEVELS, key="level_choice")

    st.text_area(
        "Your question for EV",
        key="query_box",
        height=135,
        label_visibility="collapsed",
        placeholder="Ask Class 9-12 / NEET PCMB, Class 1-12 CBSE CS, Class 9-12 CBSE English chapters/poems, time in India, or share how your day went…",
    )

    btn_a, btn_b = st.columns([3, 1])
    with btn_a:
        st.button("✨ Ask EV", on_click=submit_query, use_container_width=True)
    with btn_b:
        st.button("Clear", on_click=clear_query, use_container_width=True)

    if st.session_state.pop("empty_warning", False):
        st.warning("Type, speak, or attach a photo for me first 💙")

    pending = st.session_state.pop("pending_query", None)
    if pending is not None:
        img_bytes = None
        mime_type = "image/jpeg"
        uploaded = st.session_state.get("gallery_photo") or st.session_state.get("camera_photo")
        if uploaded is not None:
            img_bytes = uploaded.getvalue()
            mime_type = getattr(uploaded, "type", None) or "image/jpeg"

        hist_label = pending if pending else "[Photo Question]"
        add_history("Solve", hist_label)

        with st.spinner("EV is thinking with all her heart… 💙"):
            ok, text, detected_subj = generate_answer(pending, subject, level, img_bytes, mime_type)

        if ok:
            st.session_state.last = {
                "query": hist_label,
                "answer": text,
                "subject": detected_subj,
                "ts": get_india_now().strftime("%Y-%m-%d %I:%M:%S %p IST"),
            }
            if st.session_state.get("auto_speak"):
                st.session_state.answer_autoplay = True
            st.rerun()
        else:
            st.session_state.last = {
                "query": hist_label,
                "answer": "",
                "subject": detected_subj,
                "ts": "",
            }
            st.error(text)

    last = st.session_state.last
    if last:
        quoted = "> " + last["query"].replace("\n", "\n> ")
        if last["answer"]:
            st.markdown(f"**You asked** · {last['ts']} · *Subject: {html.escape(last.get('subject', 'Auto-detect'))}*")
            st.markdown(quoted)
            with st.container(border=True):
                st.markdown(last["answer"])
            speech_widget(
                extract_speech_text(last["answer"]),
                autoplay=st.session_state.pop("answer_autoplay", False),
            )
        st.markdown("#### 🔗 Related resources")
        render_links(last["query"], last.get("subject", subject))


def render_links_tab():
    st.markdown("Enter any Class 9–12 PCMB question, CS problem, or CBSE English chapter/poem.")
    with st.form("search_form"):
        topic = st.text_input(
            "What do you want to learn about?",
            key="search_input",
            placeholder="e.g. The Last Lesson, A Photograph, Python dictionary, quadratic equations",
        )
        link_subj = st.selectbox("Subject filter", SUBJECTS, key="link_subject_choice")
        go = st.form_submit_button("🔎 Generate Links", use_container_width=True)
    if go:
        topic = topic.strip()
        if topic:
            st.session_state.last_search = topic[:300]
            st.session_state.last_search_subj = detect_subject(topic, link_subj)
            add_history("Search", topic)
        else:
            st.warning("Tell me a topic first 💙")
    if st.session_state.last_search:
        st.markdown(f"#### Links for “{html.escape(st.session_state.last_search)}”")
        render_links(st.session_state.last_search, st.session_state.get("last_search_subj", "Auto-detect"))


def render_calculator_tab():
    st.markdown("### 🧮 Normal & Scientific Calculator")
    st.toggle("Degrees mode for sin / cos / tan / asin / acos / atan", key="calc_deg", value=True)
    st.caption(
        "Supports +, -, *, /, ^ (power), sin, cos, tan, asin, acos, atan, sinh, cosh, tanh, "
        "sqrt, cbrt, log (base 10), ln (natural log), exp, fact(n), gcd(a,b), lcm(a,b), pi, e."
    )

    pad_cols = st.columns(5)
    quick_tokens = [
        ("sin(", "sin("),
        ("cos(", "cos("),
        ("tan(", "tan("),
        ("sqrt(", "sqrt("),
        ("log(", "log("),
    ]
    for idx, (label, tok) in enumerate(quick_tokens):
        with pad_cols[idx]:
            if st.button(label, key=f"calc_tok_{idx}", use_container_width=True):
                st.session_state.calc_expr = (st.session_state.get("calc_expr", "") + tok)
                st.rerun()

    pad_cols2 = st.columns(5)
    quick_tokens2 = [
        ("ln(", "ln("),
        ("fact(", "fact("),
        ("^", "^"),
        ("pi", "pi"),
        ("e", "e"),
    ]
    for idx, (label, tok) in enumerate(quick_tokens2):
        with pad_cols2[idx]:
            if st.button(label, key=f"calc_tok2_{idx}", use_container_width=True):
                st.session_state.calc_expr = (st.session_state.get("calc_expr", "") + tok)
                st.rerun()

    expr_val = st.text_input("Expression", key="calc_expr", placeholder="e.g. sin(30) + sqrt(144) * log(100)")
    c1, c2 = st.columns([2, 1])
    with c1:
        if st.button("Calculate", key="calc_run_btn", use_container_width=True):
            ok, res = eval_scientific_expr(expr_val)
            st.session_state.calc_result = res if ok else f"Error: {res}"
            add_history("Solve", f"Calc: {expr_val} = {st.session_state.calc_result}")
    with c2:
        if st.button("Clear Calc", key="calc_clr_btn", use_container_width=True):
            st.session_state.calc_expr = ""
            st.session_state.calc_result = ""
            st.rerun()

    if st.session_state.calc_result:
        st.markdown(
            f'<div class="glass"><div class="who">Result</div>'
            f'<div class="line">{html.escape(st.session_state.calc_result)}</div></div>',
            unsafe_allow_html=True,
        )


def render_main():
    st.markdown(f"# {APP_TITLE}")

    greeting = st.session_state.greeting or GREETINGS[0]
    st.markdown(
        f'<div class="glass"><div class="who">EV 🧬</div>'
        f'<div class="line">{html.escape(greeting)}</div></div>',
        unsafe_allow_html=True,
    )
    auto_wish_widget(greeting, should_speak=st.session_state.pop("greet_autoplay", False))

    tab_solve, tab_links, tab_calc = st.tabs([
        "🧠 Solve & Learn",
        "🔎 Web & YouTube Links",
        "🧮 Calculator",
    ])
    with tab_solve:
        render_solver_tab()
    with tab_links:
        render_links_tab()
    with tab_calc:
        render_calculator_tab()


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------
def main():
    st.set_page_config(
        page_title=APP_TITLE,
        page_icon="🧬",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    init_state()
    st.markdown("<style>" + CSS + "</style>", unsafe_allow_html=True)
    render_banner()

    if not st.session_state.unlocked:
        render_lock_screen()
        return

    render_sidebar()
    render_main()


main()
