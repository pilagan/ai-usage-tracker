# ---------------------------------------------------------------------------
# Detection rules
# ---------------------------------------------------------------------------
# Each tool is checked in order; the first match wins.
# Rules:
#   process_names   – list of exe names (case-insensitive) that must match
#   title_keywords  – list of strings that must appear in the window title
#                     (case-insensitive, ANY keyword triggers a match)
#   title_required  – if True, title_keywords must match; if False, process
#                     name alone is enough to match
# ---------------------------------------------------------------------------

TOOLS = [
    {
        "name": "Claude Code",
        "process_names": ["windowsterminal.exe", "powershell.exe", "pwsh.exe", "cmd.exe", "wt.exe"],
        "title_keywords": ["claude"],
        "title_required": True,
    },
    {
        "name": "VS Code",
        "process_names": ["code.exe"],
        "title_keywords": [],
        "title_required": False,
    },
    {
        "name": "Browser AI",
        "process_names": ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"],
        "title_keywords": [
            "claude.ai", "chatgpt", "chat.openai", "gemini", "copilot",
            "perplexity", "phind", "you.com", "mistral", "poe.com",
        ],
        "title_required": True,
    },
    {
        "name": "Terminal",
        "process_names": ["windowsterminal.exe", "powershell.exe", "pwsh.exe", "cmd.exe", "wt.exe"],
        "title_keywords": [],
        "title_required": False,
    },
]

# How often (in seconds) to sample the active window
POLL_INTERVAL = 5

# Stop logging if no keyboard/mouse input for this many seconds (5 minutes)
IDLE_THRESHOLD = 300

# Flask dashboard settings
DASHBOARD_HOST = "127.0.0.1"
DASHBOARD_PORT = 5000
