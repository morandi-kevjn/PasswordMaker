# Password Maker

A terminal password generator with three generation strategies, a regex-based quality gate, entropy scoring, and password-manager integration.

## Why not your original script?

| Original | This version |
|---|---|
| `random` (not cryptographically secure) | `secrets` module (OS entropy source) |
| One fixed character set | Selectable pools + ambiguous-character removal |
| Always fully random | + pronounceable + passphrase (diceware) modes |
| Accepted anything | Quality gate rejects weak patterns (repeats, sequences, dictionary starts) |
| Print only | Clipboard + file export + Bitwarden/1Password/KeePassXC |
| `if __name__ == 'main'` (typo) | `if __name__ == "__main__"` (fixed) |

## Installation

```bash
mkdir -p ~/PycharmProjects/passwordMaker && cd ~/PycharmProjects/passwordMaker
# copy password_forge.py and pm_integration.py here
pip install pyperclip          # optional, nicer clipboard handling
```

## Usage

```bash
python3 password_forge.py
```

Menu:
1. **Random (guaranteed classes)** - forces at least 1 char from each selected class
2. **Pronounceable** - syllable-based, e.g. `MoFeZa92`
3. **Passphrase** - diceware-style, e.g. `Coral-Quiver-Sunset-Tiger`
4. **Custom length** - prompted

After generating you can:
- **c** - copy to clipboard (auto-detects pbcopy / clip / xclip / pyperclip)
- **s** - append to `~/passwords.txt` (perms set to 0600; use a real password manager for serious use!)
- **m** - save via password-manager CLI (see below)

## Generation strategies

### Random
Uniform choice from the built character pool. Entropy = length x log2(pool_size).
Best raw entropy per character, but hardest to remember.

### Pronounceable
Consonant+vowel syllables make passwords humans can say (`bo-za-mi`).
Slightly lower entropy per character than pure random, much easier to type and remember.

### Passphrase (recommended)
N random words joined by a separator. 4 words from a ~1700-word list is ~128 bits of
entropy AND trivially memorable. This is the modern best practice
(cf. xkcd 936, NIST SP 800-63B).

## Quality gate (the "not dumb" filter)

Every candidate is checked against compiled regexes before being returned:

- `RUN_RE` - rejects repeated runs (`aaa`, `111`)
- `SEQ_RE` - rejects sequences (`abc`, `123`, `qwe`)
- `COMMON_RE` - rejects classic password prefixes (`password`, `admin`, `qwerty`...)
- class-count check - rejects passwords using fewer than 3 character types

Up to 10 regeneration attempts. This is the "AI-lite" layer: pattern detection is a
deterministic problem, so regex beats a local LLM here - faster, zero hallucinations,
zero dependencies. (A local model would only make sense for *strength prediction against
breach corpora*, which is a different feature.)

## Entropy

Entropy (bits) measures the search space of the password: an attacker making
G guesses/second needs on average 2^bits / G seconds.

| Bits | Verdict |
|---|---|
| < 40 | Weak - consumer hardware cracks instantly |
| 60-79 | OK for throwaway accounts |
| 80-99 | Strong for most accounts |
| 100+ | Effectively uncrackable by brute force |

Rule of thumb: **length beats complexity**. A 4-word passphrase (~128 bits) beats
`Tr0ub4dour&3` and is easier to remember.

## Password manager integration (pm_integration.py)

Google Password Manager has **no public write API** (encrypted local blob, chrome:// only),
so the integration supports the scriptable managers instead:

| Manager | CLI | Status |
|---|---|---|
| Bitwarden | `bw` | supported (`bw create item login`) |
| 1Password | `op` | supported (`op item create`) |
| KeePassXC | `keepassxc-cli` | supported (DB password prompted) |
| Google PM | none | manual paste only (clipboard path) |

Setup:
```bash
# Bitwarden CLI
npm i -g @bitwarden/cli && bw unlock

# 1Password CLI
brew install 1password-cli && eval $(op signin)
```

The module auto-detects which CLIs exist on PATH and saves through whichever
you have installed.

## Files

- `password_forge.py` - the generator, quality gate, scoring, clipboard, export
- `pm_integration.py` - password-manager CLI bridge (imported by password_forge)

## Security notes

- Uses `secrets`, never `random`, for generation
- `~/passwords.txt` is written with 0600 permissions - it is still plaintext,
  prefer a real manager for anything you care about
- No network calls, no telemetry, everything runs locally
