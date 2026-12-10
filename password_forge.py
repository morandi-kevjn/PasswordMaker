#!/usr/bin/env python3
"""
password_forge.py - a smarter, local password generator.

Features:
  - Cryptographically secure randomness (secrets, not random)
  - 3 generation modes: random / pronounceable / passphrase (diceware)
  - Ambiguous-character removal (O0oIl1 etc.)
  - Quality gate: rejects passwords with runs, sequences, low diversity,
    then regenerates (up to N tries) - this is the "pure regex + randoms"
    approach, which is faster & more reliable than any tiny local AI model.
  - Strength score: entropy estimate + regex rule checks
  - Clipboard copy (cross-platform) + append-to-file export
"""

import os
import re
import secrets
import string
import subprocess
import sys
from datetime import datetime

# ---------------------------------------------------------------- config ---

AMBIGUOUS = set("O0oIl1|S5Z2B8")
LOWER   = string.ascii_lowercase
UPPER   = string.ascii_uppercase
DIGITS  = string.digits
SYMBOLS = "!@#$%^&*()-_=+[]{}|;:,.<>?/~"

VOWELS    = "aeiou"
CONSONANTS = "bcdfghjklmnpqrstvwxyz"

# Small diceware-style word list (add your own words freely)
WORDS = """
anchor amber apple arrow autumn banana beacon blade bloom breeze brick
cactus candle canyon cedar cherry cocoa comet copper coral crane crystal
dagger dolphin domain dragon dusk eagle echo ember falcon fiddle forest
frost galaxy garden gecko ginger graham granite harbor harvest hollow
indigo iron ivory jacket jasper jungle kayak kernel lemon lunar magnet
maple marble meadow meteor mint music needle nickel noble ocean onyx
orchard otter pepper phoenix pilot pixel plum polar prism quartz quiver
ribbon rocket rubber saffron satellite shadow silver sister sled solar
sonnet sparkle spring stone storm sugar sunset swift tiger timber topaz
treasure tunnel violet walnut water willow wolf yarn yellow zenith zinc
""".split()

# ------------------------------------------------------ password manager ---
try:
    from pm_integration import save_to_manager, available_managers
except ImportError:
    save_to_manager = None

# ------------------------------------------------------------ generators ---

def build_pool(use_lower, use_upper, use_digits, use_symbols, avoid_ambiguous):
    pool = ""
    if use_lower:   pool += LOWER
    if use_upper:   pool += UPPER
    if use_digits:  pool += DIGITS
    if use_symbols: pool += SYMBOLS
    if not pool:
        pool = LOWER + UPPER + DIGITS  # fallback, never empty
    if avoid_ambiguous:
        pool = "".join(c for c in pool if c not in AMBIGUOUS)
    return pool


def gen_random(pool, length):
    return "".join(secrets.choice(pool) for _ in range(length))


def gen_guaranteed(pool, length):
    """Random, but guaranteed to contain >=1 char from each enabled class."""
    classes = [s for s in [
        LOWER if any(c in pool for c in LOWER) else "",
        UPPER if any(c in pool for c in UPPER) else "",
        DIGITS if any(c in pool for c in DIGITS) else "",
        "".join(c for c in SYMBOLS if c in pool),
    ] if s]
    chars = [secrets.choice(s) for s in classes]
    chars += [secrets.choice(pool) for _ in range(length - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def gen_pronounceable(length):
    """xkcd-style consonant/vowel syllables - easier to remember."""
    parts = []
    while sum(len(p) for p in parts) < length:
        if secrets.randbelow(2):
            parts.append(secrets.choice(CONSONANTS) + secrets.choice(VOWELS))
        else:
            parts.append(secrets.choice(VOWELS) + secrets.choice(CONSONANTS))
    pw = "".join(parts)[:length]
    return pw.capitalize() + pw[1:] + str(secrets.randbelow(100))


def gen_passphrase(words=4, sep="-"):
    return sep.join(secrets.choice(WORDS).capitalize() for _ in range(words))


# ------------------------------------------------------- quality scoring ---

RUN_RE     = re.compile(r"(.)\1{2,}")                       # aaa
SEQ_RE     = re.compile(                                        # abc / 123 / qwe
    r"(?:abc|bcd|cde|def|efg|fgh|hij|ijk|jkl|klm|lmn|mno|nop|opq|"
    r"pqr|qrs|rst|stu|tuv|uvw|vwx|wxy|xyz|123|234|345|456|567|678|789|"
    r"qwe|wer|ert|asd|sdf|fgh|ghj|zxc)", re.I)
COMMON_RE  = re.compile(
    r"^(?:password|admin|qwerty|letmein|welcome|monkey|dragon|login)", re.I)

def strength_report(pw):
    """Return (grade, entropy_bits, [issues]). Pure regex - no model needed."""
    entropy = _bits(pw)
    issues = []
    if len(pw) < 12:
        issues.append("shorter than 12 chars")
    if RUN_RE.search(pw):
        issues.append("repeated run (e.g. 'aaa')")
    if SEQ_RE.search(pw):
        issues.append("sequential pattern (e.g. 'abc'/'123'/'qwe')")
    if COMMON_RE.search(pw):
        issues.append("starts like a common password")
    classes = sum(bool(re.search(p, pw)) for p in
                  [r"[a-z]", r"[A-Z]", r"[0-9]", r"[^a-zA-Z0-9]"])
    if classes < 3:
        issues.append("few character classes")
    grade = "STRONG" if not issues else f"OK ({len(issues)} issue{'s' if len(issues)>1 else ''})"
    return grade, entropy, issues

def _bits(pw):
    import math
    size = 0
    if re.search(r"[a-z]", pw): size += 26
    if re.search(r"[A-Z]", pw): size += 26
    if re.search(r"[0-9]", pw): size += 10
    if re.search(r"[^a-zA-Z0-9]", pw): size += len(SYMBOLS)
    return round(len(pw) * math.log2(max(size, 2)), 1)


def quality_gate(gen_fn, tries=10):
    """Generate up to 'tries' candidates, keep the first one with no issues.
    This is what kills the 'dumb' repetitive results."""
    best = None
    for _ in range(tries):
        pw = gen_fn()
        _, _, issues = strength_report(pw)
        if not issues:
            return pw
        if best is None:
            best = pw
    return best

# --------------------------------------------------------------- output ---

def copy_to_clipboard(text):
    try:
        import pyperclip
        pyperclip.copy(text)
        return True
    except Exception:
        pass
    try:
        if sys.platform == "darwin":
            subprocess.run("pbcopy", text=True, input=text, check=True)
        elif sys.platform == "win32":
            subprocess.run("clip", input=text.encode("utf-16"), check=True)
        else:
            for cmd in (["xclip", "-selection", "clipboard"],
                        ["wl-copy"], ["xsel", "-b", "-i"]):
                try:
                    subprocess.run(cmd, input=text.encode(), check=True,
                                   stdout=subprocess.DEVNULL)
                    return True
                except (FileNotFoundError, subprocess.CalledProcessError):
                    continue
        return True
    except Exception:
        return False


def export_file(text):
    path = os.path.expanduser("~/passwords.txt")
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"# {datetime.now().isoformat(timespec='seconds')}\n{text}\n")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path

# ------------------------------------------------------------------ cli ---

def ask(prompt, default="n"):
    return input(f"{prompt} [{default}/{'y' if default=='n' else 'n'}]: ").strip().lower() in ("y", "yes")

def main():
    while True:
        print("\n=== Password Forge ===")
        print(" 1) random (all char classes)")
        print(" 2) random (no ambiguous chars O0oIl1...)")
        print(" 3) pronounceable")
        print(" 4) passphrase (diceware)")
        choice = input("Pick [1-4], or q to quit: ").strip()
        if choice.lower() == "q":
            break
        if choice == "1":
            pw = quality_gate(lambda: gen_guaranteed(build_pool(1,1,1,1,0), 16))
        elif choice == "2":
            pw = quality_gate(lambda: gen_guaranteed(build_pool(1,1,1,1,1), 16))
        elif choice == "3":
            n = int(input("Length [16]: ") or 16)
            pw = gen_pronounceable(n)
        elif choice == "4":
            n = int(input("How many words [4]: ") or 4)
            pw = gen_passphrase(n)
        else:
            print("Invalid choice"); continue

        grade, entropy, issues = strength_report(pw)
        print(f"\n  {pw}")
        print(f"  grade: {grade} | entropy: ~{entropy} bits")
        if issues:
            print(f"  note: {'; '.join(issues)}")

        if ask("Copy to clipboard?", "y"):
            print("  -> copied!" if copy_to_clipboard(pw) else "  -> clipboard failed")
        if ask("Append to ~/passwords.txt?", "n"):
            print(f"  -> saved to {export_file(pw)}")
        if not (ask("Generate another?", "y")):
            break

if __name__ == "__main__":
    main()
