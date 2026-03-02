import streamlit as st
from groq import Groq
import imaplib
import smtplib
import email
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.header import decode_header
import json
import re
import time
from datetime import datetime

st.set_page_config(page_title="📧 Chottu Chart Email Bot", page_icon="📧", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@700;800&family=DM+Sans:wght@400;500;600&display=swap');
html,body,[class*="css"]{font-family:'DM Sans',sans-serif}
#MainMenu,footer,header{visibility:hidden}
.block-container{padding-top:1.5rem;padding-bottom:2rem}

.hero{background:linear-gradient(135deg,#0f172a,#1e1b4b);
  border-radius:20px;padding:26px 32px;margin-bottom:20px;
  border:1px solid rgba(255,255,255,.07);
  display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px}
.hero h1{font-family:'Syne',sans-serif;font-size:1.7rem;font-weight:800;
  color:#fff;letter-spacing:-.03em;margin:0 0 4px}
.hero p{color:rgba(255,255,255,.45);font-size:.82rem;margin:0}
.hero-badge{display:inline-flex;align-items:center;gap:6px;
  background:rgba(99,102,241,.2);border:1px solid rgba(99,102,241,.35);
  color:#a5b4fc;font-size:.68rem;font-weight:700;letter-spacing:.1em;
  text-transform:uppercase;padding:3px 12px;border-radius:100px;margin-bottom:8px}
.dot{width:5px;height:5px;border-radius:50%;background:#818cf8;
  animation:blink 1.6s infinite;display:inline-block}
@keyframes blink{0%,100%{opacity:.3}50%{opacity:1}}

/* STATUS BAR */
.status-bar{display:flex;align-items:center;gap:12px;
  background:#fff;border:1px solid #e2e8f0;border-radius:12px;
  padding:12px 18px;margin-bottom:16px;flex-wrap:wrap}
.status-dot{width:8px;height:8px;border-radius:50%;flex-shrink:0}
.status-dot.connected{background:#10b981;box-shadow:0 0 0 3px rgba(16,185,129,.2);animation:statusPulse 2s infinite}
.status-dot.disconnected{background:#ef4444}
@keyframes statusPulse{0%,100%{box-shadow:0 0 0 3px rgba(16,185,129,.2)}50%{box-shadow:0 0 0 6px rgba(16,185,129,0)}}
.status-text{font-size:.82rem;font-weight:600;color:#334155}
.status-sub{font-size:.72rem;color:#94a3b8;margin-left:auto}

/* MAIL CARD */
.mail-card{background:#fff;border:1.5px solid #e2e8f0;border-radius:14px;
  padding:18px;margin-bottom:12px;cursor:pointer;
  transition:border-color .2s,box-shadow .2s}
.mail-card:hover{border-color:#6366f1;box-shadow:0 4px 16px rgba(99,102,241,.1)}
.mail-card.selected{border-color:#6366f1;box-shadow:0 0 0 3px rgba(99,102,241,.1)}
.mail-card.unread{border-left:3px solid #6366f1}
.mail-from{font-size:.88rem;font-weight:700;color:#0f172a;margin-bottom:3px}
.mail-subject{font-size:.85rem;font-weight:600;color:#334155;margin-bottom:4px}
.mail-preview{font-size:.78rem;color:#64748b;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mail-time{font-size:.7rem;color:#94a3b8;margin-top:6px}
.unread-badge{display:inline-block;width:8px;height:8px;
  border-radius:50%;background:#6366f1;margin-right:6px}

/* REPLY CARD */
.reply-card{background:#fff;border:1.5px solid #e2e8f0;border-radius:14px;
  padding:20px;margin-bottom:14px;transition:border-color .2s}
.reply-card:hover{border-color:#6366f1}
.reply-tag{font-size:.7rem;font-weight:700;letter-spacing:.08em;
  text-transform:uppercase;padding:3px 10px;border-radius:100px}
.tag-professional{background:rgba(99,102,241,.1);color:#6366f1;border:1px solid rgba(99,102,241,.25)}
.tag-friendly{background:rgba(16,185,129,.1);color:#059669;border:1px solid rgba(16,185,129,.25)}
.tag-brief{background:rgba(107,114,128,.1);color:#374151;border:1px solid rgba(107,114,128,.25)}
.reply-body-box{background:#f8fafc;border-radius:10px;padding:14px;
  font-size:.88rem;color:#374151;line-height:1.75;white-space:pre-wrap;margin:10px 0}

/* SENT badge */
.sent-badge{background:#ecfdf5;border:1px solid #6ee7b7;color:#059669;
  font-size:.72rem;font-weight:700;padding:3px 10px;border-radius:100px}

div.stButton>button{border-radius:10px!important;font-weight:600!important;
  font-family:'DM Sans',sans-serif!important;transition:all .2s!important}
div.stButton>button[kind="primary"]{
  background:linear-gradient(135deg,#6366f1,#4f46e5)!important;
  color:#fff!important;border:none!important}
div.stButton>button[kind="primary"]:hover{
  transform:translateY(-2px)!important;box-shadow:0 8px 20px rgba(99,102,241,.35)!important}
div.stTextArea textarea{border-radius:10px!important;
  border:1.5px solid #e2e8f0!important;font-size:.88rem!important}
div.stTextArea textarea:focus{border-color:#6366f1!important;
  box-shadow:0 0 0 3px rgba(99,102,241,.1)!important}
</style>
""", unsafe_allow_html=True)

# ── Credentials from Secrets ──────────────────────────────────────────
GMAIL_USER     = st.secrets.get("GMAIL_USER", "")
GMAIL_PASSWORD = st.secrets.get("GMAIL_APP_PASSWORD", "")
GROQ_KEY       = st.secrets.get("GROQ_API_KEY", "")

# ── Session State ─────────────────────────────────────────────────────
for key, val in {
    "emails": [], "selected_idx": None,
    "replies": {}, "sent_ids": set(),
    "connected": False, "last_fetch": None,
    "custom_reply": {}
}.items():
    if key not in st.session_state:
        st.session_state[key] = val

# ── Gmail Functions ───────────────────────────────────────────────────
def decode_str(s):
    if not s:
        return ""
    parts = decode_header(s)
    result = ""
    for part, enc in parts:
        if isinstance(part, bytes):
            result += part.decode(enc or "utf-8", errors="replace")
        else:
            result += str(part)
    return result

def get_body(msg):
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            ct = part.get_content_type()
            disp = str(part.get("Content-Disposition", ""))
            if ct == "text/plain" and "attachment" not in disp:
                payload = part.get_payload(decode=True)
                if payload:
                    body += payload.decode("utf-8", errors="replace")
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            body = payload.decode("utf-8", errors="replace")
    return body.strip()

def fetch_emails(limit=15):
    """Fetch recent emails via IMAP"""
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_PASSWORD)
        mail.select("inbox")

        _, data = mail.search(None, "ALL")
        ids = data[0].split()
        ids = ids[-limit:][::-1]  # Latest first

        emails = []
        for eid in ids:
            _, msg_data = mail.fetch(eid, "(RFC822)")
            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)

            from_   = decode_str(msg.get("From", ""))
            subject = decode_str(msg.get("Subject", "(No Subject)"))
            date_   = msg.get("Date", "")
            msg_id  = msg.get("Message-ID", str(eid.decode()))
            body    = get_body(msg)

            # Parse date
            try:
                from email.utils import parsedate_to_datetime
                dt = parsedate_to_datetime(date_)
                date_fmt = dt.strftime("%d %b %Y, %I:%M %p")
            except:
                date_fmt = date_

            emails.append({
                "id":      msg_id,
                "uid":     eid.decode(),
                "from":    from_,
                "subject": subject,
                "date":    date_fmt,
                "body":    body[:3000],
                "preview": body[:120].replace("\n", " "),
            })

        mail.logout()
        st.session_state.connected = True
        st.session_state.last_fetch = datetime.now().strftime("%I:%M %p")
        return emails
    except Exception as e:
        st.session_state.connected = False
        return []

def send_reply(to_email, subject, body):
    """Send reply via SMTP"""
    try:
        msg = MIMEMultipart()
        msg["From"]    = GMAIL_USER
        msg["To"]      = to_email
        msg["Subject"] = subject if subject.startswith("Re:") else f"Re: {subject}"
        msg.attach(MIMEText(body, "plain"))

        server = smtplib.SMTP_SSL("smtp.gmail.com", 465)
        server.login(GMAIL_USER, GMAIL_PASSWORD)
        server.sendmail(GMAIL_USER, to_email, msg.as_string())
        server.quit()
        return True, "✅ Email sent successfully!"
    except Exception as e:
        return False, f"❌ Send failed: {e}"

# ── Groq ──────────────────────────────────────────────────────────────
def generate_replies(email_data):
    if not GROQ_KEY:
        st.error("⚠️ Add GROQ_API_KEY in Streamlit Secrets!")
        return []
    client = Groq(api_key=GROQ_KEY)

    prompt = f"""You are an email assistant for Chottu Chart EA (Forex trading bot business).

Received Email:
From: {email_data['from']}
Subject: {email_data['subject']}
Body:
{email_data['body'][:1500]}

Generate 3 email replies with these tones: Professional, Friendly, Brief.

About Chottu Chart EA:
- Automated Forex/Gold (XAU/USD) trading EA
- Price: $250 one-time
- Works on MT4 & MT5
- Lifetime license, no renewal
- 24/7 automated trading

Return ONLY valid JSON array:
[
  {{
    "tone": "Professional",
    "subject": "Re: {email_data['subject']}",
    "body": "complete ready-to-send reply..."
  }},
  {{
    "tone": "Friendly",
    "subject": "Re: {email_data['subject']}",
    "body": "..."
  }},
  {{
    "tone": "Brief",
    "subject": "Re: {email_data['subject']}",
    "body": "..."
  }}
]

Sign all replies with: Team Chottu Chart EA"""

    try:
        msg = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            max_tokens=1500,
            messages=[{"role": "user", "content": prompt}]
        )
        raw = msg.choices[0].message.content
        raw = re.sub(r"```json|```", "", raw).strip()
        start = raw.find("[")
        end   = raw.rfind("]") + 1
        return json.loads(raw[start:end])
    except Exception as e:
        return []

# ════════════════════════════════════════════════════════════════════
# UI
# ════════════════════════════════════════════════════════════════════

# HERO
st.markdown(f"""
<div class="hero">
  <div>
    <div class="hero-badge"><span class="dot"></span>Gmail + Groq AI</div>
    <h1>📧 Chottu Chart Email Bot</h1>
    <p>{GMAIL_USER or 'Connect your Gmail in Secrets'}</p>
  </div>
  <div style="text-align:right">
    <div style="font-size:2rem">📬</div>
    <div style="color:rgba(255,255,255,.4);font-size:.75rem">Auto Reply System</div>
  </div>
</div>
""", unsafe_allow_html=True)

# Config check
if not GMAIL_USER or not GMAIL_PASSWORD or not GROQ_KEY:
    st.error("""⚠️ **Secrets missing!** Add these in Streamlit → Settings → Secrets:
```toml
GMAIL_USER = "chottochart@gmail.com"
GMAIL_APP_PASSWORD = "xxxx xxxx xxxx xxxx"
GROQ_API_KEY = "gsk_xxx"
```
**Get App Password:** myaccount.google.com → Security → 2-Step Verification ON → App Passwords""")
    st.stop()

# STATUS BAR
status_cls  = "connected" if st.session_state.connected else "disconnected"
status_txt  = f"Connected — {GMAIL_USER}" if st.session_state.connected else "Not connected"
last_fetch  = f"Last fetched: {st.session_state.last_fetch}" if st.session_state.last_fetch else "Click Refresh to load emails"

st.markdown(f"""
<div class="status-bar">
  <div class="status-dot {status_cls}"></div>
  <div class="status-text">{status_txt}</div>
  <div class="status-sub">{last_fetch}</div>
</div>
""", unsafe_allow_html=True)

# CONTROLS
ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([2, 1, 1, 1])
with ctrl1:
    limit = st.selectbox("Show emails", [10, 15, 25, 50], index=1, label_visibility="collapsed")
with ctrl2:
    refresh_btn = st.button("🔄 Refresh", use_container_width=True)
with ctrl3:
    auto_refresh = st.checkbox("⏱ Auto (30s)")
with ctrl4:
    st.markdown(f"<div style='font-size:.75rem;color:#94a3b8;padding-top:10px'>{len(st.session_state.emails)} emails</div>", unsafe_allow_html=True)

# Auto refresh
if auto_refresh:
    time.sleep(30)
    refresh_btn = True

if refresh_btn or not st.session_state.emails:
    with st.spinner("📬 Fetching emails from Gmail..."):
        st.session_state.emails = fetch_emails(limit)
        if not st.session_state.emails:
            st.error("❌ Could not connect. Check your App Password and IMAP settings.")
        else:
            st.success(f"✅ {len(st.session_state.emails)} emails loaded!")
            st.rerun()

# MAIN LAYOUT
if st.session_state.emails:
    left_col, right_col = st.columns([2, 3])

    # ── LEFT — EMAIL LIST ──────────────────────────────────────────
    with left_col:
        st.markdown("#### 📬 Inbox")

        for i, em in enumerate(st.session_state.emails):
            is_selected = (st.session_state.selected_idx == i)
            is_sent     = em["id"] in st.session_state.sent_ids
            card_cls    = "mail-card selected" if is_selected else "mail-card"

            sent_html = '<span class="sent-badge">✅ Replied</span>' if is_sent else ""

            # Extract clean from name
            from_raw  = em["from"]
            from_name = from_raw.split("<")[0].strip().strip('"') or from_raw

            st.markdown(f"""
            <div class="{card_cls}">
              <div class="mail-from">
                {'<span class="unread-badge"></span>' if not is_sent else ''}
                {from_name[:35]}
              </div>
              <div class="mail-subject">{em['subject'][:50]}</div>
              <div class="mail-preview">{em['preview'][:80]}...</div>
              <div class="mail-time">{em['date']} &nbsp; {sent_html}</div>
            </div>
            """, unsafe_allow_html=True)

            if st.button(f"Open →", key=f"open_{i}", use_container_width=True):
                st.session_state.selected_idx = i
                # Auto-generate replies
                if em["id"] not in st.session_state.replies:
                    with st.spinner("🤖 Generating AI replies..."):
                        replies = generate_replies(em)
                        st.session_state.replies[em["id"]] = replies
                st.rerun()

    # ── RIGHT — EMAIL DETAIL + REPLIES ────────────────────────────
    with right_col:
        idx = st.session_state.selected_idx

        if idx is None:
            st.markdown("""
            <div style="text-align:center;padding:60px 20px;
              background:#fff;border:2px dashed #e2e8f0;border-radius:16px">
              <div style="font-size:3rem;margin-bottom:12px">📧</div>
              <div style="font-family:'Syne',sans-serif;font-size:1.1rem;
                font-weight:700;color:#0f172a;margin-bottom:6px">
                Select an email to reply
              </div>
              <div style="color:#64748b;font-size:.85rem">
                AI will generate 3 reply options automatically
              </div>
            </div>
            """, unsafe_allow_html=True)
        else:
            em = st.session_state.emails[idx]

            # Email detail
            with st.expander("📨 Original Email", expanded=True):
                st.markdown(f"**From:** {em['from']}")
                st.markdown(f"**Subject:** {em['subject']}")
                st.markdown(f"**Date:** {em['date']}")
                st.divider()
                st.text(em["body"][:2000])

            # AI Replies
            replies = st.session_state.replies.get(em["id"], [])

            if not replies:
                if st.button("🤖 Generate AI Replies", type="primary", use_container_width=True):
                    with st.spinner("Generating..."):
                        replies = generate_replies(em)
                        st.session_state.replies[em["id"]] = replies
                        st.rerun()
            else:
                st.markdown("#### ✨ AI Generated Replies")

                tone_tags = {
                    "Professional": "tag-professional",
                    "Friendly":     "tag-friendly",
                    "Brief":        "tag-brief",
                }

                for j, reply in enumerate(replies):
                    tone    = reply.get("tone", "Reply")
                    subject = reply.get("subject", f"Re: {em['subject']}")
                    body    = reply.get("body", "")
                    tag_cls = tone_tags.get(tone, "tag-professional")

                    # Custom edit
                    edit_key = f"edit_{em['id']}_{j}"
                    current_body = st.session_state.custom_reply.get(edit_key, body)

                    st.markdown(f"""
                    <div class="reply-card">
                      <div style="display:flex;align-items:center;gap:8px;margin-bottom:12px">
                        <span class="reply-tag {tag_cls}">✉️ {tone}</span>
                      </div>
                      <div style="font-size:.72rem;font-weight:700;letter-spacing:.06em;
                        text-transform:uppercase;color:#64748b;margin-bottom:4px">Subject</div>
                      <div style="font-size:.9rem;font-weight:600;color:#0f172a;
                        margin-bottom:12px">{subject}</div>
                    </div>
                    """, unsafe_allow_html=True)

                    # Editable reply body
                    edited = st.text_area(
                        f"Edit reply ({tone})",
                        value=current_body,
                        height=160,
                        key=f"ta_{em['id']}_{j}",
                        label_visibility="collapsed"
                    )
                    st.session_state.custom_reply[edit_key] = edited

                    # Send / Regen buttons
                    bc1, bc2 = st.columns(2)
                    with bc1:
                        already_sent = em["id"] in st.session_state.sent_ids
                        btn_label = "✅ Sent!" if already_sent else f"📤 Send {tone} Reply"
                        if st.button(btn_label, key=f"send_{em['id']}_{j}",
                                     type="primary", use_container_width=True,
                                     disabled=already_sent):
                            # Extract clean TO email
                            to_raw = em["from"]
                            to_email = re.search(r"<(.+?)>", to_raw)
                            to_email = to_email.group(1) if to_email else to_raw.strip()

                            success, msg = send_reply(to_email, subject, edited)
                            if success:
                                st.session_state.sent_ids.add(em["id"])
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)
                    with bc2:
                        if st.button(f"🔄 Regenerate", key=f"regen_{em['id']}_{j}",
                                     use_container_width=True):
                            with st.spinner("Regenerating..."):
                                new_replies = generate_replies(em)
                                if new_replies:
                                    st.session_state.replies[em["id"]] = new_replies
                                    # Clear custom edits
                                    for k in list(st.session_state.custom_reply.keys()):
                                        if em["id"] in k:
                                            del st.session_state.custom_reply[k]
                                    st.rerun()

                    st.markdown("---")

                # Custom compose
                with st.expander("✍️ Write Custom Reply"):
                    custom_to      = em["from"].split("<")[-1].strip(">") if "<" in em["from"] else em["from"]
                    custom_subject = f"Re: {em['subject']}"
                    custom_body    = st.text_area("Your reply", height=200, key=f"custom_{em['id']}")
                    if st.button("📤 Send Custom Reply", type="primary", use_container_width=True):
                        if custom_body.strip():
                            success, msg = send_reply(custom_to, custom_subject, custom_body)
                            if success:
                                st.session_state.sent_ids.add(em["id"])
                                st.success(msg)
                            else:
                                st.error(msg)
                        else:
                            st.warning("Write something first!")

else:
    if GMAIL_USER and GMAIL_PASSWORD:
        st.info("👆 Click **Refresh** to load your emails from Gmail")
