"""Password manager CLI bridge.

Auto-detects available CLIs on PATH and saves credentials through them.
Google Password Manager has no public write API, so it is not supported
here - use the clipboard copy feature and let Chrome offer to save.
"""

import shutil
import subprocess
import sys


def _run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kwargs)


def available_managers() -> list[str]:
    managers = []
    if shutil.which("bw"):
        managers.append("Bitwarden")
    if shutil.which("op"):
        managers.append("1Password")
    if shutil.which("keepassxc-cli"):
        managers.append("KeePassXC")
    return managers


def save_bitwarden(title: str, username: str, password: str) -> bool:
    status = _run(["bw", "status"])
    if status.returncode != 0 or "locked" in status.stdout:
        print("Bitwarden is locked. Run 'bw unlock' first.")
        return False
    res = _run(["bw", "create", "item", "login",
                 "--title", title, "--username", username,
                 "--password", password])
    if res.returncode != 0:
        print("Bitwarden error:", res.stderr.strip())
        return False
    print("Saved to Bitwarden:", title)
    return True


def save_onepassword(title: str, username: str, password: str) -> bool:
    res = _run(["op", "item", "create", "--category", "login",
                 "--title", title,
                 f"password={password}", f"username={username}"])
    if res.returncode != 0:
        print("1Password error:", res.stderr.strip())
        return False
    print("Saved to 1Password:", title)
    return True


def save_keepassxc(db_path: str, title: str, username: str, password: str) -> bool:
    # keepassxc-cli add is interactive for the DB key; pass entry via stdin.
    entry = f"{title}\n{username}\n{password}\n"
    try:
        res = subprocess.run(
            ["keepassxc-cli", "add", "--quiet", "--show-clip", db_path, title],
            input=f"{title}\n{username}\n{password}\n",
            text=True, capture_output=True)
        return res.returncode == 0
    except FileNotFoundError:
        print("keepassxc-cli not found.")
        return False


def save_to_manager(title: str, username: str, password: str) -> bool:
    managers = available_managers()
    if not managers:
        print("No password manager CLI found on PATH.")
        print("Install one of: bw (Bitwarden), op (1Password), keepassxc-cli")
        return False
    print("Detected:", ", ".join(managers))
    if len(managers) > 1:
        for i, m in enumerate(managers, 1):
            print(f"  {i}. {m}")
        choice = input("Choose manager [1]: ").strip() or "1"
        try:
            manager = managers[int(choice) - 1]
        except (ValueError, IndexError):
            print("Invalid choice.")
            return False
    else:
        manager = managers[0]

    if manager == "Bitwarden":
        return save_bitwarden(title, username, password)
    if manager == "1Password":
        return save_onepassword(title, username, password)
    if manager == "KeePassXC":
        db = input("KeePass database path [~/Passwords.kdbx]: ").strip()
        db = db or f"{__import__('os.path').expanduser('~')}/Passwords.kdbx"
        return save_keepassxc(db, title, username, password)
    return False
