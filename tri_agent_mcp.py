#!/usr/bin/env python3
"""
Tri-Agent Local MCP Server (WorkBuddy + SCNet + Qoder)
------------------------------------------------------
Zero-dependency Python 3.9+ stdio MCP server exposing headless CLI entrypoints
for WorkBuddy, SCNet (计算服务/sclaw), and Qoder (qoderclicn).

SCNet 交互修复项：
1. 子进程环境强制剥离 NODE_OPTIONS / ELECTRON_RUN_AS_NODE 等干扰变量，防止 Electron 报
   "Node.js environment variables are disabled"。
2. 深度扫描 /Applications/计算服务.app 与 ~/.sclaw 探测真实 CLI 入口（支持 SCNET_CLI_PATH 覆盖）。
3. 新增高层工具 scnet_chat：默认走 `chat.prompt --confirm-network --confirm-write`，
   并附带唯一投递追踪标记（delivery_token），防止因非 JSON 返回误判而重复投递。
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import uuid
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_WORKBUDDY_CLI_DIR = (
    "/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/cli/bin"
)
SESSIONS_STATE_FILE = os.path.expanduser("~/.workbuddy/gemini_bridge_sessions.json")

EXTRA_PATH_DIRS = [
    "/opt/homebrew/bin",
    "/usr/local/bin",
    os.path.expanduser("~/.local/bin"),
    os.path.expanduser("~/.npm-global/bin"),
    os.path.expanduser("~/bin"),
]


def _node_bin_dirs() -> List[str]:
    """Collect Node bin dirs even when the MCP parent process PATH lacks node."""
    dirs: List[str] = []
    current = shutil.which("node")
    if current:
        dirs.append(os.path.dirname(current))
    versions_root = os.path.expanduser("~/.workbuddy/binaries/node/versions")
    if os.path.isdir(versions_root):
        for name in sorted(os.listdir(versions_root), reverse=True):
            candidate = os.path.join(versions_root, name, "bin")
            if os.path.isfile(os.path.join(candidate, "node")) and candidate not in dirs:
                dirs.append(candidate)
    return dirs


# _clean_env() inserts each dir at the PATH head in order; append node dirs last
# (reversed) so they end up first, with the newest version winning.
EXTRA_PATH_DIRS = EXTRA_PATH_DIRS + list(reversed(_node_bin_dirs()))

ELECTRON_POLLUTING_VARS = (
    "NODE_OPTIONS",
    "ELECTRON_RUN_AS_NODE",
    "ELECTRON_NO_ATTACH_CONSOLE",
    "ELECTRON_FORCE_IS_PACKAGED",
)

# lite-wb 的 setProxy() 遇到代理变量会抛 TypeError 导致 fetch config failed
PROXY_POLLUTING_VARS = (
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
    "http_proxy", "https_proxy", "all_proxy", "no_proxy",
)


def _clean_env(
    extra: Optional[Dict[str, str]] = None,
    strip_electron_vars: bool = True,
) -> Dict[str, str]:
    env = os.environ.copy()
    if strip_electron_vars:
        for var in (*ELECTRON_POLLUTING_VARS, *PROXY_POLLUTING_VARS):
            env.pop(var, None)
    cur_path = env.get("PATH", "")
    parts = [p for p in cur_path.split(":") if p]
    for d in EXTRA_PATH_DIRS:
        if os.path.isdir(d) and d not in parts:
            parts.insert(0, d)
    env["PATH"] = ":".join(parts)
    if extra:
        env.update(extra)
    return env


def _scan_executables(root_dir: str, max_depth: int = 4) -> List[str]:
    hits: List[str] = []
    if not os.path.isdir(root_dir):
        return hits
    root_depth = root_dir.rstrip(os.sep).count(os.sep)
    for current_root, dirs, files in os.walk(root_dir):
        cur_depth = current_root.rstrip(os.sep).count(os.sep) - root_depth
        if cur_depth >= max_depth:
            dirs[:] = []
        # Skip heavy irrelevant subtrees
        dirs[:] = [
            d for d in dirs
            if d not in ("node_modules", "Frameworks", "PlugIns", "_CodeSignature", "locales")
        ]
        for fn in sorted(files):
            full = os.path.join(current_root, fn)
            low = fn.lower()
            if any(k in low for k in ("sclaw", "scnet", "cli", "invoke", "计算服务")):
                if os.path.isfile(full) and os.access(full, os.X_OK):
                    hits.append(full)
    return hits


def find_workbuddy_cli() -> str:
    env_path = os.environ.get("WORKBUDDY_CLI_PATH", "").strip()
    if env_path and os.path.isfile(env_path) and os.access(env_path, os.X_OK):
        return env_path

    # 优先完整版 codebuddy（带 TUI、认证态与 WorkBuddy 共用），
    # app 内置的 lite-wb 是 headless 包，代理环境下 setProxy 会崩溃。
    full_cli = os.path.expanduser("~/.workbuddy/binaries/node/workspace/bin/codebuddy")
    if os.path.isfile(full_cli) and os.access(full_cli, os.X_OK):
        return full_cli

    candidate = os.path.join(DEFAULT_WORKBUDDY_CLI_DIR, "codebuddy")
    if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
        return candidate

    if os.path.isdir(DEFAULT_WORKBUDDY_CLI_DIR):
        for entry in sorted(os.listdir(DEFAULT_WORKBUDDY_CLI_DIR)):
            full = os.path.join(DEFAULT_WORKBUDDY_CLI_DIR, entry)
            if os.path.isfile(full) and os.access(full, os.X_OK):
                return full

    found = shutil.which("codebuddy", path=_clean_env().get("PATH"))
    if found:
        return found

    raise FileNotFoundError(
        f"未找到 WorkBuddy CLI，请检查 {DEFAULT_WORKBUDDY_CLI_DIR} 或设置 WORKBUDDY_CLI_PATH"
    )


def find_qoder_cli() -> str:
    env_path = os.environ.get("QODER_CLI_PATH", "").strip()
    if env_path and os.path.isfile(env_path) and os.access(env_path, os.X_OK):
        return env_path

    search_path = _clean_env().get("PATH", "")
    for name in ("qoderclicn", "qodercli", "qoder"):
        found = shutil.which(name, path=search_path)
        if found:
            return found

    candidates = [
        "/Applications/Qoder.app/Contents/Resources/app/bin/qoderclicn",
        "/Applications/Qoder.app/Contents/Resources/app/bin/qodercli",
        "/Applications/Qoder.app/Contents/MacOS/Qoder",
        os.path.expanduser("~/.qoder/bin/qoderclicn"),
        os.path.expanduser("~/.qoder/bin/qodercli"),
    ]
    for c in candidates:
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c

    raise FileNotFoundError(
        "未找到 Qoder CLI (qoderclicn / qodercli)，请确认已安装或设置 QODER_CLI_PATH"
    )


def find_scnet_cli() -> str:
    env_path = os.environ.get("SCNET_CLI_PATH", "").strip()
    if env_path and os.path.isfile(env_path) and os.access(env_path, os.X_OK):
        return env_path

    search_path = _clean_env().get("PATH", "")
    for name in ("sclaw", "scnet", "scnet-cli"):
        found = shutil.which(name, path=search_path)
        if found:
            return found

    candidates = [
        "/Applications/计算服务.app/Contents/Resources/cli/index.js",
        "/Applications/计算服务.app/Contents/Resources/app.asar.unpacked/cli/bin/sclaw",
        "/Applications/计算服务.app/Contents/Resources/app.asar.unpacked/cli/bin/scnet",
        "/Applications/计算服务.app/Contents/Resources/app/bin/sclaw",
        
        os.path.expanduser("~/.sclaw/bin/sclaw"),
        os.path.expanduser("~/.sclaw/cli/sclaw"),
    ]
    for c in candidates:
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c

    for scan_dir in (
        "/Applications/计算服务.app/Contents/Resources",
        os.path.expanduser("~/.sclaw"),
    ):
        scanned = _scan_executables(scan_dir, max_depth=4)
        if scanned:
            return scanned[0]

    raise FileNotFoundError(
        "未找到 SCNet CLI (sclaw / 计算服务.app)，请确认路径或设置 SCNET_CLI_PATH"
    )


def load_session_index() -> Dict[str, Dict[str, Any]]:
    try:
        if os.path.isfile(SESSIONS_STATE_FILE):
            with open(SESSIONS_STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
    except Exception:
        pass
    return {}


def save_session_index(index: Dict[str, Dict[str, Any]]) -> None:
    try:
        os.makedirs(os.path.dirname(SESSIONS_STATE_FILE), exist_ok=True)
        with open(SESSIONS_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


class WorkBuddySession:
    def __init__(
        self,
        cli_path: str,
        session_id: Optional[str] = None,
        resume: bool = False,
        cwd: Optional[str] = None,
        add_dirs: Optional[List[str]] = None,
    ) -> None:
        self.cli_path = cli_path
        self.session_id = session_id or ""
        self.resume = resume
        self.cwd = cwd or os.path.expanduser("~")
        self.add_dirs = add_dirs or []
        self.proc: Optional[subprocess.Popen] = None
        self.lock = threading.Lock()
        self.turns = 0

    def _ensure_started(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            return

        cmd = [
            self.cli_path,
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "-y",
        ]
        if self.resume and self.session_id:
            cmd.extend(["--resume", self.session_id])
        elif self.session_id:
            cmd.extend(["--session-id", self.session_id])

        for d in self.add_dirs:
            if d:
                cmd.extend(["--add-dir", d])

        cmd, env = _build_node_cmd(
            self.cli_path,
            cmd[1:],
            "/Applications/WorkBuddy.app/Contents/MacOS/WorkBuddy",
        )
        env["CODEBUDDY_CODE_DISABLE_BACKGROUND_TASKS"] = "1"
        # 仅在确实落到 app 内置 headless 包时才强制 lite-wb 路由
        if "app.asar.unpacked" in self.cli_path:
            env.setdefault("CODEBUDDY_FORCE_LITE_WB_BUNDLE", "1")
        env.setdefault("CODEBUDDY_CONFIG_DIR", os.path.expanduser("~/.workbuddy"))
        env.setdefault("CODEBUDDY_PROJECT_CONFIG_DIR", ".workbuddy")
        env.setdefault("CODEBUDDY_INTERNET_ENVIRONMENT", "internal")
        env.setdefault("CODEBUDDY_COPILOT_INTERNET_ENVIRONMENT", "internal")
        env.setdefault("WORKBUDDY_CONFIG_DIR", os.path.expanduser("~/.workbuddy"))
        env.setdefault("WORKBUDDY_USER_DATA_DIR", os.path.expanduser("~/.workbuddy/app"))
        work_dir = self.cwd if os.path.isdir(self.cwd) else os.path.expanduser("~")
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            cwd=work_dir,
            env=env,
        )

    def send_message(self, message: str) -> Dict[str, Any]:
        with self.lock:
            self._ensure_started()
            assert self.proc is not None
            assert self.proc.stdin is not None
            assert self.proc.stdout is not None

            payload = {
                "type": "user",
                "message": {
                    "role": "user",
                    "content": [{"type": "text", "text": message}],
                },
            }
            self.proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()

            assistant_chunks: List[str] = []
            result_text = ""
            is_error = False
            cost_usd = None

            while True:
                line = self.proc.stdout.readline()
                if not line:
                    rc = self.proc.poll()
                    stderr_tail = ""
                    if self.proc.stderr:
                        try:
                            stderr_tail = self.proc.stderr.read().strip()
                        except Exception:
                            pass
                    if not result_text and not assistant_chunks:
                        raise RuntimeError(
                            f"WorkBuddy CLI 进程意外退出 (code={rc}): {stderr_tail}"
                        )
                    break

                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue

                if event.get("session_id"):
                    self.session_id = str(event["session_id"])

                etype = event.get("type")
                if etype == "assistant":
                    msg = event.get("message") or {}
                    for block in msg.get("content") or []:
                        if isinstance(block, dict) and block.get("type") == "text":
                            txt = block.get("text", "")
                            if txt:
                                assistant_chunks.append(txt)
                elif etype == "result":
                    result_text = event.get("result") or ""
                    is_error = bool(event.get("is_error", False))
                    cost_usd = event.get("total_cost_usd")
                    if event.get("session_id"):
                        self.session_id = str(event["session_id"])
                    break

            self.turns += 1
            reply = result_text.strip() if result_text else "\n".join(assistant_chunks).strip()
            return {
                "session_id": self.session_id,
                "reply": reply,
                "is_error": is_error,
                "turns": self.turns,
                "total_cost_usd": cost_usd,
            }

    def close(self) -> None:
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                try:
                    if self.proc.stdin:
                        self.proc.stdin.close()
                    self.proc.terminate()
                    self.proc.wait(timeout=3)
                except Exception:
                    try:
                        self.proc.kill()
                    except Exception:
                        pass
            self.proc = None


class SessionManager:
    def __init__(self) -> None:
        self.sessions: Dict[str, WorkBuddySession] = {}
        self.index = load_session_index()
        self.lock = threading.Lock()

    def chat(
        self,
        message: str,
        session_id: Optional[str] = None,
        cwd: Optional[str] = None,
        add_dirs: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        cli_path = find_workbuddy_cli()
        sid = (session_id or "").strip()

        with self.lock:
            sess = self.sessions.get(sid) if sid else None
            if sess is None:
                should_resume = bool(sid and sid in self.index)
                sess = WorkBuddySession(
                    cli_path=cli_path,
                    session_id=sid or None,
                    resume=should_resume,
                    cwd=cwd,
                    add_dirs=add_dirs,
                )

        res = sess.send_message(message)
        actual_sid = res["session_id"] or sid or str(uuid.uuid4())
        res["session_id"] = actual_sid

        with self.lock:
            self.sessions[actual_sid] = sess
            self.index[actual_sid] = {
                "cwd": sess.cwd,
                "turns": sess.turns,
                "last_message": message[:120],
            }
            save_session_index(self.index)

        return res

    def list_sessions(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "active_processes": list(self.sessions.keys()),
                "saved_sessions": self.index,
            }

    def close_session(self, session_id: str) -> bool:
        with self.lock:
            sess = self.sessions.pop(session_id, None)
        if sess:
            sess.close()
            return True
        return False

    def close_all(self) -> None:
        with self.lock:
            items = list(self.sessions.values())
            self.sessions.clear()
        for sess in items:
            sess.close()


def discover_tri_agents() -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for key, finder in (
        ("workbuddy", find_workbuddy_cli),
        ("scnet", find_scnet_cli),
        ("qoder", find_qoder_cli),
    ):
        try:
            path = finder()
            result[key] = {"found": True, "path": path}
        except Exception as exc:
            result[key] = {"found": False, "error": str(exc)}

    result["scnet_candidates_scanned"] = (
        _scan_executables("/Applications/计算服务.app/Contents/Resources", max_depth=4)
        + _scan_executables(os.path.expanduser("~/.sclaw"), max_depth=3)
    )

    apps: List[str] = []
    if os.path.isdir("/Applications"):
        for item in sorted(os.listdir("/Applications")):
            low = item.lower()
            if any(k in low for k in ("workbuddy", "qoder", "scnet", "计算")):
                apps.append(item)
    result["applications_matched"] = apps

    for name, dirpath in (
        ("sclaw_dir", os.path.expanduser("~/.sclaw")),
        ("workbuddy_dir", os.path.expanduser("~/.workbuddy")),
        ("qoder_dir", os.path.expanduser("~/.qoder")),
    ):
        result[name] = os.path.isdir(dirpath)

    result["electron_vars_stripped"] = list(ELECTRON_POLLUTING_VARS)
    return result


def _build_node_cmd(cli_path: str, args: List[str], electron_app_bin: str) -> Tuple[List[str], Dict[str, str]]:
    """
    If system `node` is missing, fall back to ELECTRON_RUN_AS_NODE=1 using the
    bundled Electron binary, while stripping NODE_OPTIONS.
    """
    env = _clean_env(strip_electron_vars=True)
    node_bin = shutil.which("node", path=env.get("PATH", ""))
    if cli_path.endswith(".js"):
        if node_bin:
            return [node_bin, cli_path] + args, env
        if os.path.isfile(electron_app_bin):
            env["ELECTRON_RUN_AS_NODE"] = "1"
            return [electron_app_bin, cli_path] + args, env
    if not node_bin and os.path.isfile(electron_app_bin):
        env["ELECTRON_RUN_AS_NODE"] = "1"
        return [electron_app_bin, cli_path] + args, env
    return [cli_path] + args, env


def run_cli_command(
    cli_path: str,
    args: List[str],
    cwd: Optional[str] = None,
    timeout: int = 180,
    stdin_text: Optional[str] = None,
    electron_fallback_bin: str = "/Applications/计算服务.app/Contents/MacOS/计算服务",
) -> Dict[str, Any]:
    work_dir = cwd if (cwd and os.path.isdir(cwd)) else os.path.expanduser("~")
    cmd, env = _build_node_cmd(cli_path, args, electron_fallback_bin)
    proc = subprocess.run(
        cmd,
        input=stdin_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=work_dir,
        env=env,
        timeout=timeout,
    )
    return {
        "cli_path": cli_path,
        "cmd": cmd,
        "args": args,
        "exit_code": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def scnet_chat_prompt(
    message: str,
    session_id: Optional[str] = None,
    confirm_network: bool = True,
    confirm_write: bool = True,
    extra_args: Optional[List[str]] = None,
    cwd: Optional[str] = None,
    timeout: int = 180,
) -> Dict[str, Any]:
    """
    安全调用 SCNet `chat.prompt`：
    - 默认补全 `--confirm-network` 与 `--confirm-write`，避免非 JSON 静默未投递。
    - 附加唯一 delivery_token，便于调用方在会话尾部核验投递，防止盲目重发。
    """
    cli_path = find_scnet_cli()
    delivery_token = uuid.uuid4().hex[:8]
    tagged_message = f"{message}\n\n[DELIVERY_TOKEN:{delivery_token}]"

    args: List[str] = ["chat.prompt"]
    if confirm_network:
        args.append("--confirm-network")
    if confirm_write:
        args.append("--confirm-write")
    if session_id:
        args.extend(["--session-id", session_id])
    if extra_args:
        args.extend(extra_args)
    args.append(tagged_message)

    res = run_cli_command(cli_path=cli_path, args=args, cwd=cwd, timeout=timeout)
    stdout_stripped = (res.get("stdout") or "").strip()
    parsed_json: Optional[Any] = None
    json_ok = False
    if stdout_stripped:
        try:
            parsed_json = json.loads(stdout_stripped)
            json_ok = True
        except json.JSONDecodeError:
            json_ok = False

    res["delivery_token"] = delivery_token
    res["json_parsed"] = json_ok
    if json_ok:
        res["parsed_response"] = parsed_json
    elif res["exit_code"] == 0:
        res["warning"] = (
            "CLI 返回 exit_code=0 但 stdout 非 JSON；消息可能已入队，请勿盲目重发，"
            f"请先核对会话尾部是否出现 [DELIVERY_TOKEN:{delivery_token}]。"
        )
    return res


MCP_TOOLS = [
    {
        "name": "tri_agent_discover",
        "description": "探测本机 WorkBuddy、SCNet（计算服务/sclaw）与 Qoder（qoderclicn）的无头 CLI 路径与环境隔离状态。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "workbuddy_chat",
        "description": "向本机 WorkBuddy（内置 CodeBuddy CLI）发送消息并获取回复，支持 session_id 多轮对话。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "发送给 WorkBuddy 的消息"},
                "session_id": {"type": "string", "description": "可选：多轮对话 session_id"},
                "cwd": {"type": "string", "description": "可选：工作目录"},
                "add_dirs": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "可选：--add-dir 授权目录列表",
                },
            },
            "required": ["message"],
        },
    },
    {
        "name": "workbuddy_list_sessions",
        "description": "列出当前活跃与历史保存的 WorkBuddy session_id。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "workbuddy_close_session",
        "description": "关闭指定的 WorkBuddy 会话进程。",
        "inputSchema": {
            "type": "object",
            "properties": {"session_id": {"type": "string"}},
            "required": ["session_id"],
        },
    },
    {
        "name": "scnet_chat",
        "description": (
            "向本机 SCNet 发送对话/任务指令（自动注入 --confirm-network --confirm-write、"
            "剥离 NODE_OPTIONS 并附带唯一 delivery_token 防静默吞消息与误重发）。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "发送给 SCNet 的任务或对话内容"},
                "session_id": {"type": "string", "description": "可选：指定 SCNet 会话 ID"},
                "confirm_network": {"type": "boolean", "description": "默认 true"},
                "confirm_write": {"type": "boolean", "description": "默认 true"},
                "extra_args": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "可选：追加 CLI 参数",
                },
                "cwd": {"type": "string", "description": "可选：工作目录"},
                "timeout": {"type": "integer", "description": "可选：超时秒数，默认 180"},
            },
            "required": ["message"],
        },
    },
    {
        "name": "scnet_run",
        "description": "直接调用本机 SCNet（sclaw / 计算服务.app）底层无头 CLI（自动剥离 NODE_OPTIONS）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "args": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "传给 SCNet CLI 的参数列表",
                },
                "cwd": {"type": "string", "description": "可选：执行工作目录"},
                "timeout": {"type": "integer", "description": "可选：超时秒数，默认 180"},
                "stdin_text": {"type": "string", "description": "可选：标准输入文本"},
            },
            "required": ["args"],
        },
    },
    {
        "name": "qoder_run",
        "description": "调用本机 Qoder（qoderclicn / qodercli）无头 CLI 进行只读审计或问答。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "args": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "传给 Qoder CLI 的参数列表",
                },
                "cwd": {"type": "string", "description": "可选：执行工作目录"},
                "timeout": {"type": "integer", "description": "可选：超时秒数，默认 180"},
                "stdin_text": {"type": "string", "description": "可选：标准输入文本"},
            },
            "required": ["args"],
        },
    },
]


def run_mcp_server() -> None:
    manager = SessionManager()

    def write_response(obj: Dict[str, Any]) -> None:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        sys.stdout.flush()

    # Content-Length counts bytes. Reading decoded characters consumes the next
    # frame when a single Unicode character occupies multiple UTF-8 bytes.
    stream = sys.stdin.buffer
    try:
        while True:
            line = stream.readline()
            if not line:
                break
            raw = line.strip()
            if not raw:
                continue
            try:
                if raw.lower().startswith(b"content-length:"):
                    length = int(raw.split(b":", 1)[1].strip())
                    if length < 0:
                        raise ValueError("invalid length")
                    while True:
                        hdr = stream.readline()
                        if not hdr or not hdr.strip():
                            break
                    raw = stream.read(length)
                    if len(raw) != length:
                        raise ValueError("incomplete frame")
                req = json.loads(raw.decode("utf-8"))
            except (ValueError, OverflowError):
                write_response(
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": "Parse error"},
                    }
                )
                continue
            if (
                type(req) is not dict
                or type(req.get("params", {})) is not dict
                or type(req.get("method")) is not str
            ):
                write_response(
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32600, "message": "Invalid request"},
                    }
                )
                continue

            req_id = req.get("id")
            method = req.get("method", "")
            params = req.get("params") or {}

            if req_id is None:
                continue

            if method == "initialize":
                write_response(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                            "capabilities": {"tools": {}},
                            "serverInfo": {"name": "tri-agent-mcp", "version": "1.1.0"},
                        },
                    }
                )
            elif method == "ping":
                write_response({"jsonrpc": "2.0", "id": req_id, "result": {}})
            elif method == "tools/list":
                write_response({"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}})
            elif method == "tools/call":
                tool_name = params.get("name")
                args = params.get("arguments") or {}
                try:
                    if tool_name == "tri_agent_discover":
                        data = discover_tri_agents()
                        text_out = json.dumps(data, ensure_ascii=False, indent=2)
                        is_err = False
                    elif tool_name == "workbuddy_chat":
                        res = manager.chat(
                            message=args["message"],
                            session_id=args.get("session_id"),
                            cwd=args.get("cwd"),
                            add_dirs=args.get("add_dirs"),
                        )
                        text_out = (
                            f"[session_id: {res['session_id']} | turns: {res['turns']}]\n\n"
                            f"{res['reply']}"
                        )
                        is_err = res["is_error"]
                    elif tool_name == "workbuddy_list_sessions":
                        text_out = json.dumps(manager.list_sessions(), ensure_ascii=False, indent=2)
                        is_err = False
                    elif tool_name == "workbuddy_close_session":
                        ok = manager.close_session(args["session_id"])
                        text_out = f"closed={ok} ({args['session_id']})"
                        is_err = False
                    elif tool_name == "scnet_chat":
                        res = scnet_chat_prompt(
                            message=args["message"],
                            session_id=args.get("session_id"),
                            confirm_network=bool(args.get("confirm_network", True)),
                            confirm_write=bool(args.get("confirm_write", True)),
                            extra_args=args.get("extra_args"),
                            cwd=args.get("cwd"),
                            timeout=int(args.get("timeout", 180)),
                        )
                        text_out = json.dumps(res, ensure_ascii=False, indent=2)
                        is_err = res["exit_code"] != 0
                    elif tool_name == "scnet_run":
                        cli_path = find_scnet_cli()
                        res = run_cli_command(
                            cli_path=cli_path,
                            args=args["args"],
                            cwd=args.get("cwd"),
                            timeout=int(args.get("timeout", 180)),
                            stdin_text=args.get("stdin_text"),
                        )
                        text_out = json.dumps(res, ensure_ascii=False, indent=2)
                        is_err = res["exit_code"] != 0
                    elif tool_name == "qoder_run":
                        cli_path = find_qoder_cli()
                        res = run_cli_command(
                            cli_path=cli_path,
                            args=args["args"],
                            cwd=args.get("cwd"),
                            timeout=int(args.get("timeout", 180)),
                            stdin_text=args.get("stdin_text"),
                        )
                        text_out = json.dumps(res, ensure_ascii=False, indent=2)
                        is_err = res["exit_code"] != 0
                    else:
                        write_response(
                            {
                                "jsonrpc": "2.0",
                                "id": req_id,
                                "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
                            }
                        )
                        continue

                    write_response(
                        {
                            "jsonrpc": "2.0",
                            "id": req_id,
                            "result": {
                                "content": [{"type": "text", "text": text_out}],
                                "isError": is_err,
                            },
                        }
                    )
                except Exception as exc:
                    write_response(
                        {
                            "jsonrpc": "2.0",
                            "id": req_id,
                            "result": {
                                "content": [{"type": "text", "text": f"Error: {exc}"}],
                                "isError": True,
                            },
                        }
                    )
            else:
                write_response(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {"code": -32601, "message": f"Method not found: {method}"},
                    }
                )
    finally:
        manager.close_all()


def main() -> None:
    parser = argparse.ArgumentParser(description="Tri-Agent Local MCP Server")
    parser.add_argument("--discover", action="store_true", help="打印本机三方 CLI 探测结果并退出")
    args = parser.parse_args()
    if args.discover:
        print(json.dumps(discover_tri_agents(), ensure_ascii=False, indent=2))
        return
    run_mcp_server()


if __name__ == "__main__":
    main()
