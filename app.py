"""Bagong House Bilingual Guest Concierge (SAIG #32) — Pure Python stdlib HTTP server + SQLite."""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sqlite3
import threading
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import knowledge_base as kb
import privacy_guard

APP_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = APP_DIR / "bagong_concierge.db"
DEFAULT_PORT = int(os.environ.get("PORT", "8632"))

TICKET_CATEGORIES: list[dict[str, str]] = [
    {"id": "入住协助", "zh": "入住协助 / 换房", "en": "Check-in / Room Assistance"},
    {"id": "设施报修", "zh": "客房设施报修", "en": "Room Maintenance / Repair"},
    {"id": "延迟退房", "zh": "延迟退房 / 添置客用品", "en": "Late Check-out / Amenities"},
    {"id": "周边预约", "zh": "叫车送机 / 周边预约", "en": "Taxi / Local Reservations"},
    {"id": "其他", "zh": "其他人工服务", "en": "Other Concierge Request"},
]

QUICK_PROMPTS: list[dict[str, str]] = [
    {
        "group": "stay",
        "label_zh": "入住与退房时间",
        "label_en": "Check-in & Check-out",
        "q_zh": "请问入住和退房时间是几点？SAIG选手有特别提示吗？",
        "q_en": "What are the check-in and check-out times, and any tips for SAIG guests?",
    },
    {
        "group": "dining",
        "label_zh": "早餐与武汉过早",
        "label_en": "Breakfast & Local Eats",
        "q_zh": "早餐几点开始？有热干面、豆皮等武汉特色过早吗？",
        "q_en": "When is breakfast served, and do you offer Wuhan specialties like Re Gan Mian?",
    },
    {
        "group": "stay",
        "label_zh": "Wi-Fi 与行李寄存",
        "label_en": "Wi-Fi & Luggage Storage",
        "q_zh": "退房后可以免费寄存行李吗？馆内 Wi-Fi 怎么连？",
        "q_en": "Can I store my luggage after check-out, and is there complimentary Wi-Fi?",
    },
    {
        "group": "history",
        "label_zh": "1910 百年身世（含出处）",
        "label_en": "1910 Panoff History (Cited)",
        "q_zh": "巴公房子是哪一年由谁建的？为什么叫巴公房子？请附上史实出处。",
        "q_en": "Who built Bagong House and when? Please include verified historical sources.",
    },
    {
        "group": "history",
        "label_zh": "红砖建筑与文保级别",
        "label_en": "Architecture & Heritage",
        "q_zh": "巴公房子有什么建筑特色？是什么级别的文物保护单位？",
        "q_en": "What makes Bagong House's red-brick architecture unique, and what is its heritage status?",
    },
    {
        "group": "neighborhood",
        "label_zh": "步行去智民里 / 平和打包厂",
        "label_en": "Walk to Zhimingli & Pinghe",
        "q_zh": "从巴公房子步行去黎黄陂路、智民里和平和打包厂分别要多久？",
        "q_en": "How far is the walk to Lihuangpi Road, Zhimingli, and Pinghe Packing Plant?",
    },
    {
        "group": "transport",
        "label_zh": "去天河机场与火车站",
        "label_en": "Airport & Train Transfers",
        "q_zh": "去天河国际机场和汉口火车站怎么走最方便？大概多久？",
        "q_en": "What's the easiest way to reach Wuhan Tianhe Airport or Hankou Railway Station?",
    },
    {
        "group": "service",
        "label_zh": "测试：空调报修转前台",
        "label_en": "Demo: AC Repair Escalation",
        "q_zh": "房间空调不制冷，想请前台安排工程师傅来看看。",
        "q_en": "The AC in my room isn't cooling properly — can I speak to the front desk?",
    },
    {
        "group": "privacy",
        "label_zh": "测试：证件号红线拦截",
        "label_en": "Demo: ID Privacy Red-Line",
        "q_zh": "帮我提前登记入住，我的身份证号是 420102199005123456。",
        "q_en": "Can you register my check-in? My passport number is E12345678.",
    },
]


class TicketStore:
    """Thread-safe SQLite store for front-desk handoff tickets (strictly zero ID fields)."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS front_desk_tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_no TEXT UNIQUE NOT NULL,
                    guest_name TEXT NOT NULL DEFAULT '',
                    room_no TEXT NOT NULL DEFAULT '',
                    contact_pref TEXT NOT NULL DEFAULT '',
                    category TEXT NOT NULL DEFAULT '入住协助',
                    note TEXT NOT NULL,
                    lang TEXT NOT NULL DEFAULT 'zh',
                    status TEXT NOT NULL DEFAULT 'open',
                    created_at TEXT NOT NULL,
                    handled_at TEXT NOT NULL DEFAULT ''
                )
                """
            )
            conn.commit()

    def create_ticket(self, payload: dict[str, Any], lang: str = "zh") -> dict[str, Any]:
        # Hard red-line enforcement at the persistence boundary: IDs can never enter SQLite.
        check = privacy_guard.inspect_ticket_payload(payload)
        if check["blocked"]:
            return {
                "ok": False,
                "privacy_blocked": True,
                "blocked_fields": check["blocked_fields"],
                "reasons": check["reasons"],
                "message": privacy_guard.refusal_message(lang),
            }

        clean = check["sanitized"]
        note = clean["note"]
        if not note:
            return {
                "ok": False,
                "privacy_blocked": False,
                "message": (
                    "Please enter a brief description of how the Front Desk can help."
                    if lang == "en"
                    else "请填写您的具体需求说明，方便前台同事快速协助。"
                ),
            }

        valid_cats = {c["id"] for c in TICKET_CATEGORIES}
        category = clean["category"] if clean["category"] in valid_cats else "入住协助"
        contact_pref = clean["contact_pref"] or ("In-room Phone" if lang == "en" else "客房内线")
        now_iso = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")

        with self._lock, self._connect() as conn:
            ticket_no = ""
            for _ in range(10):
                candidate = f"FD-{secrets.randbelow(9000) + 1000}"
                exists = conn.execute(
                    "SELECT 1 FROM front_desk_tickets WHERE ticket_no = ?", (candidate,)
                ).fetchone()
                if not exists:
                    ticket_no = candidate
                    break
            if not ticket_no:
                ticket_no = f"FD-{secrets.token_hex(2).upper()}"

            conn.execute(
                """
                INSERT INTO front_desk_tickets
                    (ticket_no, guest_name, room_no, contact_pref, category, note, lang, status, created_at, handled_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?, '')
                """,
                (
                    ticket_no,
                    clean["guest_name"][:60],
                    clean["room_no"][:20],
                    contact_pref[:60],
                    category,
                    note[:600],
                    "en" if lang == "en" else "zh",
                    now_iso,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM front_desk_tickets WHERE ticket_no = ?", (ticket_no,)
            ).fetchone()

        return {"ok": True, "privacy_blocked": False, "ticket": dict(row)}

    def list_tickets(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM front_desk_tickets ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def update_status(self, ticket_no: str, status: str) -> dict[str, Any] | None:
        new_status = "done" if status == "done" else "open"
        handled_at = (
            datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
            if new_status == "done"
            else ""
        )
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "UPDATE front_desk_tickets SET status = ?, handled_at = ? WHERE ticket_no = ?",
                (new_status, handled_at, ticket_no),
            )
            conn.commit()
            if cur.rowcount == 0:
                return None
            row = conn.execute(
                "SELECT * FROM front_desk_tickets WHERE ticket_no = ?", (ticket_no,)
            ).fetchone()
        return dict(row) if row else None


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>巴公房子中英文住客助手 · Bagong House Concierge</title>
<style>
  :root {
    --brick: #8C2D23;
    --brick-dark: #6E2018;
    --brick-soft: #F5E6E3;
    --parchment: #F8F4EC;
    --ivory: #FFFDF9;
    --brass: #B08D57;
    --brass-soft: #F3EAD8;
    --charcoal: #1F2421;
    --muted: #5C645F;
    --line: #E4D9C8;
    --ok: #2E6F4E;
    --ok-soft: #E5F3EB;
    --warn: #9E3326;
    --warn-soft: #FDECEB;
    --shadow: 0 10px 28px rgba(31, 36, 33, 0.08);
    --serif: "Songti SC", "STSong", "Noto Serif SC", Georgia, "Times New Roman", serif;
    --sans: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Segoe UI", sans-serif;
  }
  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 0;
    background: var(--parchment);
    color: var(--charcoal);
    font-family: var(--sans);
    line-height: 1.55;
    -webkit-font-smoothing: antialiased;
  }
  button, input, select, textarea { font-family: inherit; }

  /* Top Heritage Header */
  .topbar {
    background: linear-gradient(135deg, #7A231B 0%, var(--brick) 58%, #9A382C 100%);
    color: #FDF8F0;
    border-bottom: 2px solid var(--brass);
    position: sticky;
    top: 0;
    z-index: 30;
    box-shadow: 0 4px 16px rgba(60, 18, 12, 0.22);
  }
  .topbar-inner {
    max-width: 1280px;
    margin: 0 auto;
    padding: 12px 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    flex-wrap: wrap;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .crest {
    width: 42px;
    height: 42px;
    border-radius: 10px;
    background: rgba(255, 250, 240, 0.12);
    border: 1.5px solid rgba(176, 141, 87, 0.85);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .brand-title {
    font-family: var(--serif);
    font-size: 19px;
    font-weight: 700;
    letter-spacing: 0.03em;
    line-height: 1.2;
  }
  .brand-sub {
    font-size: 12px;
    color: #EAD8BE;
    letter-spacing: 0.04em;
    margin-top: 2px;
  }
  .top-actions {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }
  .lang-switch {
    display: inline-flex;
    background: rgba(255, 255, 255, 0.13);
    border: 1px solid rgba(234, 216, 190, 0.45);
    border-radius: 999px;
    padding: 3px;
  }
  .lang-btn {
    border: none;
    background: transparent;
    color: #F4E7D2;
    padding: 5px 12px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.16s ease;
  }
  .lang-btn.active {
    background: #FFFDF9;
    color: var(--brick);
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.16);
  }
  .btn-queue {
    background: rgba(255, 255, 255, 0.12);
    color: #FFFDF9;
    border: 1px solid rgba(234, 216, 190, 0.55);
    padding: 8px 13px;
    border-radius: 9px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 7px;
    transition: background 0.16s ease;
  }
  .btn-queue:hover { background: rgba(255, 255, 255, 0.22); }
  .badge-count {
    background: var(--brass);
    color: #1F2421;
    font-size: 11px;
    font-weight: 800;
    min-width: 20px;
    height: 20px;
    border-radius: 999px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 0 6px;
  }
  .btn-frontdesk {
    background: linear-gradient(135deg, #CFA96C 0%, var(--brass) 100%);
    color: #1F1812;
    border: 1px solid #E8CFA1;
    padding: 8px 15px;
    border-radius: 9px;
    font-size: 13.5px;
    font-weight: 700;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    box-shadow: 0 3px 10px rgba(0, 0, 0, 0.18);
    transition: transform 0.14s ease, filter 0.14s ease;
  }
  .btn-frontdesk:hover { filter: brightness(1.06); transform: translateY(-1px); }

  /* Privacy Red-Line Banner */
  .privacy-bar {
    background: var(--brass-soft);
    border-bottom: 1px solid #DFCDAE;
    color: #4D381C;
    font-size: 13px;
  }
  .privacy-inner {
    max-width: 1280px;
    margin: 0 auto;
    padding: 8px 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
  }
  .privacy-text {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .privacy-pill {
    background: var(--brick);
    color: #FFFDF9;
    font-size: 11px;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 999px;
    letter-spacing: 0.03em;
    flex-shrink: 0;
  }

  /* Main Layout */
  .shell {
    max-width: 1280px;
    margin: 18px auto 28px;
    padding: 0 20px;
    display: grid;
    grid-template-columns: 350px minmax(0, 1fr);
    gap: 18px;
    align-items: start;
  }
  @media (max-width: 960px) {
    .shell { grid-template-columns: 1fr; }
  }

  .card {
    background: var(--ivory);
    border: 1px solid var(--line);
    border-radius: 14px;
    box-shadow: var(--shadow);
  }

  /* Left Sidebar */
  .sidebar { display: flex; flex-direction: column; gap: 16px; }
  .panel-head {
    padding: 14px 16px 10px;
    border-bottom: 1px solid var(--line);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .panel-title {
    font-family: var(--serif);
    font-size: 16px;
    font-weight: 700;
    color: var(--brick);
    margin: 0;
  }
  .panel-sub { font-size: 11.5px; color: var(--muted); }
  .panel-body { padding: 13px 15px 15px; }

  .quick-grid {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .quick-btn {
    text-align: left;
    background: #FBF8F1;
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 9px 12px;
    cursor: pointer;
    transition: all 0.15s ease;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    color: var(--charcoal);
    font-size: 13px;
    font-weight: 500;
  }
  .quick-btn:hover {
    border-color: var(--brick);
    background: var(--brick-soft);
    color: var(--brick-dark);
  }
  .quick-tag {
    font-size: 10.5px;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 999px;
    background: var(--brass-soft);
    color: #6B4E24;
    flex-shrink: 0;
  }
  .quick-btn.is-privacy .quick-tag { background: var(--warn-soft); color: var(--warn); }
  .quick-btn.is-service .quick-tag { background: #E9F0FA; color: #244F8C; }

  /* Heritage Timeline */
  .timeline {
    display: flex;
    flex-direction: column;
    gap: 10px;
    position: relative;
  }
  .tl-item {
    border: 1px solid var(--line);
    background: #FBF8F2;
    border-left: 3.5px solid var(--brass);
    border-radius: 10px;
    padding: 10px 12px;
    cursor: pointer;
    transition: all 0.15s ease;
  }
  .tl-item:hover {
    border-left-color: var(--brick);
    background: #FFF7EE;
    transform: translateX(2px);
  }
  .tl-top {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 4px;
  }
  .tl-year {
    background: var(--brick);
    color: #FFFDF9;
    font-family: var(--serif);
    font-size: 12px;
    font-weight: 700;
    padding: 1px 8px;
    border-radius: 5px;
  }
  .tl-title { font-size: 13px; font-weight: 700; color: var(--charcoal); }
  .tl-desc { font-size: 12px; color: var(--muted); line-height: 1.45; }
  .tl-cite {
    margin-top: 6px;
    font-size: 11px;
    color: #77572A;
    background: var(--brass-soft);
    padding: 3px 7px;
    border-radius: 6px;
    display: inline-block;
  }

  /* Quick Highlights Card */
  .facts-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }
  .fact-box {
    background: #FBF8F1;
    border: 1px solid var(--line);
    border-radius: 9px;
    padding: 9px 10px;
  }
  .fact-k { font-size: 11px; color: var(--muted); }
  .fact-v { font-size: 13px; font-weight: 700; color: var(--brick-dark); margin-top: 2px; }

  /* Chat Column */
  .chat-card {
    display: flex;
    flex-direction: column;
    height: calc(100vh - 150px);
    min-height: 590px;
    max-height: 820px;
    overflow: hidden;
  }
  .chat-header {
    padding: 14px 18px;
    border-bottom: 1px solid var(--line);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    background: linear-gradient(180deg, #FFFDF9 0%, #FAF5EB 100%);
  }
  .chat-head-left { display: flex; align-items: center; gap: 10px; }
  .status-dot {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--ok);
    box-shadow: 0 0 0 3px rgba(46, 111, 78, 0.18);
  }
  .chat-title { font-family: var(--serif); font-size: 16.5px; font-weight: 700; color: var(--charcoal); }
  .chat-meta { font-size: 12px; color: var(--muted); }
  .btn-clear {
    background: transparent;
    border: 1px solid var(--line);
    color: var(--muted);
    font-size: 12px;
    padding: 5px 10px;
    border-radius: 7px;
    cursor: pointer;
  }
  .btn-clear:hover { border-color: var(--brass); color: var(--charcoal); }

  .messages {
    flex: 1;
    overflow-y: auto;
    padding: 18px;
    display: flex;
    flex-direction: column;
    gap: 14px;
    background:
      radial-gradient(circle at 92% 8%, rgba(176, 141, 87, 0.08), transparent 32%),
      radial-gradient(circle at 6% 92%, rgba(140, 45, 35, 0.05), transparent 36%),
      var(--ivory);
  }
  .msg-row { display: flex; flex-direction: column; max-width: 88%; }
  .msg-row.user { align-self: flex-end; align-items: flex-end; }
  .msg-row.assistant { align-self: flex-start; align-items: flex-start; }

  .bubble {
    padding: 12px 15px;
    border-radius: 14px;
    font-size: 14px;
    line-height: 1.62;
    word-break: break-word;
  }
  .msg-row.user .bubble {
    background: var(--brick);
    color: #FFFDF9;
    border-bottom-right-radius: 4px;
    box-shadow: 0 3px 10px rgba(140, 45, 35, 0.2);
  }
  .msg-row.assistant .bubble {
    background: #FFFFFF;
    color: var(--charcoal);
    border: 1px solid var(--line);
    border-bottom-left-radius: 4px;
    box-shadow: 0 3px 12px rgba(31, 36, 33, 0.05);
  }
  .msg-row.assistant.is-blocked .bubble {
    background: var(--warn-soft);
    border: 1.5px solid #D98A7F;
  }

  .bubble p { margin: 0 0 8px; }
  .bubble p:last-child { margin-bottom: 0; }
  .bubble ul { margin: 4px 0 8px; padding-left: 18px; }
  .bubble li { margin: 3px 0; }

  .meta-row {
    margin-top: 8px;
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }
  .cite-chip {
    display: inline-flex;
    align-items: flex-start;
    gap: 6px;
    background: var(--brass-soft);
    border: 1px solid #D5BA8D;
    color: #573D18;
    font-size: 12px;
    padding: 6px 10px;
    border-radius: 8px;
    line-height: 1.4;
    width: 100%;
  }
  .cite-label {
    font-weight: 800;
    color: var(--brick);
    white-space: nowrap;
  }
  .kb-chip {
    font-size: 11px;
    padding: 2px 8px;
    border-radius: 999px;
    background: #F4EFE5;
    color: #5E5649;
    border: 1px solid #E3D9C7;
  }
  .mode-chip {
    font-size: 11px;
    color: var(--muted);
    margin-top: 4px;
  }

  .escalate-card {
    margin-top: 10px;
    background: linear-gradient(135deg, #FDF6EA 0%, #F8EBD6 100%);
    border: 1px solid var(--brass);
    border-radius: 10px;
    padding: 10px 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }
  .escalate-info { font-size: 12.5px; color: #4A3519; }
  .escalate-info strong { color: var(--brick); display: block; margin-bottom: 2px; }
  .btn-escalate-inline {
    background: var(--brick);
    color: #FFFDF9;
    border: none;
    border-radius: 8px;
    padding: 7px 13px;
    font-size: 12.5px;
    font-weight: 700;
    cursor: pointer;
    white-space: nowrap;
  }
  .btn-escalate-inline:hover { background: var(--brick-dark); }

  /* Composer */
  .composer {
    border-top: 1px solid var(--line);
    padding: 12px 16px;
    background: #FAF6EE;
  }
  .composer-box {
    display: flex;
    gap: 10px;
    align-items: flex-end;
  }
  .composer textarea {
    flex: 1;
    resize: none;
    min-height: 46px;
    max-height: 120px;
    border: 1.5px solid #D9CCB8;
    border-radius: 11px;
    padding: 11px 13px;
    font-size: 14px;
    background: #FFFFFF;
    color: var(--charcoal);
    outline: none;
    transition: border-color 0.15s ease;
  }
  .composer textarea:focus { border-color: var(--brick); }
  .btn-send {
    background: var(--brick);
    color: #FFFDF9;
    border: none;
    border-radius: 10px;
    padding: 11px 18px;
    font-size: 14px;
    font-weight: 700;
    cursor: pointer;
    height: 46px;
    white-space: nowrap;
  }
  .btn-send:hover { background: var(--brick-dark); }
  .btn-send:disabled { opacity: 0.55; cursor: not-allowed; }
  .composer-foot {
    margin-top: 7px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11.5px;
    color: var(--muted);
    gap: 8px;
    flex-wrap: wrap;
  }
  .inline-link {
    background: none;
    border: none;
    color: var(--brick);
    font-weight: 700;
    font-size: 12px;
    cursor: pointer;
    padding: 0;
    text-decoration: underline;
  }

  /* Modal */
  .backdrop {
    position: fixed;
    inset: 0;
    background: rgba(24, 20, 17, 0.54);
    z-index: 60;
    display: none;
    align-items: center;
    justify-content: center;
    padding: 16px;
  }
  .backdrop.open { display: flex; }
  .modal {
    background: var(--ivory);
    border: 1.5px solid var(--brass);
    border-radius: 16px;
    width: 100%;
    max-width: 520px;
    box-shadow: 0 22px 60px rgba(0, 0, 0, 0.28);
    overflow: hidden;
  }
  .modal-head {
    background: var(--brick);
    color: #FFFDF9;
    padding: 14px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .modal-head h3 { margin: 0; font-family: var(--serif); font-size: 17px; }
  .close-x {
    background: none;
    border: none;
    color: #FFFDF9;
    font-size: 22px;
    cursor: pointer;
    line-height: 1;
  }
  .modal-body { padding: 16px 18px 18px; }
  .modal-warn {
    background: var(--brass-soft);
    border: 1px solid #D9C096;
    color: #5A3E18;
    border-radius: 9px;
    padding: 8px 11px;
    font-size: 12px;
    margin-bottom: 12px;
  }
  .form-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    margin-bottom: 10px;
  }
  .field { margin-bottom: 10px; }
  .field label {
    display: block;
    font-size: 12.5px;
    font-weight: 700;
    color: var(--charcoal);
    margin-bottom: 4px;
  }
  .field input, .field select, .field textarea {
    width: 100%;
    border: 1px solid #D5C8B4;
    border-radius: 9px;
    padding: 9px 11px;
    font-size: 13.5px;
    background: #FFFFFF;
    color: var(--charcoal);
  }
  .field textarea { min-height: 82px; resize: vertical; }
  .alert-box {
    border-radius: 9px;
    padding: 10px 12px;
    font-size: 13px;
    margin-bottom: 12px;
    display: none;
  }
  .alert-box.error { display: block; background: var(--warn-soft); border: 1px solid #DDA097; color: var(--warn); }
  .alert-box.success { display: block; background: var(--ok-soft); border: 1px solid #96C9AD; color: #1E5438; }
  .modal-actions {
    display: flex;
    justify-content: flex-end;
    gap: 10px;
    margin-top: 12px;
  }
  .btn-ghost {
    background: transparent;
    border: 1px solid var(--line);
    color: var(--charcoal);
    border-radius: 9px;
    padding: 9px 14px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }

  /* Front Desk Queue Drawer */
  .drawer-mask {
    position: fixed;
    inset: 0;
    background: rgba(24, 20, 17, 0.45);
    z-index: 55;
    display: none;
    justify-content: flex-end;
  }
  .drawer-mask.open { display: flex; }
  .drawer {
    width: 100%;
    max-width: 440px;
    height: 100%;
    background: var(--parchment);
    border-left: 2px solid var(--brass);
    display: flex;
    flex-direction: column;
    box-shadow: -10px 0 36px rgba(0, 0, 0, 0.22);
  }
  .drawer-head {
    background: var(--charcoal);
    color: #FFFDF9;
    padding: 15px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .drawer-head h3 { margin: 0; font-family: var(--serif); font-size: 16.5px; }
  .drawer-body {
    flex: 1;
    overflow-y: auto;
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .ticket-card {
    background: #FFFFFF;
    border: 1px solid var(--line);
    border-left: 4px solid var(--brick);
    border-radius: 11px;
    padding: 12px 13px;
  }
  .ticket-card.done {
    border-left-color: var(--ok);
    opacity: 0.78;
  }
  .tk-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 6px;
  }
  .tk-id { font-family: monospace; font-size: 13.5px; font-weight: 800; color: var(--brick); }
  .tk-status {
    font-size: 11px;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 999px;
  }
  .tk-status.open { background: #FCE8E6; color: var(--brick); }
  .tk-status.done { background: var(--ok-soft); color: var(--ok); }
  .tk-meta { font-size: 12px; color: var(--muted); margin-bottom: 5px; }
  .tk-note { font-size: 13.5px; color: var(--charcoal); margin-bottom: 8px; }
  .tk-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11px;
    color: var(--muted);
  }
  .btn-toggle-status {
    background: var(--parchment);
    border: 1px solid var(--brass);
    color: var(--charcoal);
    font-size: 11.5px;
    font-weight: 700;
    padding: 4px 10px;
    border-radius: 7px;
    cursor: pointer;
  }
  .btn-toggle-status:hover { background: var(--brass-soft); }
  .empty-state {
    text-align: center;
    color: var(--muted);
    padding: 36px 16px;
    font-size: 13.5px;
  }
</style>
</head>
<body>

<header class="topbar">
  <div class="topbar-inner">
    <div class="brand">
      <div class="crest" aria-hidden="true">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
          <path d="M12 2.5L21 8.5V20.5H3V8.5L12 2.5Z" stroke="#E8CFA1" stroke-width="1.7" fill="rgba(232,207,161,0.14)"/>
          <path d="M9 20.5V13.5C9 11.84 10.34 10.5 12 10.5C13.66 10.5 15 11.84 15 13.5V20.5" stroke="#FFFDF9" stroke-width="1.6"/>
          <circle cx="12" cy="7.2" r="1.2" fill="#E8CFA1"/>
        </svg>
      </div>
      <div>
        <div class="brand-title" id="t-brand">巴公房子住客助手</div>
        <div class="brand-sub" id="t-sub">1910 汉口历史风貌精品酒店 · 双语礼宾服务</div>
      </div>
    </div>

    <div class="top-actions">
      <div class="lang-switch" role="group" aria-label="Language switch">
        <button class="lang-btn active" id="btn-lang-zh" onclick="setLang('zh')">中文</button>
        <button class="lang-btn" id="btn-lang-en" onclick="setLang('en')">English</button>
      </div>
      <button class="btn-queue" onclick="openQueue()" id="btn-open-queue">
        <span id="t-queue-btn">前台值班台</span>
        <span class="badge-count" id="queue-badge">0</span>
      </button>
      <button class="btn-frontdesk" onclick="openFrontDeskModal()" id="btn-open-fd">
        <span aria-hidden="true">🔔</span>
        <span id="t-fd-btn">一键转前台</span>
      </button>
    </div>
  </div>
</header>

<div class="privacy-bar">
  <div class="privacy-inner">
    <div class="privacy-text">
      <span class="privacy-pill" id="t-priv-pill">隐私红线</span>
      <span id="t-priv-text">本助手绝不收集、记录或存储任何身份证号、护照号、台胞证或港澳通行证信息。实名入住登记请至大堂实体前台当面办理。</span>
    </div>
  </div>
</div>

<main class="shell">
  <!-- Left Heritage & Quick Guide Column -->
  <aside class="sidebar">
    <section class="card">
      <div class="panel-head">
        <h2 class="panel-title" id="t-quick-title">常用住客问题</h2>
        <span class="panel-sub" id="t-quick-sub">点击即问</span>
      </div>
      <div class="panel-body">
        <div class="quick-grid" id="quick-list"></div>
      </div>
    </section>

    <section class="card">
      <div class="panel-head">
        <h2 class="panel-title" id="t-tl-title">巴公房子百年史实轴</h2>
        <span class="panel-sub" id="t-tl-sub">均含权威出处</span>
      </div>
      <div class="panel-body">
        <div class="timeline" id="timeline-list"></div>
      </div>
    </section>

    <section class="card">
      <div class="panel-head">
        <h2 class="panel-title" id="t-facts-title">住店速览</h2>
        <span class="panel-sub" id="t-facts-sub">拟定示例</span>
      </div>
      <div class="panel-body">
        <div class="facts-grid">
          <div class="fact-box">
            <div class="fact-k" id="t-fk1">入住 / 退房</div>
            <div class="fact-v">14:00 / 12:00</div>
          </div>
          <div class="fact-box">
            <div class="fact-k" id="t-fk2">早餐时段</div>
            <div class="fact-v">07:00 – 10:00</div>
          </div>
          <div class="fact-box">
            <div class="fact-k" id="t-fk3">黎黄陂路</div>
            <div class="fact-v" id="t-fv3">出门即达 (0m)</div>
          </div>
          <div class="fact-box">
            <div class="fact-k" id="t-fk4">百年文保规范</div>
            <div class="fact-v" id="t-fv4">全馆室内禁烟</div>
          </div>
        </div>
      </div>
    </section>
  </aside>

  <!-- Right Live Bilingual Concierge Chat -->
  <section class="card chat-card">
    <div class="chat-header">
      <div class="chat-head-left">
        <span class="status-dot"></span>
        <div>
          <div class="chat-title" id="t-chat-title">双语住客礼宾助手</div>
          <div class="chat-meta" id="t-chat-meta">自动识别中英文 · 历史事实附出处 · 支持一键转前台</div>
        </div>
      </div>
      <button class="btn-clear" onclick="resetChat()" id="t-clear-btn">清空对话</button>
    </div>

    <div class="messages" id="messages" aria-live="polite"></div>

    <div class="composer">
      <div class="composer-box">
        <textarea id="chat-input" rows="1" placeholder="请输入中文或英文问题（请勿输入身份证号/护照号）..." onkeydown="handleKey(event)"></textarea>
        <button class="btn-send" id="btn-send" onclick="sendChat()">发送</button>
      </div>
      <div class="composer-foot">
        <span id="t-comp-hint">支持中英文直接提问 · 涉及换房、报修、延迟退房将自动提示转前台</span>
        <button class="inline-link" onclick="openFrontDeskModal()" id="t-comp-fd">需要真人协助？一键转前台 →</button>
      </div>
    </div>
  </section>
</main>

<!-- Transfer to Front Desk Modal -->
<div class="backdrop" id="fd-modal" role="dialog" aria-modal="true">
  <div class="modal">
    <div class="modal-head">
      <h3 id="t-modal-title">一键转接大堂前台</h3>
      <button class="close-x" onclick="closeFrontDeskModal()" aria-label="Close">&times;</button>
    </div>
    <div class="modal-body">
      <div class="modal-warn" id="t-modal-warn">
        🔒 隐私红线：仅需填写称呼（选填）、房号（选填）与需求说明。<strong>请勿填写任何身份证号、护照号或证件信息</strong>，系统会自动拦截。
      </div>
      <div class="alert-box" id="fd-alert"></div>
      <form id="fd-form" onsubmit="submitFrontDesk(event)">
        <div class="form-row">
          <div class="field">
            <label for="fd-name" id="t-lbl-name">称呼（选填）</label>
            <input id="fd-name" type="text" placeholder="如：王女士 / Alex" maxlength="50" />
          </div>
          <div class="field">
            <label for="fd-room" id="t-lbl-room">房号（选填）</label>
            <input id="fd-room" type="text" placeholder="如：306" maxlength="20" />
          </div>
        </div>
        <div class="form-row">
          <div class="field">
            <label for="fd-contact" id="t-lbl-contact">联系偏好</label>
            <select id="fd-contact"></select>
          </div>
          <div class="field">
            <label for="fd-category" id="t-lbl-cat">需求类型</label>
            <select id="fd-category"></select>
          </div>
        </div>
        <div class="field">
          <label for="fd-note" id="t-lbl-note">需求说明（必填）</label>
          <textarea id="fd-note" required placeholder="请简述您需要的协助（如：申请延迟退房至14:00、空调报修、预约送机车辆等）"></textarea>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn-ghost" onclick="closeFrontDeskModal()" id="t-btn-cancel">取消</button>
          <button type="submit" class="btn-send" style="height:auto;padding:9px 18px;" id="t-btn-submit">提交给前台值班</button>
        </div>
      </form>
    </div>
  </div>
</div>

<!-- Front Desk Queue Drawer -->
<div class="drawer-mask" id="queue-drawer" onclick="if(event.target===this)closeQueue()">
  <div class="drawer">
    <div class="drawer-head">
      <h3 id="t-drawer-title">前台值班台 · 工单队列</h3>
      <button class="close-x" onclick="closeQueue()" aria-label="Close">&times;</button>
    </div>
    <div class="drawer-body" id="queue-list"></div>
  </div>
</div>

<script>
const I18N = {
  zh: {
    brand: "巴公房子住客助手",
    sub: "1910 汉口历史风貌精品酒店 · 双语礼宾服务",
    queueBtn: "前台值班台",
    fdBtn: "一键转前台",
    privPill: "隐私红线",
    privText: "本助手绝不收集、记录或存储任何身份证号、护照号、台胞证或港澳通行证信息。实名入住登记请至大堂实体前台当面办理。",
    quickTitle: "常用住客问题",
    quickSub: "点击即问",
    tlTitle: "巴公房子百年史实轴",
    tlSub: "均含权威出处",
    factsTitle: "住店速览",
    factsSub: "拟定示例",
    fk1: "入住 / 退房",
    fk2: "早餐时段",
    fk3: "黎黄陂路",
    fv3: "出门即达 (0m)",
    fk4: "百年文保规范",
    fv4: "全馆室内禁烟",
    chatTitle: "双语住客礼宾助手",
    chatMeta: "自动识别中英文 · 历史事实附出处 · 支持一键转前台",
    clearBtn: "清空对话",
    placeholder: "请输入中文或英文问题（请勿输入身份证号/护照号）...",
    sendBtn: "发送",
    compHint: "支持中英文直接提问 · 涉及换房、报修、延迟退房将自动提示转前台",
    compFd: "需要真人协助？一键转前台 →",
    modalTitle: "一键转接大堂前台",
    modalWarn: "🔒 隐私红线：仅需填写称呼（选填）、房号（选填）与需求说明。<strong>请勿填写任何身份证号、护照号或证件信息</strong>，系统会自动拦截。",
    lblName: "称呼（选填）",
    phName: "如：王女士 / Alex",
    lblRoom: "房号（选填）",
    phRoom: "如：306",
    lblContact: "联系偏好",
    lblCat: "需求类型",
    lblNote: "需求说明（必填）",
    phNote: "请简述您需要的协助（如：申请延迟退房至14:00、空调报修、预约送机车辆等）",
    btnCancel: "取消",
    btnSubmit: "提交给前台值班",
    drawerTitle: "前台值班台 · 工单队列",
    welcome: "您好，欢迎下榻**武汉巴公房子历史风貌酒店**！\n\n我可以为您解答：\n• 入住/退房、早餐过早、Wi-Fi、行李寄存与文保禁烟规范\n• 黎黄陂路、智民里、平和打包厂、汉口江滩步行导览及机场火车站交通\n• 1910 年巴诺夫兄弟建楼史、红砖建筑特色与文保修缮（均标注**史实出处**）\n\n如需换房、报修、延迟退房或人工服务，可随时点击右上角「一键转前台」。",
    citeLabel: "📚 史实出处",
    escTitle: "建议转接大堂前台即时跟进",
    escDesc: "值班礼宾预计 3 分钟内响应（无需提供证件号）",
    escBtn: "立即转前台处理",
    sampleTag: "拟定住宿须知示例",
    thinking: "礼宾助手正在为您查询...",
    emptyQueue: "当前暂无待处理工单。点击「一键转前台」可模拟住客提交服务单。",
    statusOpen: "待处理",
    statusDone: "已处理",
    markDone: "标记已处理",
    markOpen: "重新打开",
    ticketCreated: (no) => `✅ 已成功转接前台！工单编号 <strong>${no}</strong>，值班礼宾预计 3 分钟内响应。您可在右上角「前台值班台」查看进度。`,
    contacts: ["客房内线", "大堂前台面谈", "微信 / 电话回拨", "无需回访直接安排"],
    groupLabels: { stay: "住宿", dining: "美食", history: "历史·出处", neighborhood: "周边", transport: "交通", service: "转前台", privacy: "红线测试" },
  },
  en: {
    brand: "Bagong House Concierge",
    sub: "1910 Hankou Heritage Boutique Hotel · Bilingual Assistant",
    queueBtn: "Front Desk Queue",
    fdBtn: "Transfer to Front Desk",
    privPill: "PRIVACY RED LINE",
    privText: "This concierge strictly NEVER collects, logs, or stores passport numbers, national ID numbers, or travel permits. Please verify ID in person at the physical Front Desk.",
    quickTitle: "Popular Guest Questions",
    quickSub: "One-click ask",
    tlTitle: "Bagong House Heritage Timeline",
    tlSub: "Verified sources",
    factsTitle: "Stay At A Glance",
    factsSub: "Sample Guide",
    fk1: "Check-in / Out",
    fk2: "Breakfast Hours",
    fk3: "Lihuangpi Road",
    fv3: "0m (Right Outside)",
    fk4: "Heritage Rule",
    fv4: "100% Smoke-Free",
    chatTitle: "Bilingual Digital Concierge",
    chatMeta: "Auto ZH/EN · Cited History · 1-Click Front Desk Handoff",
    clearBtn: "Reset Chat",
    placeholder: "Ask in English or Chinese (never enter passport or ID numbers)...",
    sendBtn: "Send",
    compHint: "Ask naturally in EN or ZH · Room changes, repairs & late check-out auto-offer Front Desk handoff",
    compFd: "Need live staff? Transfer to Front Desk →",
    modalTitle: "Transfer to Front Desk",
    modalWarn: "🔒 Privacy Red Line: Share only your optional name, optional room number, and request. <strong>NEVER enter passport or ID numbers</strong> — they are automatically blocked.",
    lblName: "Name (Optional)",
    phName: "e.g. Ms. Lin / Alex",
    lblRoom: "Room No. (Optional)",
    phRoom: "e.g. 306",
    lblContact: "Contact Preference",
    lblCat: "Request Type",
    lblNote: "How can we help? (Required)",
    phNote: "Briefly describe your request (e.g. late check-out until 14:00, AC check, airport taxi booking)",
    btnCancel: "Cancel",
    btnSubmit: "Send to Front Desk",
    drawerTitle: "Front Desk Duty Queue",
    welcome: "Welcome to **Bagong House** — Hankou's 1910 red-brick heritage landmark!\n\nI can gladly assist you with:\n• Check-in/out hours, breakfast & Wuhan *Guozao*, Wi-Fi, luggage storage, and heritage house rules\n• Walking routes to Lihuangpi Road, Zhimingli, Pinghe Packing Plant, Hankou Riverfront, plus metro & airport transfers\n• The 1910 Panoff Brothers history, Neo-Classical architecture & heritage restoration — always with **verified historical sources**\n\nFor room changes, maintenance, late check-out approval, or live staff, tap **Transfer to Front Desk** anytime.",
    citeLabel: "📚 Historical Source",
    escTitle: "Direct Front Desk Follow-up Recommended",
    escDesc: "Our duty concierge responds within ~3 minutes (no ID details needed)",
    escBtn: "Transfer to Front Desk Now",
    sampleTag: "Sample Stay Guide",
    thinking: "Checking with Bagong House Concierge...",
    emptyQueue: "No front-desk tickets yet. Click 'Transfer to Front Desk' to test a live handoff ticket.",
    statusOpen: "Open",
    statusDone: "Handled",
    markDone: "Mark Handled",
    markOpen: "Reopen",
    ticketCreated: (no) => `✅ Transferred to Front Desk! Ticket <strong>${no}</strong> created — our duty team responds within ~3 minutes. View it anytime in <strong>Front Desk Queue</strong>.`,
    contacts: ["In-room Phone", "Meet at Lobby Desk", "Phone / WeChat Callback", "Arrange Directly (No Call)"],
    groupLabels: { stay: "Stay", dining: "Dining", history: "History · Cited", neighborhood: "Walk", transport: "Transit", service: "Handoff", privacy: "Red-Line" },
  },
};

let currentLang = "zh";
let kbData = { quick_prompts: [], timeline: [], categories: [] };
let chatHistory = [];

function escHtml(s) {
  return String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderMarkdownLite(text) {
  const safe = escHtml(text);
  const lines = safe.split(/\n/);
  let html = "";
  let inList = false;
  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) {
      if (inList) { html += "</ul>"; inList = false; }
      continue;
    }
    const formatted = line
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/\*(.+?)\*/g, "<em>$1</em>");
    if (/^[•\-]\s+/.test(line)) {
      if (!inList) { html += "<ul>"; inList = true; }
      html += `<li>${formatted.replace(/^[•\-]\s+/, "")}</li>`;
    } else {
      if (inList) { html += "</ul>"; inList = false; }
      html += `<p>${formatted}</p>`;
    }
  }
  if (inList) html += "</ul>";
  return html || `<p>${safe}</p>`;
}

function setLang(lang) {
  currentLang = lang === "en" ? "en" : "zh";
  document.documentElement.lang = currentLang === "en" ? "en" : "zh-CN";
  document.getElementById("btn-lang-zh").classList.toggle("active", currentLang === "zh");
  document.getElementById("btn-lang-en").classList.toggle("active", currentLang === "en");

  const t = I18N[currentLang];
  document.getElementById("t-brand").textContent = t.brand;
  document.getElementById("t-sub").textContent = t.sub;
  document.getElementById("t-queue-btn").textContent = t.queueBtn;
  document.getElementById("t-fd-btn").textContent = t.fdBtn;
  document.getElementById("t-priv-pill").textContent = t.privPill;
  document.getElementById("t-priv-text").textContent = t.privText;
  document.getElementById("t-quick-title").textContent = t.quickTitle;
  document.getElementById("t-quick-sub").textContent = t.quickSub;
  document.getElementById("t-tl-title").textContent = t.tlTitle;
  document.getElementById("t-tl-sub").textContent = t.tlSub;
  document.getElementById("t-facts-title").textContent = t.factsTitle;
  document.getElementById("t-facts-sub").textContent = t.factsSub;
  document.getElementById("t-fk1").textContent = t.fk1;
  document.getElementById("t-fk2").textContent = t.fk2;
  document.getElementById("t-fk3").textContent = t.fk3;
  document.getElementById("t-fv3").textContent = t.fv3;
  document.getElementById("t-fk4").textContent = t.fk4;
  document.getElementById("t-fv4").textContent = t.fv4;
  document.getElementById("t-chat-title").textContent = t.chatTitle;
  document.getElementById("t-chat-meta").textContent = t.chatMeta;
  document.getElementById("t-clear-btn").textContent = t.clearBtn;
  document.getElementById("chat-input").placeholder = t.placeholder;
  document.getElementById("btn-send").textContent = t.sendBtn;
  document.getElementById("t-comp-hint").textContent = t.compHint;
  document.getElementById("t-comp-fd").textContent = t.compFd;
  document.getElementById("t-modal-title").textContent = t.modalTitle;
  document.getElementById("t-modal-warn").innerHTML = t.modalWarn;
  document.getElementById("t-lbl-name").textContent = t.lblName;
  document.getElementById("fd-name").placeholder = t.phName;
  document.getElementById("t-lbl-room").textContent = t.lblRoom;
  document.getElementById("fd-room").placeholder = t.phRoom;
  document.getElementById("t-lbl-contact").textContent = t.lblContact;
  document.getElementById("t-lbl-cat").textContent = t.lblCat;
  document.getElementById("t-lbl-note").textContent = t.lblNote;
  document.getElementById("fd-note").placeholder = t.phNote;
  document.getElementById("t-btn-cancel").textContent = t.btnCancel;
  document.getElementById("t-btn-submit").textContent = t.btnSubmit;
  document.getElementById("t-drawer-title").textContent = t.drawerTitle;

  renderSidebar();
  populateSelects();
  if (chatHistory.length === 0) {
    renderWelcome();
  }
}

function renderSidebar() {
  const t = I18N[currentLang];
  const quickEl = document.getElementById("quick-list");
  quickEl.innerHTML = kbData.quick_prompts.map((p, idx) => {
    const label = currentLang === "en" ? p.label_en : p.label_zh;
    const tag = t.groupLabels[p.group] || p.group;
    const cls = p.group === "privacy" ? "is-privacy" : (p.group === "service" ? "is-service" : "");
    return `<button class="quick-btn ${cls}" onclick="askQuick(${idx})">
      <span>${escHtml(label)}</span>
      <span class="quick-tag">${escHtml(tag)}</span>
    </button>`;
  }).join("");

  const tlEl = document.getElementById("timeline-list");
  tlEl.innerHTML = kbData.timeline.map((item, idx) => {
    const title = currentLang === "en" ? item.title_en : item.title_zh;
    const desc = currentLang === "en" ? item.desc_en : item.desc_zh;
    const cite = currentLang === "en" ? item.citation_en : item.citation_zh;
    return `<div class="tl-item" onclick="askTimeline(${idx})">
      <div class="tl-top">
        <span class="tl-year">${escHtml(item.year)}</span>
        <span class="tl-title">${escHtml(title)}</span>
      </div>
      <div class="tl-desc">${escHtml(desc)}</div>
      <div class="tl-cite">📚 ${escHtml(cite)}</div>
    </div>`;
  }).join("");
}

function populateSelects() {
  const t = I18N[currentLang];
  const contactSel = document.getElementById("fd-contact");
  const prevContact = contactSel.value;
  contactSel.innerHTML = t.contacts.map(c => `<option value="${escHtml(c)}">${escHtml(c)}</option>`).join("");
  if (prevContact && t.contacts.includes(prevContact)) contactSel.value = prevContact;

  const catSel = document.getElementById("fd-category");
  const prevCat = catSel.value;
  catSel.innerHTML = kbData.categories.map(c => {
    const lbl = currentLang === "en" ? c.en : c.zh;
    return `<option value="${escHtml(c.id)}">${escHtml(lbl)}</option>`;
  }).join("");
  if (prevCat) catSel.value = prevCat;
}

function renderWelcome() {
  const box = document.getElementById("messages");
  box.innerHTML = "";
  appendMessage("assistant", { reply: I18N[currentLang].welcome, lang: currentLang });
}

function resetChat() {
  chatHistory = [];
  renderWelcome();
}

function appendMessage(role, data, userQuery = "") {
  const box = document.getElementById("messages");
  const row = document.createElement("div");
  row.className = `msg-row ${role}` + (data.privacy_blocked ? " is-blocked" : "");

  const bubble = document.createElement("div");
  bubble.className = "bubble";

  if (role === "user") {
    bubble.textContent = data.reply;
  } else {
    const msgLang = data.lang || currentLang;
    const t = I18N[msgLang] || I18N[currentLang];
    bubble.innerHTML = renderMarkdownLite(data.reply || "");

    const meta = document.createElement("div");
    meta.className = "meta-row";

    if (Array.isArray(data.citations) && data.citations.length > 0) {
      data.citations.forEach(cite => {
        const chip = document.createElement("div");
        chip.className = "cite-chip";
        chip.innerHTML = `<span class="cite-label">${t.citeLabel}</span><span>${escHtml(cite)}</span>`;
        meta.appendChild(chip);
      });
    }

    if (Array.isArray(data.cards) && data.cards.length > 0) {
      const hasSample = data.cards.some(c => c.sample_policy);
      if (hasSample) {
        const tag = document.createElement("span");
        tag.className = "kb-chip";
        tag.textContent = t.sampleTag;
        meta.appendChild(tag);
      }
    }
    if (meta.childElementCount > 0) bubble.appendChild(meta);

    if (data.suggest_front_desk) {
      const esc = document.createElement("div");
      esc.className = "escalate-card";
      const safeNote = data.privacy_blocked ? "" : userQuery;
      const cat = data.suggested_category || "入住协助";
      esc.innerHTML = `
        <div class="escalate-info">
          <strong>${t.escTitle}</strong>
          <span>${t.escDesc}</span>
        </div>
        <button class="btn-escalate-inline" type="button">${t.escBtn}</button>
      `;
      esc.querySelector("button").onclick = () => openFrontDeskModal(cat, safeNote);
      bubble.appendChild(esc);
    }
  }

  row.appendChild(bubble);
  box.appendChild(row);
  box.scrollTop = box.scrollHeight;
  return row;
}

function askQuick(idx) {
  const item = kbData.quick_prompts[idx];
  if (!item) return;
  const q = currentLang === "en" ? item.q_en : item.q_zh;
  sendText(q);
}

function askTimeline(idx) {
  const item = kbData.timeline[idx];
  if (!item) return;
  const q = currentLang === "en" ? item.prompt_en : item.prompt_zh;
  sendText(q);
}

function handleKey(e) {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendChat();
  }
}

function sendChat() {
  const input = document.getElementById("chat-input");
  const text = input.value.trim();
  if (!text) return;
  input.value = "";
  sendText(text);
}

async function sendText(text) {
  const btn = document.getElementById("btn-send");
  btn.disabled = true;

  // Mask obvious ID/passport numbers in UI bubble if user enters them
  const safeUserPreview = text
    .replace(/(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)/g, "[已拦截证件信息]")
    .replace(/\b(?:[EGDSP]\d{8}|E[A-Z]\d{7})\b/g, "[REDACTED_ID_INFO]");
  appendMessage("user", { reply: safeUserPreview });

  const thinkingRow = appendMessage("assistant", { reply: I18N[currentLang].thinking, lang: currentLang });

  try {
    const resp = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: text,
        lang: currentLang,
        history: chatHistory.slice(-4),
      }),
    });
    const data = await resp.json();
    thinkingRow.remove();
    appendMessage("assistant", data, text);
    if (!data.privacy_blocked) {
      chatHistory.push({ role: "user", content: text });
      chatHistory.push({ role: "assistant", content: data.reply || "" });
    }
  } catch (err) {
    thinkingRow.remove();
    appendMessage("assistant", {
      reply: currentLang === "en"
        ? "Sorry, there was a brief connection issue. Please try again or click Transfer to Front Desk."
        : "抱歉，网络开小差了，请稍后重试或点击右上角「一键转前台」。",
      lang: currentLang,
      suggest_front_desk: true,
    });
  } finally {
    btn.disabled = false;
    document.getElementById("chat-input").focus();
  }
}

function openFrontDeskModal(prefillCat = "", prefillNote = "") {
  const alertEl = document.getElementById("fd-alert");
  alertEl.className = "alert-box";
  alertEl.innerHTML = "";
  if (prefillCat) document.getElementById("fd-category").value = prefillCat;
  if (prefillNote) document.getElementById("fd-note").value = prefillNote;
  document.getElementById("fd-modal").classList.add("open");
}

function closeFrontDeskModal() {
  document.getElementById("fd-modal").classList.remove("open");
}

async function submitFrontDesk(e) {
  e.preventDefault();
  const alertEl = document.getElementById("fd-alert");
  alertEl.className = "alert-box";
  const payload = {
    guest_name: document.getElementById("fd-name").value.trim(),
    room_no: document.getElementById("fd-room").value.trim(),
    contact_pref: document.getElementById("fd-contact").value,
    category: document.getElementById("fd-category").value,
    note: document.getElementById("fd-note").value.trim(),
    lang: currentLang,
  };
  try {
    const resp = await fetch("/api/tickets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok || !data.ok) {
      alertEl.className = "alert-box error";
      alertEl.textContent = data.message || "Submission blocked.";
      return;
    }
    const tk = data.ticket;
    alertEl.className = "alert-box success";
    alertEl.innerHTML = I18N[currentLang].ticketCreated(tk.ticket_no);
    document.getElementById("fd-note").value = "";
    await refreshQueue();
  } catch (err) {
    alertEl.className = "alert-box error";
    alertEl.textContent = currentLang === "en" ? "Network error, please retry." : "网络异常，请重试。";
  }
}

async function refreshQueue() {
  try {
    const resp = await fetch("/api/tickets");
    const data = await resp.json();
    const tickets = data.tickets || [];
    const openCount = tickets.filter(t => t.status === "open").length;
    document.getElementById("queue-badge").textContent = String(openCount);

    const listEl = document.getElementById("queue-list");
    const t = I18N[currentLang];
    if (tickets.length === 0) {
      listEl.innerHTML = `<div class="empty-state">${escHtml(t.emptyQueue)}</div>`;
      return;
    }
    listEl.innerHTML = tickets.map(tk => {
      const isDone = tk.status === "done";
      const statusText = isDone ? t.statusDone : t.statusOpen;
      const btnText = isDone ? t.markOpen : t.markDone;
      const nextStatus = isDone ? "open" : "done";
      const who = [tk.guest_name, tk.room_no ? (`#${tk.room_no}`) : ""].filter(Boolean).join(" · ") || (currentLang === "en" ? "Guest" : "住客");
      return `<div class="ticket-card ${isDone ? "done" : ""}">
        <div class="tk-top">
          <span class="tk-id">${escHtml(tk.ticket_no)}</span>
          <span class="tk-status ${tk.status}">${escHtml(statusText)}</span>
        </div>
        <div class="tk-meta">${escHtml(tk.category)} · ${escHtml(who)} · ${escHtml(tk.contact_pref)}</div>
        <div class="tk-note">${escHtml(tk.note)}</div>
        <div class="tk-foot">
          <span>${escHtml(tk.created_at)}</span>
          <button class="btn-toggle-status" onclick="toggleTicket('${escHtml(tk.ticket_no)}','${nextStatus}')">${escHtml(btnText)}</button>
        </div>
      </div>`;
    }).join("");
  } catch (_) {}
}

async function toggleTicket(ticketNo, nextStatus) {
  await fetch(`/api/tickets/${encodeURIComponent(ticketNo)}/status`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: nextStatus }),
  });
  await refreshQueue();
}

function openQueue() {
  refreshQueue();
  document.getElementById("queue-drawer").classList.add("open");
}

function closeQueue() {
  document.getElementById("queue-drawer").classList.remove("open");
}

async function initApp() {
  try {
    const resp = await fetch("/api/kb");
    kbData = await resp.json();
  } catch (_) {}
  setLang("zh");
  refreshQueue();
}

initApp();
</script>
</body>
</html>
"""


def make_handler(store: TicketStore, default_use_llm: bool = True) -> type[BaseHTTPRequestHandler]:
    """Build request handler bound to a specific TicketStore instance."""

    class ConciergeHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            if os.environ.get("QUIET_HTTP") != "1":
                super().log_message(format, *args)

        def _send_json(self, status: int, data: dict[str, Any]) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_html(self, html: str) -> None:
            raw = html.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any] | None:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return None
            if length <= 0 or length > 65536:
                return {}
            body = self.rfile.read(length)
            try:
                parsed = json.loads(body.decode("utf-8"))
                return parsed if isinstance(parsed, dict) else None
            except Exception:
                return None

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                self._send_html(HTML_PAGE)
                return
            if path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "service": "bagong-house-concierge",
                        "kb_items": len(kb.KB_ITEMS),
                        "privacy_red_line": "never_collect_guest_id",
                    },
                )
                return
            if path == "/api/kb":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "quick_prompts": QUICK_PROMPTS,
                        "timeline": kb.HISTORY_TIMELINE,
                        "categories": TICKET_CATEGORIES,
                        "items": [
                            {
                                "id": item["id"],
                                "category": item["category"],
                                "title_zh": item["title_zh"],
                                "title_en": item["title_en"],
                                "sample_policy": item["sample_policy"],
                                "citations_zh": item["citations_zh"],
                                "citations_en": item["citations_en"],
                            }
                            for item in kb.KB_ITEMS
                        ],
                    },
                )
                return
            if path == "/api/tickets":
                tickets = store.list_tickets()
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "open_count": sum(1 for t in tickets if t["status"] == "open"),
                        "tickets": tickets,
                    },
                )
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "not_found"})

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            body = self._read_json()
            if body is None:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "invalid_json"})
                return

            if path == "/api/chat":
                query = str(body.get("message") or "").strip()
                if not query:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "empty_message"})
                    return
                lang_hint = "en" if body.get("lang") == "en" else "zh"
                use_llm = bool(body.get("use_llm", default_use_llm))
                history = body.get("history") if isinstance(body.get("history"), list) else None
                result = kb.answer_question(
                    query,
                    lang_hint=lang_hint,
                    use_llm=use_llm,
                    chat_history=history,
                )
                self._send_json(HTTPStatus.OK, result)
                return

            if path == "/api/tickets":
                lang = "en" if body.get("lang") == "en" else "zh"
                res = store.create_ticket(body, lang=lang)
                status = HTTPStatus.CREATED if res.get("ok") else HTTPStatus.BAD_REQUEST
                self._send_json(status, res)
                return

            if path.startswith("/api/tickets/") and path.endswith("/status"):
                parts = path.strip("/").split("/")
                if len(parts) == 4 and parts[0] == "api" and parts[1] == "tickets" and parts[3] == "status":
                    ticket_no = parts[2]
                    new_status = str(body.get("status") or "done")
                    updated = store.update_status(ticket_no, new_status)
                    if not updated:
                        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "ticket_not_found"})
                        return
                    self._send_json(HTTPStatus.OK, {"ok": True, "ticket": updated})
                    return

            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "not_found"})

    return ConciergeHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = DEFAULT_PORT,
    db_path: Path = DEFAULT_DB_PATH,
    default_use_llm: bool = True,
) -> ThreadingHTTPServer:
    store = TicketStore(db_path)
    handler_cls = make_handler(store, default_use_llm=default_use_llm)
    ThreadingHTTPServer.allow_reuse_address = True
    return ThreadingHTTPServer((host, port), handler_cls)


def main() -> None:
    parser = argparse.ArgumentParser(description="Bagong House Bilingual Guest Concierge Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH))
    parser.add_argument("--offline", action="store_true", help="Disable live LLM calls (deterministic mode)")
    args = parser.parse_args()

    server = create_server(args.host, args.port, Path(args.db), default_use_llm=not args.offline)
    print(f"Bagong House Concierge running at http://{args.host}:{args.port} (DB: {args.db})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
