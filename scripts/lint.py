#!/usr/bin/env python3
"""Internal lint for the knowledge base.

Checks (exit code 1 on any finding):
  1. Internal links   - /docs/... and relative .md links resolve to a page
  2. Image refs       - local image paths exist
  3. Code fences      - every fenced block is closed
  4. Secret patterns  - real user paths, token shapes, private IPs

Usage:  python3 scripts/lint.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")

ALLOWED_USERS_WIN = {"JohnDoe", "you", "WDAGUtilityAccount", "username", "Username", "user"}
ALLOWED_USERS_LINUX = {"you", "runner", "username", "user"}

TOKEN_PATTERNS = [
    ("huggingface token", re.compile(r"hf_[A-Za-z0-9]{16,}")),
    ("github token", re.compile(r"ghp_[A-Za-z0-9]{20,}")),
    ("github fine-grained PAT", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("openai-style key", re.compile(r"sk-[A-Za-z0-9_-]{20,}")),
    ("aws access key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("slack token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
]

PRIVATE_IP = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
)

WIN_USER_PATH = re.compile(r"[A-Za-z]:\\Users\\([A-Za-z0-9._-]+)")
LINUX_HOME_PATH = re.compile(r"/home/([A-Za-z0-9._-]+)")


def iter_md_files():
    for dirpath, dirnames, filenames in os.walk(DOCS):
        dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules"}]
        for name in sorted(filenames):
            if name.endswith(".md"):
                yield os.path.join(dirpath, name)


def strip_fences(text):
    out = []
    in_fence = False
    for line in text.splitlines():
        stripped = line.lstrip(" ")
        if len(line) - len(stripped) <= 3 and stripped.startswith("```"):
            in_fence = not in_fence
            out.append("")
            continue
        out.append("" if in_fence else line)
    return "\n".join(out)


def resolve_docs_target(target):
    """Map a /docs/... link target to an existing file under docs/."""
    t = target.lstrip("/")
    if t.startswith("docs/"):
        t = t[len("docs/"):]
    stem, _ext = os.path.splitext(t)
    candidates = [
        os.path.join(DOCS, stem + ".md"),
        os.path.join(DOCS, stem),
        os.path.join(DOCS, stem + ".html"),
    ]
    return any(os.path.exists(c) for c in candidates)


def lint():
    problems = []
    stats = {"files": 0, "links": 0, "images": 0}

    for path in iter_md_files():
        rel = os.path.relpath(path, ROOT)
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        stats["files"] += 1

        # 3. fence parity (kramdown: fences may be indented up to 3 spaces)
        in_fence = False
        for line in text.splitlines():
            stripped = line.lstrip(" ")
            if len(line) - len(stripped) <= 3 and stripped.startswith("```"):
                in_fence = not in_fence
        if in_fence:
            problems.append(("fence", rel, 0, "unclosed code fence"))

        body = strip_fences(text)

        # 1. links (outside code fences, images excluded via lookbehind)
        for m in re.finditer(r"(?<!\!)\[[^\]]*\]\(([^)\s]+)\)", body):
            target = m.group(1)
            stats["links"] += 1
            line = body.count("\n", 0, m.start()) + 1
            target = target.split("#")[0]
            if not target or target.startswith(("#", "mailto:", "http:", "https:", "//")):
                continue
            if target.startswith("/docs/"):
                if not resolve_docs_target(target):
                    problems.append(("link", rel, line, target))
            elif target.startswith("/"):
                if not os.path.exists(os.path.join(ROOT, target.lstrip("/"))):
                    problems.append(("link", rel, line, target))
            else:
                if ":" in target.split("/")[0]:
                    continue  # e.g. windows paths or scheme-like fragments in text
                cand = os.path.normpath(os.path.join(os.path.dirname(path), target))
                stem, _e = os.path.splitext(cand)
                if not any(os.path.exists(c) for c in (cand, stem + ".md", stem + ".html")):
                    problems.append(("link", rel, line, target))

        # 2. images
        for m in re.finditer(r"!\[[^\]]*\]\(([^)\s]+)\)", body):
            target = m.group(1)
            stats["images"] += 1
            line = body.count("\n", 0, m.start()) + 1
            if target.startswith(("http:", "https:", "//", "#")):
                continue
            if not os.path.exists(os.path.join(ROOT, target.lstrip("/"))):
                problems.append(("image", rel, line, target))

        # 4. secrets (full text, code blocks included)
        for i, line in enumerate(text.splitlines(), 1):
            for m in WIN_USER_PATH.finditer(line):
                if m.group(1) not in ALLOWED_USERS_WIN:
                    problems.append(("secret", rel, i, m.group(0)))
            for m in LINUX_HOME_PATH.finditer(line):
                if m.group(1) not in ALLOWED_USERS_LINUX:
                    problems.append(("secret", rel, i, m.group(0)))
            for m in PRIVATE_IP.finditer(line):
                problems.append(("secret", rel, i, m.group(0)))
            for name, pat in TOKEN_PATTERNS:
                for m in pat.finditer(line):
                    problems.append(("secret", rel, i, "%s: %s..." % (name, m.group(0)[:24])))

    counts = {}
    for kind, _r, _l, _d in problems:
        counts[kind] = counts.get(kind, 0) + 1

    print("Scanned %d articles: %d links, %d image refs." % (stats["files"], stats["links"], stats["images"]))
    if problems:
        print("\n%d finding(s): %s" % (len(problems), counts))
        cur = None
        for kind, rel, line, detail in sorted(problems):
            if kind != cur:
                print("\n[%s]" % kind)
                cur = kind
            loc = "%s:%d" % (rel, line) if line else rel
            print("  %s  %s" % (loc, detail))
        print("\nFAIL")
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(lint())