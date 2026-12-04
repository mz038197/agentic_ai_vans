"""印出神通 Agent Builder 的 MCP OAuth 授權連結（給學生點）。

流程：登入 → 選 Space → 列出該 Space 的 MCP Server → 印出每個 oauth2 Server 的授權連結。
對照 API 文件 v1.2.2：Ch.3 login、Ch.10 列 Space、Ch.17 列 MCP Server、Ch.9 Identity-MCP connect。

連結格式：{MITAC_BASE_URL}/api/v1/identity/mcp/oauth/connect?mcp_id=<id>
全班共用同一條連結。學生要先在同一個瀏覽器登入平台，再開這條連結，否則平台回 401。

設定（環境變數或 .env；與 mitac_minimal_chat.py 共用，缺的會在執行時詢問）：
    MITAC_BASE_URL   例：http://172.16.36.62（不要結尾斜線）
    MITAC_EMAIL      老師的平台登入 Email（要 Admin 以上，Ch.17 規定）
    MITAC_PASSWORD   不設就用隱藏輸入詢問
    MITAC_SPACE_ID   選填；不設就列出可用 Space 讓你選

執行：
    uv run python scripts/mitac_mcp_connect_links.py
    uv run python scripts/mitac_mcp_connect_links.py vans-mcp   # 只印名稱含 vans-mcp 的 Server

token 只放在記憶體，不寫檔。
"""

from __future__ import annotations

import os
import sys

import requests
from dotenv import load_dotenv

from mitac_minimal_chat import ask, login, pick

CONNECT_PATH = "/api/v1/identity/mcp/oauth/connect"


def list_mcp_servers(base: str, headers: dict, space_id: int) -> list[dict]:
    """Ch.17：GET /api/v1/spaces/{space_id}/mcp_servers。文件回傳裸陣列；新版若包一層也接受。"""
    resp = requests.get(f"{base}/api/v1/spaces/{space_id}/mcp_servers", headers=headers, timeout=30)
    if resp.status_code == 403:
        sys.exit("沒有權限列出 MCP Server：需要 Admin 以上角色，且對這個 Space 有群組授權。")
    resp.raise_for_status()
    data = resp.json()
    if isinstance(data, dict):
        data = data.get("mcp_servers") or data.get("data") or []
    return data


def main() -> None:
    load_dotenv()
    base = ask("MITAC_BASE_URL", "Base URL（例 http://172.16.36.62）：").rstrip("/")
    email = ask("MITAC_EMAIL", "Email：")
    password = ask("MITAC_PASSWORD", "密碼：", secret=True)
    name_filter = sys.argv[1].lower() if len(sys.argv) > 1 else ""

    token, _user_id = login(base, email, password)
    headers = {"Authorization": f"Bearer {token}"}

    space_id = os.getenv("MITAC_SPACE_ID")
    if not space_id:
        spaces = requests.get(f"{base}/api/v1/spaces", headers=headers, timeout=30)
        spaces.raise_for_status()
        space_id = pick(spaces.json().get("spaces", []), "Space")
    space_id = int(space_id)

    servers = list_mcp_servers(base, headers, space_id)
    if name_filter:
        servers = [s for s in servers if name_filter in str(s.get("mcp_name", "")).lower()]
    if not servers:
        sys.exit(f"Space {space_id} 裡找不到 MCP Server" + (f"（名稱含 {name_filter!r}）" if name_filter else "") + "。")

    print(f"\nSpace {space_id} 的 MCP Server：")
    oauth_servers = []
    for s in servers:
        auth = s.get("auth_type", "?")
        print(f"  [{s['id']}] {s.get('mcp_name')}  auth={auth}  {s.get('url')}")
        if auth == "oauth2":
            oauth_servers.append(s)

    if not oauth_servers:
        print("\n沒有 auth=oauth2 的 Server，不需要授權連結。")
        return

    print("\n授權連結（全班共用；學生先登入平台，再在同一個瀏覽器開）：")
    for s in oauth_servers:
        print(f"  {s.get('mcp_name')}: {base}{CONNECT_PATH}?mcp_id={s['id']}")


if __name__ == "__main__":
    main()
