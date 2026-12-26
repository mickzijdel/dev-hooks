#!/bin/bash
# bet: none (L4 — consent boundary on handing an email address to outside services)
# sunset: never (privacy)
# PreToolUse(Bash|WebFetch|WebSearch|Write|Edit|MultiEdit|NotebookEdit|mcp__*): ask the
# person before a tool call sends an email address off the machine, unless it is on their
# allowlist. Agents sign a scraper politely, a User-Agent or From header "with a contact
# address", and fill in the person's own address, which then sits in the logs of every site
# fetched; other people's addresses leak the same way.
#
# Allowed addresses are DEV_HOOKS_ALLOWED_EMAILS (comma- or space-separated, in .claude
# settings "env"), such as a public alias for bots; `*` in an entry stands for any text
# ("ci-test-*@my-team.org" for made-up test addresses; never a whole domain of real people).
# With none set, every address asks, and so does every address in a call that sets a
# User-Agent or From header: the list is off there, since a variable can carry an allowed
# address into the header unseen. Never
# counted: reserved documentation and test domains (example.com/.org/.net, *.example, *.test,
# *.invalid, *.localhost), systemd unit names (name@instance.service), a versioned Homebrew
# formula's files (name@15.plist, name@15.rb, name@15.json, name@15.log), noreply addresses,
# git@ logins, Google Calendar and service-account
# IDs (*.calendar.google.com, *.gserviceaccount.com, a Cloud SQL IAM user's name@project.iam),
# a URL's user name and password, and in Bash an ssh/sftp/mosh target, an scp/rsync user@host:
# path, or the account gcloud signs in as (auth login, config set account, --account).
#
# What counts as sending, per tool (case-insensitive; text is percent-decoded first):
#   Bash      — an address outside git's identity settings (user.email, GIT_*_EMAIL, a
#               git_email YAML key, an --author argument) in a command that can reach the
#               network: a URL of any scheme but file://, curl/wget/http, or a tool or library
#               whose target needn't be a URL (gh, ssh, mail, aws, psql, requests, smtplib,
#               polite-API clients such as Entrez, pyalex, habanero, geopy, LWP, PHP curl...).
#               The whole command is judged, since the address is often set in a variable
#               that a later curl uses. A command whose every target is this machine
#               (localhost, 127.0.0.1, 0.0.0.0, [::1]) stays silent; one that also names
#               another host, or uses a tool or library above, asks.
#   WebFetch  — the URL. WebSearch — the query.
#   MCP tools — any argument, with two exceptions the person sets up:
#               DEV_HOOKS_EMAIL_TRUSTED_TOOLS (comma- or space-separated tool-name globs, such
#               as "mcp__crm__*") names connectors that act as the person on a service that
#               already holds the address. Never list a tool that runs commands, fetches URLs
#               or drives a browser: it can send an address anywhere.
#               DEV_HOOKS_EMAIL_TRUSTED_HOSTS (host globs, such as "*.my-team.org") names
#               sites a browser may type an address into. It covers a `navigate` call, or a
#               batch of actions that starts with one, when every page it names is this
#               machine or a trusted host over https, it stays in one tab and runs no script.
#               A glob on a shared hosting suffix ("*-my-team.some-host.app") trusts any
#               project anyone registers under a matching name.
#               shortcut: a browser call that names no page asks, since the hook can't see
#               which page is open; a batch that opens a trusted page and then clicks or keys
#               its way to another site is not seen. Upgrade when hooks are told the tab's URL.
#   Write, Edit, MultiEdit, NotebookEdit — writing a file sends nothing by itself, so an address
#               asks only where the file can send it: the edit, or the file it changes, holds
#               request code (an HTTP or mail library, curl/wget, a User-Agent, an email=/mailto=
#               parameter) or the address signs a contact string. In a shell script or a session
#               scratchpad file, which are run, a network tool or subprocess counts too. In a test file only
#               the edit itself is read. In prose (Markdown, HTML, ERB, text) and package manifests
#               (package.json, pyproject.toml, *.gemspec, AUTHORS...) only a line that does this.
#               In a settings file (.env, YAML, TOML, JSON...) every address asks: that is where a
#               script reads its contact address from.
#               An edit that adds a User-Agent or From header also asks about addresses already in
#               the file (not in a test file or prose), since a constant set earlier may be what it sends.
#               Any other address in code gets Claude one note per session or subagent to use a
#               placeholder or allowed test address when it is made up, and is never put to the
#               person: 71 of 120 questions in two weeks were such edits, none with code that
#               sends, and one was refused.
#               shortcut: a constant that request code uses from another file, or that gets its
#               request code (without a header) in a later edit, is not seen. Upgrade if one gets
#               out.
#
# An address set as a User-Agent or HTTP From header value (curl -A, wget -U, -H 'User-Agent: …',
# -H 'From: …', a user_agent/UA variable or constant, a "User-Agent"/"From" key in a headers map)
# is blocked outright, allowed addresses included: the person never wants one there. Placeholder
# domains and noreply addresses aside. Other personal details in those headers (the person's
# name, user name, domain: DEV_HOOKS_PRIVATE_TERMS, comma-separated, else the global git
# user.name) ask every time, never covered by a session-wide Allow. Elsewhere the rules above apply.
#
# The ask carries the guard prefix, so the dev-hooks mod puts it to the person in a dialog
# rather than letting auto mode answer it. It names every address it asks about after
# "Not on your allowed list (DEV_HOOKS_ALLOWED_EMAILS): " and, when it can pin where the call
# goes, ends with "Destination: " and a typed label ("hosts: a.org b.org", "file: <path>",
# "mcp: <tool>", "web search"); the mod reads both to offer allowing those addresses to that
# destination for the rest of the session (register.tsx EMAIL_ASK_MARK, DEST_MARK). The type
# keeps a file path from passing as a host. A Bash command whose targets can't all be seen (a
# library, gh, ssh, xargs, a shell variable, a redirect it may follow) gets no destination,
# so no session button.
#
# Opt out with DEV_HOOKS_EMAIL_GUARD=false in settings env.

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
# shellcheck source=lib/reminder-common.sh
source "$SELF_DIR/lib/reminder-common.sh"

# COMMAND is the call's arguments as JSON text; most hold no address and stop here.
reminder_pre_init DEV_HOOKS_EMAIL_GUARD '.tool_input | tostring'
# A call with neither an address nor a User-Agent/From header stops here.
case "$COMMAND" in
  *@* | *%40* | *[Uu][Ss][Ee][Rr][-_\ ][Aa][Gg][Ee][Nn][Tt]* | *[Uu][Ss][Ee][Rr][Aa][Gg][Ee][Nn][Tt]* | *From* | *-A\ * | *-U\ * | *[Uu][Aa]=* | *[Uu][Aa]\ =*) ;;
  *) exit 0 ;;
esac

reminder_mktemp
printf '%s' "$INPUT" >"$REPLY"
REASON=$(
  python3 - "$REPLY" "$SELF_DIR/lib" "${DEV_HOOKS_ALLOWED_EMAILS:-}" "${DEV_HOOKS_PRIVATE_TERMS:-}" \
    "${DEV_HOOKS_EMAIL_TRUSTED_HOSTS:-}" "${DEV_HOOKS_EMAIL_TRUSTED_TOOLS:-}" <<'PYEOF'
import json
import re
import subprocess
import sys
from urllib.parse import unquote, urlparse

sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[2])
from hook_helpers import is_test_path  # noqa: E402

with open(sys.argv[1], encoding="utf-8", errors="replace") as fh:
    payload = json.load(fh)
tool = payload.get("tool_name") or ""
args = payload.get("tool_input") or {}
# Lowercased on both sides, never re.I: that folds "ſ" to "s", another mailbox.
allowed = [re.compile(re.escape(a.lower()).replace(r"\*", ".*")) for a in re.split(r"[,\s]+", sys.argv[3]) if a]

MARK = "Not on your allowed list (DEV_HOOKS_ALLOWED_EMAILS): "
DEST_MARK = "Destination: "
# An @ written as %40 counts too; scanning runs on percent-decoded text.
EMAIL = re.compile(r"(?<![\w.+$-])[\w.+-]+(?:@|%40)(?:[^\W_][\w-]*\.)+[^\W\d_]{2,}\b")
RESERVED = re.compile(r"(?:^|\.)(?:example\.(?:com|org|net)|example|test|invalid|localhost)$")
UNIT = re.compile(r"\.(?:service|socket|timer|target|mount|automount|path|slice|scope|device|swap)$")
URL_USERINFO = re.compile(r"\b([a-z][a-z0-9+.-]*://)([^/\s@:]*)(?::[^/\s@]*)?@(?=[^\s/@])", re.I)
GIT_IDENTITY = re.compile(
    r"""user\.email[\s=]+["']?[^"'\s]+|GIT_(?:AUTHOR|COMMITTER)_EMAIL=["']?[^"'\s]+"""
    r"""|--author[= ](?:"[^"]*"|'[^']*'|\S+)|^\s*[\w-]*git_email:\s*\S+""",
    re.M,
)
# Signing gcloud in as an account: the provider already knows who you are. Only the address
# goes, so other addresses in the same command still count.
SIGN_IN = re.compile(
    r"""(?<![\w.-])gcloud\b[^\n|;&]*?(?:\bauth\s+login(?:\s+--[\w-]+(?:=\S+)?)*\s+|\bconfig\s+set\s+account\s+|--account[= ])"""
    r"""["']?(?P<addr>[^"'\s]+)"""
)
# Calendar and service-account IDs look like addresses but name no person.
NON_PERSON = re.compile(r"(?:^|\.)(?:calendar\.google\.com|gserviceaccount\.com)$")
# name@15.plist, name@15.rb, name@15.json, name@15.log (a versioned Homebrew formula's files)
# and name@project.iam (a Cloud SQL IAM user): the whole domain, so a real address with one of
# these appended still counts.
NOT_A_DOMAIN = re.compile(r"^(?:\d[\d.]*\.(?:plist|rb|json|log)|[a-z][a-z0-9-]*\.iam)$")
trusted_hosts = [h for h in re.split(r"[,\s]+", sys.argv[5]) if h]
trusted_tools = [t for t in re.split(r"[,\s]+", sys.argv[6]) if t]
SCRIPT = re.compile(r"script|eval", re.I)
PAGE_KEYS = {"url", "urls", "href"}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
SCRATCH = re.compile(r"^/(?:private/)?tmp/claude-[^/]+/(?:[^/]+/)*scratchpad/")
SSH_LOGIN = re.compile(r"(?<![\w.-])(?:ssh|mosh|sftp)(?:\s+-[\w-]+(?:\s+[^\s-]\S*)?)*\s+([\w.-]+@[\w.-]+)")
COPY_SEGMENT = re.compile(r"(?<![\w.-])(?:scp|rsync)\b[^\n|;&]*")
COPY_LOGIN = re.compile(r"(?<![\w.-])([\w.-]+@[\w.-]+):")
URL = re.compile(r"\b[a-z][a-z0-9+.-]*://", re.I)
URL_HOST = re.compile(r"\b[a-z][a-z0-9+.-]*://([^/\s\"':?#]+)", re.I)
URL_FULL = re.compile(r"\b[a-z][a-z0-9+.-]*://\S*", re.I)
VISIBLE = re.compile(r"(?<![\w.-])(?:curl|wget|xh|http|https|httpie)(?![\w.-])", re.I)
# Libraries and API clients that send; shared by the Bash and file-write checks.
LIBRARIES = (
    r"requests\.|httpx|urllib|aiohttp|http\.client|smtplib|ftplib|fetch\(|axios|\bgot\(|https?\.(?:get|request)\("
    r"|Net::HTTP|Faraday|HTTParty|open-uri|URI\.open|URLSession|\bLWP\b|HTTP::Tiny|curl_init|curl_setopt"
    r"|file_get_contents\(\s*['\"]https?|Entrez|pyalex|habanero|crossref|unpaywall|nominatim|geopy"
    r"|set_identity|edgar"
)
UNSEEN = re.compile(
    r"(?<![\w.-])(?:aria2c|lynx|w3m|links|nc|ncat|socat|telnet|ssh|scp|sftp|rsync|mosh|kubectl"
    r"|aws|gcloud|az|psql|mysql|mongosh|redis-cli|mail|mailx|msmtp|sendmail|swaks|himalaya"
    r"|send-email|gh|glab|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)(?![\w.-])|" + LIBRARIES,
    re.I,
)
REDIRECTS = re.compile(r"(?<![\w-])(?:-[a-zA-Z]*L[a-zA-Z]*|--location(?:-trusted)?)(?![\w-])|(?<![\w.-])wget(?![\w.-])")
# The whole host only: localhost.run or 127.0.0.1.example.net is somewhere else.
LOCAL = re.compile(
    r"(?:\b[a-z][a-z0-9+.-]*://)?(?<![\w.-])(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(?![\w.-])(?::\d+)?", re.I
)
HOST = re.compile(
    r"(?<![\w@./-])(?:(?:[a-z0-9-]+\.)+[a-z]{2,}|\d{1,3}(?:\.\d{1,3}){3})(?::\d+)?(?=[/?#\s\"';&|)]|$)", re.I
)
# Code that sends, or signs a request with a contact address.
SENDS = re.compile(
    r"""user.?agent|(?<!\w)ua\s*[:=]|(?<![\w.-])(?:curl|wget)(?![\w.-])|[?&](?:email|mailto)="""
    r"""|contact["']?\s*[:=]\s*[("'\s]*[^\n"'@]{0,40}@|"""
    r"""(?:from|import)\s+requests\b|\bhttp\.(?:Get|Post|NewRequest)\b|send_?e?mail|nodemailer|\bresend\b|boto3|"""
    + LIBRARIES,
    re.I,
)
SHELL = re.compile(r"\.(?:sh|bash|zsh|fish|command)$", re.I)
RUNS = re.compile(UNSEEN.pattern + r"|socket|subprocess|os\.system|page\.(?:fill|type|goto)", re.I)
PROSE = re.compile(r"\.(?:md|markdown|txt|rst|html?|erb|haml|slim|liquid|eml|csv)$", re.I)
# Settings a script reads its contact address from.
SETTINGS = re.compile(r"(?:^|/)\.env[^/]*$|\.(?:env|ya?ml|toml|ini|cfg|conf|properties|plist|json)$", re.I)
# Package metadata names its authors; it makes no requests.
MANIFEST = re.compile(
    r"(?:^|/)(?:package\.json|pyproject\.toml|setup\.(?:py|cfg)|[^/]*\.gemspec|Cargo\.toml|composer\.json"
    r"|[^/]*\.nuspec|pom\.xml|CODEOWNERS|\.mailmap|AUTHORS(?:\.\w+)?|MAINTAINERS(?:\.\w+)?|CITATION\.cff)$"
)


# A User-Agent or HTTP From header never carries an address, allowed or not: a hard block.
# HEADER_NAMES finds a User-Agent by name when a value follows it (not "User-Agents with …" in
# a sentence); HEADER_FLAGS finds curl -A, wget -U and HTTP From
# forms (a mailer's from: or an email draft's From: line is not one).
HEADER_NAMES = re.compile(r"(?:user[-_ ]?agent|(?<![\w-])ua)(?=\s*[\"']?\s*[:=(]|\s+[\"'])", re.I)
HEADER_FLAGS = re.compile(
    r"(?<![\w.-])(?:curl\b[^\n|;&]*?\s-A|wget\b[^\n|;&]*?\s-U)\s|-H\s*[\"']?From:|--header[= ][\"']?From:|[\"']From[\"']\s*:"
)


def header_value(text, at):
    """The value a header name or flag at `at` sets: a quoted string, a parenthesised (perhaps
    multi-line) constant, or the rest of the line up to a quote."""
    rest = text[at : at + 400]
    i = re.match(r"""['"]?\s*[:=]?\s*""", rest).end()
    if rest[i : i + 1] == "(":
        depth = 0
        for j, ch in enumerate(rest[i:], i):
            depth += (ch == "(") - (ch == ")")
            if depth == 0:
                return rest[i : j + 1]
        return rest[i:]
    quoted = re.match(r"""f?(["'])(.*?)\1""", rest[i:], re.S)
    return quoted.group(0) if quoted else re.split(r"""["'\n]""", rest[i:])[0]


def header_values(text):
    return [header_value(text, token.end()) for pattern in (HEADER_NAMES, HEADER_FLAGS) for token in pattern.finditer(text)]


def in_headers(values):
    """Addresses set as a User-Agent or HTTP From header value; placeholders and noreply aside."""
    out = []
    for value in values:
        for m in EMAIL.finditer(value):
            address = m.group(0).replace("%40", "@").lower()
            local, _, domain = address.rpartition("@")
            if (
                RESERVED.search(domain)
                or UNIT.search(domain)
                or NOT_A_DOMAIN.search(domain)
                or local.startswith(("noreply", "no-reply"))
            ):
                continue
            if address not in out:
                out.append(address)
    return out


def private_terms():
    """The person's name, user name, domain...: DEV_HOOKS_PRIVATE_TERMS (comma-separated), else
    the global git user.name."""
    raw = sys.argv[4]
    if not raw.strip():
        try:
            raw = subprocess.run(
                ["git", "config", "--global", "user.name"], capture_output=True, text=True, timeout=5
            ).stdout
        except (OSError, subprocess.SubprocessError):
            raw = ""
    return [term.strip() for term in raw.split(",") if len(term.strip()) >= 3]


def readable(text):
    """Percent-decoded text with each URL's user name and password dropped (the name kept apart
    only when it is itself an address), so neither reads as user@host."""
    return unquote(URL_USERINFO.sub(lambda m: " " + m.group(2) + " " + m.group(1), text))


def counted(raw):
    """The addresses that count, lowercased, in order, once each."""
    out = []
    for found in raw:
        address = found.replace("%40", "@").lower()
        local, _, domain = address.rpartition("@")
        if (
            any(entry.fullmatch(address) for entry in allowed)
            or RESERVED.search(domain)
            or UNIT.search(domain)
            or NON_PERSON.search(domain)
            or NOT_A_DOMAIN.search(domain)
            or local == "git"
            or local.startswith(("noreply", "no-reply"))
            or domain.endswith("noreply.github.com")
        ):
            continue
        if address not in out:
            out.append(address)
    return out


def addresses(text, skip=()):
    return counted(m.group(0) for m in EMAIL.finditer(text) if m.start() not in skip)


def bash(text):
    logins = {m.start(1) for m in SSH_LOGIN.finditer(text)}
    for segment in COPY_SEGMENT.finditer(text):
        logins |= {segment.start() + m.start(1) for m in COPY_LOGIN.finditer(segment.group(0))}
    found = addresses(text, logins)
    if not found or not (URL.search(text) or VISIBLE.search(text) or UNSEEN.search(text)):
        return None
    remote = LOCAL.sub(" ", text)
    if remote != text and not (URL.search(remote) or UNSEEN.search(remote) or HOST.search(remote)):
        return None  # every target is this machine
    destination = None
    if not (UNSEEN.search(remote) or REDIRECTS.search(remote) or re.search(r"\bxargs\b|\$[{(\w]|`", remote)):
        hosts = {m.group(1).lower() for m in URL_HOST.finditer(remote)}
        hosts |= {m.group(0).split(":")[0].lower() for m in HOST.finditer(URL_FULL.sub(" ", remote))}
        destination = "hosts: " + " ".join(sorted(hosts)) if hosts else None
    return found, "This command sends {} over the network, where the receiving site keeps a copy in its logs.", destination


def on_disk(path):
    """The file an edit changes, as it is now; empty when there is none to read."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return readable(fh.read(2_000_000))
    except (OSError, ValueError):
        return ""


def written(path, text, adds_header, replaces):
    """What to ask about a file edit, and whether to leave Claude a note instead."""
    prose = PROSE.search(path) or MANIFEST.search(path)
    if prose:
        text = "\n".join(line for line in text.splitlines() if SENDS.search(line))
    else:
        test = is_test_path(path)
        scratch = SCRATCH.search(path) and "/../" not in path
        runs = scratch or SHELL.search(path)
        # A Write replaces the file, so what it held before no longer counts.
        before = "" if test or replaces or not (adds_header or addresses(text)) else on_disk(path)
        whole = text + "\n" + before
        if adds_header:
            text = whole
        elif SETTINGS.search(path) and not test and not scratch:
            pass  # every address asks
        elif not SENDS.search(whole) and not (runs and RUNS.search(whole)):
            return None, bool(addresses(text)) and not scratch
    found = addresses(text)
    what = "This edit writes {} into a file, from where the code or page can send it out."
    return ((found, what, "file: " + path if path else None) if found else None), False


def matches(value, globs):
    """`*` is the only wildcard, so a `[` or `?` in a glob is taken literally."""
    return any(re.fullmatch(re.escape(g).replace(r"\*", ".*"), value, re.I) for g in globs)


def pairs(node):
    """Every (key, value) in nested arguments."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield key, value
            yield from pairs(value)
    elif isinstance(node, list):
        for item in node:
            yield from pairs(item)


def trusted_page(url):
    # A browser reads "\" as "/" and drops whitespace, so urlparse's host is not the browser's.
    if not isinstance(url, str) or re.search(r"[\\\s]", url):
        return False
    try:
        parts = urlparse(url if "://" in url else "//" + url)
        host = parts.hostname or ""
    except ValueError:
        return False
    if parts.scheme not in ("", "http", "https"):
        return False
    if host in LOCAL_HOSTS:
        return True
    return parts.scheme != "http" and bool(re.fullmatch(r"[a-z0-9.-]+", host)) and matches(host, trusted_hosts)


def on_trusted_pages(tool, args):
    """A `navigate` call, or a batch of actions that starts with one, whose every page is this
    machine or a trusted host, in one tab, running no script."""
    steps = args.get("actions")
    if isinstance(steps, list):
        if not steps or not all(isinstance(step, dict) for step in steps) or steps[0].get("name") != "navigate":
            return False
    elif tool.rsplit("__", 1)[-1] == "navigate":
        steps = [{"name": "navigate", "input": args}]
    else:
        return False
    tabs = {json.dumps((step.get("input") or {}).get("tabId")) for step in steps if isinstance(step.get("input"), dict)}
    if len(tabs) > 1 or any(SCRIPT.search(str(step.get("name"))) for step in steps):
        return False
    urls = [value for key, value in pairs(args) if key.lower() in PAGE_KEYS]
    return bool(urls) and all(trusted_page(url) for url in urls)


headers = []
note = False
if tool == "Bash":
    command = SIGN_IN.sub(lambda m: m.group(0)[: m.start("addr") - m.start()], args.get("command") or "")
    text = readable(GIT_IDENTITY.sub(" ", command)).replace("file://", " ")
    headers = header_values(text)
    allowed = [] if headers else allowed  # a variable can carry an allowed address into the header
    result = bash(text)
elif tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
    parts = [args.get(k) for k in ("content", "new_string", "new_source")]
    parts += [e.get("new_string") for e in args.get("edits") or [] if isinstance(e, dict)]
    text = readable("\n".join(p for p in parts if isinstance(p, str)))
    headers = header_values(text)
    allowed = [] if headers else allowed
    result, note = written(args.get("file_path") or args.get("notebook_path") or "", text, bool(headers), tool == "Write")
elif tool == "WebFetch":
    url = args.get("url") or ""
    found = addresses(readable(url))
    host = urlparse(url).hostname
    result = (found, "This fetch puts {} in the URL it requests.", "hosts: " + host if host else None) if found else None
elif tool == "WebSearch":
    found = addresses(readable(args.get("query") or ""))
    result = (found, "This search sends {} to the search provider.", "web search") if found else None
elif tool.startswith("mcp__") and not matches(tool, trusted_tools) and not on_trusted_pages(tool, args):
    found = addresses(readable(json.dumps(args, ensure_ascii=False)))
    result = (found, "This call hands {} to the " + tool + " service.", "mcp: " + tool) if found else None
else:
    result = None

blocked = in_headers(headers)
personal = []
if headers and not blocked:
    personal = [term for term in private_terms() if any(term.lower() in value.lower() for value in headers)]
if blocked:
    print(
        "deny\nBLOCKED: dev-hooks guard — no email address goes in a User-Agent or From header, not even an "
        f"allowed one: {', '.join(blocked)}. Use a header with no personal details: no name, user name, "
        "email, domain or project URL of the person (a tool's default, or a neutral name such as "
        "`research-script/1.0`). If an API refuses requests without a contact, stop and ask the person."
    )
elif personal or result:
    parts = []
    if personal:
        # A personal detail asks every time, so it never rides on a session-wide Allow.
        parts.append(
            f"This puts personal details ({', '.join(personal)}) in a User-Agent or From header, where "
            "every site it reaches logs them. Allow only if you agreed to that."
        )
    if result:
        found, what, destination = result
        noun = "an email address" if len(found) == 1 else "email addresses"
        parts.append(
            f"{what.format(noun)} {MARK}{', '.join(found)}. "
            "Allow only if you asked for this; if a site needs a contact address, use an allowed one."
        )
    destination = None if personal or not result else result[2]
    print("ask\n" + " ".join(parts) + (f" {DEST_MARK}{destination}" if destination else ""))
elif note:
    print("note\n" + (payload.get("agent_id") or ""))
PYEOF
) || REASON=failed
case "$REASON" in
  # ask, not deny: every Write of code with a decorator or @ivar reaches this step
  failed) reminder_emit_decision ask "dev-hooks guard — please confirm: the email check could not run (its python3 step failed), so it cannot tell whether this call sends an email address or personal details. Allow only if you know it sends none, then fix the guard: \`bash $0 < payload.json\` shows the error." ;;
  deny$'\n'*) reminder_emit_decision deny "${REASON#*$'\n'}" ;;
  note*)
    reminder_fire_once private-email-guard-note "${REASON#note$'\n'}" || exit 0
    reminder_emit "This file now holds an email address outside the allowed list. If it is made up or test data, use a placeholder (name@example.com, .org or .net)${DEV_HOOKS_ALLOWED_EMAILS:+ or an allowed test address ($DEV_HOOKS_ALLOWED_EMAILS)} instead, never a real person's address. Leave it if the code needs that real address." PreToolUse
    ;;
  ask$'\n'*) reminder_emit_decision ask "dev-hooks guard — please confirm: ${REASON#*$'\n'}" ;;
esac
