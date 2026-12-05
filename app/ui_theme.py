"""Premium AI study workspace design system (pure UI/CSS, zero business logic)."""

from __future__ import annotations

import html
import streamlit as st

LOGO_SVG = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="white" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M12 2L2 7l10 5 10-5-10-5z"/>'
    '<path d="M2 17l10 5 10-5"/>'
    '<path d="M2 12l10 5 10-5"/>'
    '</svg>'
)

HEADER_GRAPH_SVG = (
    '<svg width="160" height="110" viewBox="0 0 160 110" fill="none" '
    'xmlns="http://www.w3.org/2000/svg" style="opacity:0.75;">'
    '<circle cx="30" cy="55" r="5" fill="#6366F1"/>'
    '<circle cx="80" cy="24" r="5" fill="#8B5CF6"/>'
    '<circle cx="80" cy="86" r="5" fill="#38BDF8"/>'
    '<circle cx="132" cy="55" r="6" fill="#38BDF8"/>'
    '<path d="M35 52 L75 27 M35 58 L75 83 M85 27 L126 52 M85 83 L126 58 M80 29 L80 81" '
    'stroke="rgba(148,163,184,0.32)" stroke-width="1.4" stroke-dasharray="3 3"/>'
    '<circle cx="132" cy="55" r="14" stroke="rgba(56,189,248,0.22)" stroke-width="1"/>'
    '</svg>'
)

UPLOAD_ILLUSTRATION_SVG = (
    '<svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="#818CF8" '
    'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
    '<polyline points="17 8 12 3 7 8"/>'
    '<line x1="12" y1="3" x2="12" y2="15"/>'
    '</svg>'
)


def inject_theme_css() -> None:
    """Inject the custom CSS-variable design system."""
    st.markdown(
        """
        <style>
        :root {
            --bg-app: #090B10;
            --bg-sidebar: #0B0E14;
            --bg-surface: #10141D;
            --bg-surface-elevated: #161B26;
            --border-subtle: rgba(226, 232, 240, 0.075);
            --border-strong: rgba(226, 232, 240, 0.14);
            --border-accent: rgba(129, 140, 248, 0.42);
            --accent-indigo: #7C7FF2;
            --accent-purple: #A78BFA;
            --accent-blue: #67D5D0;
            --text-primary: #F4F5FA;
            --text-secondary: #A0A8B8;
            --text-muted: #737D90;
            --radius-md: 12px;
            --radius-lg: 18px;
            --shadow-soft: 0 18px 52px rgba(0, 0, 0, 0.26);
        }

        html, body, [class*="css"] {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            color: var(--text-primary);
        }

        code, pre {
            font-family: Consolas, 'Cascadia Code', monospace;
        }

        /* Hide default Streamlit clutter while keeping sidebar toggle */
        #MainMenu, footer { visibility: hidden; }
        header[data-testid="stHeader"] {
            background: transparent;
            border-bottom: none;
        }

        .stApp {
            background-color: var(--bg-app);
            background-image:
                radial-gradient(ellipse 58% 34% at 14% 0%, rgba(124, 127, 242, 0.10), transparent),
                radial-gradient(ellipse 48% 30% at 94% 4%, rgba(103, 213, 208, 0.055), transparent);
        }

        .block-container {
            max-width: 1240px;
            padding-top: 1.35rem;
            padding-bottom: 3rem;
        }

        /* Sidebar */
        section[data-testid="stSidebar"] {
            background-color: var(--bg-sidebar);
            border-right: 1px solid var(--border-subtle);
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.25rem;
        }

        .sb-brand {
            display: flex;
            align-items: center;
            gap: 0.7rem;
            padding-bottom: 0.9rem;
            border-bottom: 1px solid var(--border-subtle);
            margin-bottom: 1rem;
        }
        .sb-logo {
            width: 34px;
            height: 34px;
            border-radius: 9px;
            background: linear-gradient(135deg, var(--accent-indigo), var(--accent-purple));
            display: flex;
            align-items: center;
            justify-content: center;
            box-shadow: 0 2px 10px rgba(99, 102, 241, 0.35);
            flex-shrink: 0;
        }
        .sb-title {
            font-size: 0.98rem;
            font-weight: 600;
            color: var(--text-primary);
            letter-spacing: -0.01em;
        }
        .sb-sub {
            font-size: 0.72rem;
            color: var(--text-muted);
        }

        .sb-profile {
            display: flex;
            align-items: center;
            gap: 0.65rem;
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 0.6rem 0.75rem;
            margin-bottom: 0.75rem;
        }
        .sb-avatar {
            width: 30px;
            height: 30px;
            border-radius: 50%;
            background: rgba(99, 102, 241, 0.18);
            border: 1px solid var(--border-accent);
            color: #C7D2FE;
            font-size: 0.75rem;
            font-weight: 600;
            display: flex;
            align-items: center;
            justify-content: center;
            text-transform: uppercase;
            flex-shrink: 0;
        }
        .sb-profile-name {
            font-size: 0.84rem;
            font-weight: 600;
            color: var(--text-primary);
        }
        .sb-profile-role {
            font-size: 0.71rem;
            color: var(--text-muted);
        }

        .sb-status {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 0.65rem 0.8rem;
            margin: 0.6rem 0 0.85rem 0;
        }
        .sb-status-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            font-size: 0.77rem;
            color: var(--text-secondary);
            padding: 0.2rem 0;
        }
        .dot-live, .dot-mock {
            display: inline-block;
            width: 7px;
            height: 7px;
            border-radius: 50%;
            margin-right: 6px;
        }
        .dot-live { background: #22C55E; }
        .dot-mock { background: #F59E0B; }

        .sb-stats-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 0.5rem;
            margin-top: 0.4rem;
        }
        .sb-stat-tile {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 0.55rem 0.7rem;
        }
        .sb-stat-label {
            font-size: 0.69rem;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }
        .sb-stat-val {
            font-size: 1.05rem;
            font-weight: 600;
            color: var(--text-primary);
            margin-top: 0.1rem;
        }
        .sb-cost-tile {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 0.55rem 0.75rem;
            margin-top: 0.5rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        /* Architectural Header (Linear/Notion style) */
        .app-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1.5rem;
            position: relative;
            overflow: hidden;
            background:
                radial-gradient(ellipse at 82% 10%, rgba(124, 127, 242, 0.12), transparent 40%),
                linear-gradient(118deg, #121722 0%, #10141D 58%, #111923 100%);
            border: 1px solid rgba(226, 232, 240, 0.10);
            border-radius: var(--radius-lg);
            padding: 1.75rem 2rem;
            margin-bottom: 1.15rem;
            box-shadow: var(--shadow-soft);
        }
        .app-header::after {
            content: "";
            position: absolute;
            inset: auto -6% -92% 52%;
            height: 190px;
            border: 1px solid rgba(167, 139, 250, 0.12);
            border-radius: 50%;
            box-shadow: 0 0 0 24px rgba(167, 139, 250, 0.025), 0 0 0 48px rgba(103, 213, 208, 0.02);
            pointer-events: none;
        }
        .app-eyebrow {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            font-size: 0.71rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #A5B4FC;
            background: rgba(124, 127, 242, 0.10);
            border: 1px solid rgba(124, 127, 242, 0.22);
            border-radius: 999px;
            padding: 0.28rem 0.72rem;
            margin-bottom: 0.72rem;
        }
        .eyebrow-spark { color: #B7A8FF; font-size: 0.92rem; }
        .hero-agent {
            position: relative;
            z-index: 1;
            width: 210px;
            flex: 0 0 210px;
            display: flex;
            flex-direction: column;
            align-items: center;
            gap: 0.55rem;
        }
        .hero-agent svg { max-width: 100%; height: auto; }
        .hero-agent-caption {
            display: flex;
            align-items: center;
            gap: 0.55rem;
            width: 100%;
            padding: 0.62rem 0.75rem;
            border: 1px solid var(--border-subtle);
            border-radius: 11px;
            background: rgba(9, 11, 16, 0.48);
        }
        .hero-agent-caption strong {
            display: block;
            color: #DDE1EC;
            font-size: 0.65rem;
            letter-spacing: 0.08em;
        }
        .hero-agent-caption small { color: var(--text-muted); font-size: 0.69rem; }
        .hero-agent-dot {
            width: 8px;
            height: 8px;
            flex: 0 0 8px;
            border-radius: 50%;
            background: #67D5A5;
            box-shadow: 0 0 12px rgba(103, 213, 165, 0.55);
        }
        .app-title {
            margin: 0;
            font-size: clamp(1.8rem, 3vw, 2.45rem);
            font-weight: 700;
            letter-spacing: -0.045em;
            color: var(--text-primary);
            line-height: 1.08;
        }
        .app-subtitle {
            margin: 0.6rem 0 0 0;
            font-size: 0.92rem;
            color: var(--text-secondary);
            max-width: 590px;
            line-height: 1.5;
        }

        /* Compact segmented workspace navigation */
        div[data-testid="stRadio"].stRadio {
            width: 100% !important;
            max-width: none !important;
            margin-bottom: 1.2rem;
        }
        div[data-testid="stElementContainer"].st-key-active_page {
            width: 100% !important;
            max-width: 100% !important;
        }
        div[data-testid="stRadio"] > label { display: none; }
        div[data-testid="stRadioGroup"] {
            display: flex !important;
            width: 100% !important;
            max-width: none !important;
            box-sizing: border-box;
            gap: 0.4rem;
            padding: 0.38rem;
            background: rgba(16, 20, 29, 0.88);
            border: 1px solid var(--border-subtle);
            border-radius: 14px;
            box-shadow: 0 8px 26px rgba(0, 0, 0, 0.14);
        }
        div[data-testid="stRadioGroup"] > div[data-rac] {
            display: flex;
            flex: 1 1 0;
            min-width: 0;
        }
        label[data-testid="stRadioOption"] {
            display: flex;
            min-width: 0;
            width: 100%;
            min-height: 46px;
            align-items: center;
            justify-content: center;
            padding: 0.55rem 0.8rem;
            margin: 0;
            border: 1px solid transparent;
            border-radius: 10px;
            color: var(--text-secondary);
            font-size: 0.9rem;
            font-weight: 550;
            white-space: nowrap;
            transition: background 0.16s ease, color 0.16s ease, border-color 0.16s ease;
        }
        label[data-testid="stRadioOption"]:hover {
            background: rgba(255, 255, 255, 0.045);
            color: var(--text-primary);
        }
        div[data-testid="stRadioGroup"] > div[data-selected="true"] > label[data-testid="stRadioOption"] {
            background: linear-gradient(135deg, rgba(124, 127, 242, 0.19), rgba(124, 127, 242, 0.08));
            border-color: rgba(167, 139, 250, 0.22);
            color: #F4F2FF;
            box-shadow: 0 3px 12px rgba(0, 0, 0, 0.18);
        }
        label[data-testid="stRadioOption"] > div > div:first-child {
            display: none !important;
        }

        /* Surfaces & Cards */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle) !important;
            border-radius: var(--radius-lg) !important;
            padding: 0.35rem;
        }

        /* Section headers */
        .sec-head {
            margin: 0 0 0.85rem 0;
        }
        .sec-head h3 {
            margin: 0;
            font-size: 1.15rem;
            font-weight: 600;
            letter-spacing: -0.015em;
            color: var(--text-primary);
        }
        .sec-head p {
            margin: 0.22rem 0 0 0;
            font-size: 0.84rem;
            color: var(--text-secondary);
        }

        /* Upload dropzone & workspace */
        .upload-hero {
            text-align: center;
            padding: 1.1rem 1rem 0.6rem 1rem;
        }
        .upload-badges {
            display: flex;
            justify-content: center;
            gap: 0.45rem;
            margin-top: 0.55rem;
            flex-wrap: wrap;
        }
        .fmt-badge {
            font-size: 0.72rem;
            font-weight: 600;
            color: var(--text-secondary);
            background: var(--bg-surface-elevated);
            border: 1px solid var(--border-subtle);
            border-radius: 6px;
            padding: 0.15rem 0.5rem;
        }
        section[data-testid="stFileUploaderDropzone"] {
            background: rgba(10, 12, 16, 0.55);
            border: 1.5px dashed rgba(99, 102, 241, 0.38);
            border-radius: 12px;
            padding: 1.1rem;
            transition: border-color 0.2s ease, background 0.2s ease;
        }
        section[data-testid="stFileUploaderDropzone"]:hover {
            border-color: var(--accent-blue);
            background: rgba(23, 28, 40, 0.75);
        }

        .pipeline-step {
            display: flex;
            align-items: flex-start;
            gap: 0.65rem;
            padding: 0.55rem 0;
            border-bottom: 1px solid var(--border-subtle);
        }
        .pipeline-step:last-child { border-bottom: none; }
        .step-num {
            width: 22px;
            height: 22px;
            border-radius: 6px;
            background: rgba(99, 102, 241, 0.16);
            border: 1px solid rgba(99, 102, 241, 0.3);
            color: #A5B4FC;
            font-size: 0.72rem;
            font-weight: 600;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
            margin-top: 1px;
        }

        /* Metric tiles */
        div[data-testid="stMetric"] {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-md);
            padding: 0.85rem 1rem;
        }
        div[data-testid="stMetricLabel"] {
            color: var(--text-muted) !important;
            font-size: 0.76rem !important;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }
        div[data-testid="stMetricValue"] {
            color: var(--text-primary) !important;
            font-size: 1.45rem !important;
            font-weight: 700 !important;
        }

        /* Buttons */
        .stButton > button {
            border-radius: 8px;
            font-weight: 500;
            font-size: 0.86rem;
            border: 1px solid var(--border-strong);
            background: var(--bg-surface-elevated);
            color: var(--text-primary);
            transition: all 0.15s ease;
        }
        .stButton > button:hover {
            border-color: rgba(255, 255, 255, 0.24);
            background: #1E2433;
        }
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, var(--accent-indigo), #4F46E5);
            border: 1px solid rgba(129, 140, 248, 0.4);
            color: #FFFFFF;
        }
        .stButton > button[kind="primary"]:hover {
            background: linear-gradient(135deg, #4F46E5, #4338CA);
            box-shadow: 0 4px 14px rgba(99, 102, 241, 0.32);
        }

        /* Chat messages */
        div[data-testid="stChatMessage"] {
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: var(--radius-lg);
            padding: 0.85rem 1.05rem;
            margin-bottom: 0.6rem;
        }

        /* Pills & chips */
        .pill {
            display: inline-block;
            padding: 0.16rem 0.6rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            margin-right: 0.35rem;
        }
        .pill-easy { background: rgba(34, 197, 94, 0.14); color: #4ADE80; border: 1px solid rgba(74, 222, 128, 0.28); }
        .pill-medium { background: rgba(245, 158, 11, 0.14); color: #FBBF24; border: 1px solid rgba(251, 191, 36, 0.28); }
        .pill-hard { background: rgba(239, 68, 68, 0.14); color: #F87171; border: 1px solid rgba(248, 113, 113, 0.28); }
        .pill-info { background: rgba(56, 189, 248, 0.14); color: #38BDF8; border: 1px solid rgba(56, 189, 248, 0.28); }
        .pill-purple { background: rgba(139, 92, 246, 0.15); color: #C4B5FD; border: 1px solid rgba(196, 181, 253, 0.28); }

        .source-chip {
            display: inline-block;
            background: var(--bg-surface-elevated);
            color: var(--text-secondary);
            border: 1px solid var(--border-subtle);
            border-radius: 6px;
            padding: 0.16rem 0.55rem;
            font-size: 0.74rem;
            font-family: 'JetBrains Mono', monospace;
            margin: 0.2rem 0.3rem 0.1rem 0;
        }

        .plan-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            background: var(--bg-surface-elevated);
            border: 1px solid var(--border-subtle);
            border-left: 3px solid var(--accent-indigo);
            border-radius: 8px;
            padding: 0.6rem 0.9rem;
            margin-bottom: 0.45rem;
        }

        /* Consistent high-contrast controls and responsive layout */
        input, textarea, [data-baseweb="select"] > div {
            background-color: #111621 !important;
            border-color: var(--border-strong) !important;
        }
        input:focus, textarea:focus, [data-baseweb="select"] > div:focus-within {
            border-color: rgba(124, 127, 242, 0.72) !important;
            box-shadow: 0 0 0 1px rgba(124, 127, 242, 0.32) !important;
        }
        .stButton > button { min-height: 2.55rem; }
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #7779E8, #6558D9);
            border-color: rgba(167, 139, 250, 0.38);
        }
        .stButton > button[kind="primary"]:hover {
            background: linear-gradient(135deg, #8587F0, #7568E6);
            box-shadow: 0 5px 18px rgba(104, 93, 223, 0.27);
        }
        div[data-testid="stMetric"] {
            background: linear-gradient(145deg, rgba(19, 24, 35, 0.96), rgba(15, 19, 28, 0.96));
            border-color: var(--border-subtle);
            border-radius: 14px;
            box-shadow: inset 0 1px rgba(255, 255, 255, 0.025);
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: linear-gradient(145deg, rgba(17, 21, 30, 0.96), rgba(15, 19, 28, 0.96));
            box-shadow: 0 8px 26px rgba(0, 0, 0, 0.11);
        }
        div[data-testid="stChatMessage"] {
            background: linear-gradient(145deg, #121722, #10141D);
            border-color: var(--border-subtle);
        }
        div[data-testid="stProgressBar"] > div {
            background: linear-gradient(90deg, #7779E8, #67D5D0);
        }
        button:focus-visible, input:focus-visible, textarea:focus-visible {
            outline: 2px solid rgba(103, 213, 208, 0.72) !important;
            outline-offset: 2px;
        }
        @media (max-width: 700px) {
            .block-container { padding: 1rem 1rem 2rem; }
            .app-header { padding: 1.3rem; }
            .hero-agent { display: none; }
            .app-subtitle { font-size: 0.86rem; }
            label[data-testid="stRadioOption"] {
                flex: 1 1 0;
                min-width: 0;
                justify-content: center;
                padding-left: 0.35rem;
                padding-right: 0.35rem;
                font-size: 0.78rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_section_header(title: str, subtitle: str = "") -> None:
    sub_html = f"<p>{html.escape(subtitle)}</p>" if subtitle else ""
    st.markdown(
        f'<div class="sec-head"><h3>{html.escape(title)}</h3>{sub_html}</div>',
        unsafe_allow_html=True,
    )


def difficulty_badge(diff: str) -> str:
    d = (diff or "medium").lower()
    cls = {"easy": "pill-easy", "medium": "pill-medium", "hard": "pill-hard"}.get(d, "pill-info")
    return f'<span class="pill {cls}">{html.escape(d.upper())}</span>'


def source_chip(source: str, page: int | str) -> str:
    return f'<span class="source-chip">{html.escape(str(source))} · p.{html.escape(str(page))}</span>'
