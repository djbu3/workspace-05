"""Deterministic retrieval of source evidence. Each function takes only an anchor or one action."""
import re
from urllib.parse import urlsplit

CONVERSATION = {"review_comment", "pull_request_review", "issue_comment"}
URL = re.compile(r"https?://[^\s<>\[\]()]+", re.I)
LOCATOR = re.compile(r"(?:discussion_r\d+|issuecomment-\d+|pullrequestreview-\d+|r\d+)", re.I)
WORDS = re.compile(r"[\w]+", re.UNICODE)
ACK = re.compile(r"\b(?:thanks|thank you|got it|understood|acknowledged|good (?:point|catch)|will (?:fix|change|update|address)|i agree)\b",re.I)
ATTEMPT = re.compile(r"\b(?:i(?:['’]ve| have)? (?:tried|attempted|started|reworked|modified|changed|updated|added|removed|replaced|fixed|pushed|implemented)|i(?:['’]m| am) (?:trying|working on)|we (?:tried|attempted|changed|updated|fixed|implemented))\b",re.I)
COMPLETION = re.compile(r"\b(?:(?:i|we)(?:['’]ve| have)? (?:reworked|modified|changed|updated|added|removed|replaced|fixed|pushed|implemented)|(?:fixed|addressed|resolved|changed) (?:in|by) (?:commit\b|[a-f0-9]{7,40}\b|\[link\]))\b",re.I)
CHECK = re.compile(r"\b(?:(?:i|we)(?:['’]ve| have)? (?:verified|retested|re-tested|tested|reproduced|checked)|(?:confirmed|verified) (?:that|the fix))\b",re.I)
PASS = re.compile(r"\b(?:passes|passed|works(?: now| as expected)?|working now|fixed|resolved|correctly|no longer (?:fails|crashes|reproduces)|cannot reproduce|could not reproduce)\b",re.I)
UNRESOLVED = re.compile(r"\b(?:still (?:fails|failing|broken|crashes|missing|reproduces)|not (?:yet )?(?:fixed|resolved|addressed|working)|does(?:n['’]t| not) work|remains (?:broken|unresolved)|reopened)\b",re.I)
HEDGE = re.compile(r"\b(?:should|might|maybe|perhaps|if|would|could you|please|haven['’]t|have not|did not|didn['’]t)\b",re.I)

def locator(value):
    """A direct GitHub comment reference; a plain PR URL identifies no request."""
    try:
        u=urlsplit(value.rstrip(".,;!"))
    except ValueError:
        return None
    if (u.hostname or "").lower() not in {"github.com","www.github.com"}:
        return None
    path=re.fullmatch(r"/([^/]+)/([^/]+)/(?:pull|issues)/(\d+)(?:/files)?/?", u.path,re.I)
    if not path or not LOCATOR.fullmatch(u.fragment):
        return None
    frag=u.fragment.lower()
    if re.fullmatch(r"r\d+",frag):
        frag="discussion_"+frag
    return (path[1].lower(),path[2].lower(),int(path[3]),frag)

def parts(body):
    """Ignore fenced and inline code in semantic cues. Preserve explicitly quoted text separately."""
    own=[]; quotes=[]; block=[]; fence=None
    for line in (body or "").splitlines():
        stripped=line.strip()
        m=re.match(r"^(`{3,}|~{3,})",stripped)
        if m:
            if not fence:
                fence=m[1]
            elif m[1][0]==fence[0] and len(m[1])>=len(fence):
                fence=None
            continue
        if fence:
            continue
        if stripped.startswith(">"):
            block.append(stripped.lstrip("> ").strip())
            continue
        if block:
            quotes.append(" ".join(block));block=[]
        if not line.startswith(("    ","\t")):
            own.append(line)
    if block:
        quotes.append(" ".join(block))
    return "\n".join(own),quotes

def norm(value):
    return " ".join(WORDS.findall(value.casefold()))

def usable_quote(value):
    words=norm(value)
    return words if len(words)>=30 and len(words.split())>=6 else None

def cues(own):
    clean=re.sub(r"`[^`\n]*`"," ",URL.sub("[link]",own))
    sentences=[s.strip() for s in re.split(r"[.!\n]+",clean) if s.strip()]
    declarative=[s for s in sentences if "?" not in s and not HEDGE.search(s)]
    positive=[s for s in declarative if not UNRESOLVED.search(s)]
    return {
        "acknowledgment": any(ACK.search(s) for s in declarative),
        "attempt_statement": any(ATTEMPT.search(s) for s in declarative),
        "revision_claim": any(COMPLETION.search(s) for s in positive),
        "explicit_check_report": any(CHECK.search(s) for s in declarative),
        "positive_check_report": any(CHECK.search(s) and PASS.search(s) for s in positive),
        "check_and_result": any(CHECK.search(s) and (PASS.search(s) or UNRESOLVED.search(s)) for s in declarative),
        "explicit_unresolved": any(UNRESOLVED.search(s) for s in sentences if "?" not in s),
    }
