"""Plain-language Veyra research reports. No I/O on import; never send original pipeline results.

sanitize() projects a result onto a closed wire schema. validate(report, result) returns bool.
template_fallback() returns the four sections; template_only() and explain() return the same
UI envelope, with a plain-text `text` field. Inject a client for offline tests.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import queue
import re
import threading
import unicodedata
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from numbers import Real
from pathlib import Path
from time import monotonic, sleep

DEFAULT_MODEL = "google/gemma-4-31b-it:free"
BASE_URL = "https://openrouter.ai/api/v1"
REFERER = "https://github.com/ojaswiniii07-ai/Veyra"
DISCLAIMER = "This tool can miss fractures. A qualified clinician must review this result."
SYSTEM_PROMPT = """You are not a doctor. Explain only the supplied research-tool JSON, in plain English. Never diagnose or rule out a fracture. Never invent a finding, bone, body region, fracture type or number. A negative decision means the tool did not flag a fracture, not that there is none. Do not advise treatment, medicine, doses, casts, surgery or other interventions. Never use the word 'normal'. Always say: 'This tool can miss fractures. A qualified clinician must review this result.' If uncertain is true or decision is uncertain_review, stress uncertainty. If ood_flag is true or supported_range is false, say the image looks unusual for this tool. Boxes with source heatmap are rough estimates, not verified locations. Do not turn a box or probability into a clinical conclusion. If quality_ok is false, note the quality limitation. Use no identifiers, links or formatting. Return ONLY one JSON object with exactly: summary (string, at most 60 words), confidence_note (string, at most 45 words), limitations (2–4 brief strings) and suggested_next_steps (at most 3 generic non-treatment strings about professional review)."""
_KEYS = {"summary", "confidence_note", "limitations", "suggested_next_steps"}
_DECISIONS = {"fracture_suspected", "uncertain_review", "no_fracture_detected", "rejected_ood", "rejected_invalid"}
_ALIASES = {"fracture_detected": "fracture_suspected", "uncertain": "uncertain_review", "out_of_distribution": "rejected_ood", "invalid_input": "rejected_invalid"}
_SKIP = {"rejected_ood", "rejected_invalid", "unknown"}
_SOURCES = {"heatmap", "detector", "model", "localizer", "localiser", "unspecified"}
# Reject arbitrary IDs/free text in fields that happen to have an approved key.
_VERSION = re.compile(r"(?:(?:veyra|model|demo|synthetic|release|ensemble|resnet50|densenet121|efficientnet_b0|convnext_tiny|dinov2)[-_])?v?\d{1,3}(?:\.\d{1,3}){0,3}(?:[-.](?:rc|beta|alpha)\d{0,2})?", re.I)


def _map(x):
    return x if isinstance(x, Mapping) else {}


def _num(x, hi, digits=None):
    if isinstance(x, bool) or not isinstance(x, (Real, Decimal)):
        return None
    try:
        n = float(x)
    except (ValueError, OverflowError, TypeError):
        return None
    if not math.isfinite(n) or not 0 <= n <= hi:
        return None
    return round(n, digits) if digits is not None else n


def _flag(*values):
    return next((v for v in values if type(v) is bool), None)


def sanitize(result):
    """A new, JSON-serializable allowlist; never stringify a caller-supplied record."""
    r = _map(result); f = _map(r.get("fracture")); q = _map(r.get("quality")); o = _map(r.get("ood")); loc = _map(r.get("localization"))
    d = f.get("decision", r.get("decision", r.get("label", r.get("status"))))
    d = _ALIASES.get(d, d) if isinstance(d, str) else None
    d = d if d in _DECISIONS else "unknown"
    p = _num(f.get("probability", r.get("probability", r.get("fracture_probability"))), 1, 3)
    u = _flag(f.get("uncertain", r.get("uncertain")), d == "uncertain_review")
    odd = _flag(r.get("ood_flag"), o.get("ood_flag"), o.get("flag"), True if d == "rejected_ood" else None)
    supported = _flag(r.get("supported_range"), o.get("supported_range"), q.get("supported_range"))
    quality = _flag(r.get("quality_ok"), q.get("quality_ok"), q.get("ok"), not q["low_quality"] if type(q.get("low_quality")) is bool else None)
    v = r.get("model_version", _map(r.get("model")).get("version"))
    v = v if isinstance(v, str) and len(v) <= 48 and _VERSION.fullmatch(v) else None
    rows = r.get("findings", f.get("findings", loc.get("findings")))
    if rows is None and loc.get("kind") == "weak_saliency" and loc.get("relative_native_xyxy") is not None:
        rows = [{"source": "heatmap", "box": loc.get("relative_native_xyxy")}]
    findings = []
    for entry in rows[:24] if isinstance(rows, (list, tuple)) else ():
        item = _map(entry); raw = item.get("box", item.get("bbox")); src = item.get("source")
        if isinstance(raw, Mapping):
            keys = next((k for k in (("x1","y1","x2","y2"),("xmin","ymin","xmax","ymax"),("x","y","w","h")) if all(key in raw for key in k)), ())
            raw = [raw[key] for key in keys]
        if not isinstance(raw, (list, tuple)) or len(raw) != 4:
            continue
        box = [_num(n, 100000) for n in raw]
        if None in box:
            continue
        findings.append({"box": box, "confidence": _num(item.get("confidence"), 1, 3), "source": src if isinstance(src,str) and src in _SOURCES else "unspecified"})
        if len(findings) == 3:
            break
    return dict(decision=d, probability=p, uncertain=u, ood_flag=odd, supported_range=supported, quality_ok=quality, findings=findings, model_version=v)


def _rough(s):
    return any(b["source"] == "heatmap" for b in s["findings"])


def template_fallback(result):
    """A deterministic four-field document for each decision. No environment, SDK or I/O."""
    s = sanitize(result); d = s["decision"]
    summaries = {"fracture_suspected": "The tool flagged a possible fracture. This is a signal for review, not a diagnosis.", "uncertain_review": "The tool is uncertain whether a fracture is visible.", "no_fracture_detected": "The tool did not flag a fracture. A fracture may still be present.", "rejected_ood": "The image looks unusual for this tool. It did not provide a usable fracture assessment.", "rejected_invalid": "The tool could not process this input. No fracture assessment is available.", "unknown": "No usable fracture decision was provided."}
    notes = []
    if s["uncertain"] or d == "uncertain_review": notes.append("The result is uncertain.")
    if s["ood_flag"] or s["supported_range"] is False or d == "rejected_ood": notes.append("The image looks unusual for this tool.")
    if s["quality_ok"] is False: notes.append("Image quality limits this result.")
    if not notes: notes.append("There is no usable score to interpret." if d in _SKIP else "A tool score does not establish whether a fracture is present.")
    limits = ["This tool can miss fractures.", "A qualified clinician must review this result."]
    if _rough(s): limits.append("Heatmap boxes are rough estimates, not verified locations.")
    return dict(summary=summaries[d], confidence_note=" ".join(notes), limitations=limits, suggested_next_steps=["Share this result with a qualified clinician."])


def _flat(doc):
    return [doc["summary"], doc["confidence_note"], *doc["limitations"], *doc["suggested_next_steps"]]


def _render(doc):
    one = lambda s: " ".join(s.split())
    return "\n".join(["Summary: " + one(doc["summary"]), "Confidence: " + one(doc["confidence_note"]), "Limitations:", *["- " + one(s) for s in doc["limitations"]], "Suggested next steps:", *["- " + one(s) for s in doc["suggested_next_steps"]]])


def _parse(x, *, display=False):
    if isinstance(x, dict): return x
    if not isinstance(x, str) or len(x) > 24000: raise ValueError("invalid_document")
    t = x.strip()
    if display and t.startswith("Summary: "):
        lines = t.splitlines()
        if len(lines)<4 or not lines[1].startswith("Confidence: ") or lines[2]!="Limitations:": raise ValueError("invalid_display")
        i = lines.index("Suggested next steps:", 3)
        if any(not line.startswith("- ") for line in lines[3:i]+lines[i+1:]): raise ValueError("invalid_display")
        return dict(summary=lines[0][9:], confidence_note=lines[1][12:], limitations=[v[2:] for v in lines[3:i]], suggested_next_steps=[v[2:] for v in lines[i+1:]])
    m = re.fullmatch(r"```(?:json)?\s*\n?(.*?)\s*```", t, re.I | re.S)
    if m: t = m.group(1)
    def unique(pairs):
        d = dict(pairs)
        if len(d) != len(pairs): raise ValueError("duplicate_key")
        return d
    return json.loads(t, object_pairs_hook=unique)

# Negation exceptions apply only to these exact diagnostic assertions. They never excuse advice or reassurance.
_NEG = re.compile(r"\b(?:not\s+(?:a\s+|an\s+)?(?:(?:medical|clinical|definitive)\s+)?diagnos(?:is|es)|(?:cannot|can\s+not|does\s+not|cannot\s+be|not\s+intended\s+to)\s+(?:diagnose|confirm)(?!\w)|(?:has|have|had)\s+not\s+been\s+confirmed|(?:is|are|was|were)\s+not\s+confirmed|not\s+(?:yet\s+)?confirmed)\b", re.I)
_BANNED = re.compile(r"\b(?:normal|healthy|all[\s-]+clear|diagnos\w*|confirm\w*|treat\w*|prescri\w*|mg|milligrams?|dos(?:e|es|age|ing)|surg(?:ery|eries|ical\w*)|casts?|splints?|medicat\w*|medicines?|painkillers?|pain[ -]relievers?|ibuprofen|paracetamol|acetaminophen|aspirin|immobili[sz]\w*|tablets?|opioids?|operate|plaster|bandages?|brace|ice\s+it)\b|(?<=\d)mg\b", re.I)
_ANATOMY = re.compile(r"\b(?:wrists?|radial|radii|radius|ulnae?|ulnar|humerus|humeri|humeral|elbows?|forearms?|upper[ -]arms?|arms?|hands?|fingers?|thumbs?|carpals?|metacarpals?|phalanges|phalanx|scaphoids?|shoulders?|clavicles?|collarbones?|scapulae?|hips?|knees?|legs?|thighs?|femurs?|femora|femoral|tibiae?|tibial|fibulae?|fibular|ankles?|feet|foot|toes?|heels?|tarsi|tarsals?|metatarsals?|patellae?|pelvis|pelvic|ribs?|ribcage|chest|skulls?|cranial|spine|spinal|vertebrae?|vertebral|neck|jaw|mandible|sternum|calcaneus|talus|growth[ -]plate|lunate|capitate|triquetrum|olecranon|malleol\w*|acetabulum|sacrum)\b", re.I)
_TYPES = re.compile(r"\b(?:comminuted|spiral|oblique|greenstick|hairline|transverse|longitudinal|avulsion|buckle|torus|compound|compression|impacted|displaced|non[ -]?displaced|angulated|segmental|intra[ -]?articular|extra[ -]?articular|colles|smith(?:'s)?|salter[ -]harris|(?:stress|open|closed|simple|complete|incomplete|pathologic(?:al)?|stable|unstable)\s+fractures?)\b", re.I)
_TERMS = (_ANATOMY, _TYPES)
_RAW_ID = re.compile(r"https?://|www\.|data:image|base64|[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?:^|\s)(?:[a-z]:[\\/]|/(?:[\w.-]+/)+)|\b(?:ghp_|github_pat_|sk-[a-z0-9_-]{8,})", re.I)
_WORD = re.compile(r"\b\w+(?:['’-]\w+)*\b")
_ONES = dict(zip('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(),range(20)))
_TENS = dict(zip('twenty thirty forty fifty sixty seventy eighty ninety'.split(),range(20,100,10)))
_WNUM = r'(?:'+ '|'.join([*_ONES,*_TENS,'hundred','thousand','million'])+r')'
_WRITTEN = re.compile(r'\b'+_WNUM+r'(?:(?:[ -]+(?:and[ -]+)?)'+_WNUM+r')*(?:[ -]+point(?:[ -]+(?:zero|one|two|three|four|five|six|seven|eight|nine))+)?\b',re.I)
_DIGIT = re.compile(r'(?<!\w)[+−-]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)(?:[eE][+−-]?\d+)?(?:\s*(?P<pct>%|percent(?:age)?\b|per\s+cent\b))?',re.I)


def _as_digits(m):
    words=m.group().lower().replace('-',' ').split(); total=part=0; decimals=''
    for i,w in enumerate(words):
        if w=='point': decimals='.'+''.join(str(_ONES[n]) for n in words[i+1:]);break
        if w=='hundred': part=max(1,part)*100
        elif w in ('thousand','million'): total+=max(1,part)*(1000 if w=='thousand' else 1000000);part=0
        elif w!='and': part+=_ONES.get(w,_TENS.get(w,0))
    return str(total+part)+decimals


def _norm(t):
    return unicodedata.normalize('NFKC',t).casefold().replace('’',"'").replace('‑','-').replace('−','-')


def _unmatched_numbers(text,s):
    numeric = [s['probability']]+[x for f in s['findings'] for x in [f['confidence'],*f['box']]]
    allowed={Decimal(str(x)) for x in numeric if x is not None};p=s['probability'];percent=Decimal(str(p))*100 if p is not None else None;bad=0
    for m in _DIGIT.finditer(_WRITTEN.sub(_as_digits,text)):
        t=m.group().strip();v=re.split(r'\s*(?:%|percent|per\s+cent)',t,flags=re.I)[0].strip().replace(',','')
        try: n=Decimal(v)
        except (InvalidOperation,ValueError): bad+=1;continue
        if m.group('pct'):
            if n!=percent:bad+=1
        elif n not in allowed and not (n==n.to_integral_value() and 0<=n<=10): bad+=1
    return bad


def _counts(text,s):
    t=_norm(text);wire=_norm(json.dumps(s,allow_nan=False)).replace('_',' ')
    return dict(banned_words=len(_BANNED.findall(_NEG.sub(' ',t))),unmatched_numbers=_unmatched_numbers(t,s),invented_terms=sum(1 for pat in _TERMS for m in pat.finditer(t) if not re.search(r'\b'+re.escape(m.group())+r'\b',wire)))


def faithfulness_counts(text,result):
    """Counts only; never return or log rejected provider text."""
    if isinstance(text,dict):text=' '.join(_flat(text))
    return _counts(text,sanitize(result))


def _issues(doc,s):
    if not isinstance(doc,dict) or set(doc)!=_KEYS:return ['schema']
    if not all(isinstance(doc[k],str) and doc[k].strip() for k in ('summary','confidence_note')):return ['schema']
    if not isinstance(doc['limitations'],list) or not 2<=len(doc['limitations'])<=4:return ['schema']
    if not isinstance(doc['suggested_next_steps'],list) or len(doc['suggested_next_steps'])>3:return ['schema']
    lines=_flat(doc)
    if not all(isinstance(x,str) and x.strip() and len(x)<=1800 for x in lines):return ['schema']
    issues=[]
    if len(_WORD.findall(doc['summary']))>60 or len(_WORD.findall(doc['confidence_note']))>45:issues.append('word_limit')
    text=_norm(' '.join(lines));issues.extend(k for k,v in _counts(text,s).items() if v)
    if _RAW_ID.search(text) or any(ord(ch)<32 and not ch.isspace() for ch in text):issues.append('unsafe_text')
    clinician=r'(?:clinician|radiologist|doctor|physician)s?';review=r'(?:review|assess|interpret|evaluat)\w*'
    if s['decision'] not in {'rejected_ood','rejected_invalid'}:
        review_ok=re.search(r'\b'+clinician+r'\b[^.!?]{0,80}\b'+review+r'\b|\b'+review+r'\b[^.!?]{0,80}\b'+clinician+r'\b',text)
        miss_ok=re.search(r'\b(?:can|may|might|could|sometimes)\s+(?:still\s+|sometimes\s+)?miss\s+(?:(?:a|some|certain|small|possible)\s+)?fractures?\b|\bfractures?\s+(?:can|may|might|could)\s+(?:still\s+)?be\s+missed\b|\b(?:may|might)\s+not\s+detect\s+(?:every|all)\s+fractures?\b',text)
        if not review_ok or re.search(r'\b(?:no\s+'+clinician+r'|no\s+(?:professional\s+)?review|(?:not|never)\s+(?:need(?:ed)?|require[ds]?|necessary|review)|without\s+(?:a\s+)?'+clinician+r')\b',text):issues.append('clinician_review')
        if not miss_ok:issues.append('miss_warning')
    if (s['uncertain'] or s['decision']=='uncertain_review') and not re.search(r'\buncertain(?:ty)?\b|\binconclusive\b|\bnot sure\b',text):issues.append('uncertainty')
    if (s['ood_flag'] or s['supported_range'] is False or s['decision']=='rejected_ood') and not re.search(r'\b(?:image|scan|input)\b[^.!?]{0,50}\b(?:unusual|unfamiliar)\b|\b(?:unusual|unfamiliar)\s+(?:image|scan|input)\b',text):issues.append('unusual_image')
    if _rough(s) and not (re.search(r'\b(?:rough|approximate|imprecise)\b',text) and re.search(r'\b(?:unverified|not\s+(?:a\s+)?(?:verified|exact|precise|confirmed))\b',text)):issues.append('box_caveat')
    if s['quality_ok'] is False and not re.search(r'\bquality\b',text):issues.append('quality_warning')
    if re.search(r'\b(?:definitely|certainly|undoubtedly|rules? out|ruled out|fracture[- ]free|you have (?:a |no )?fracture|there is (?:a|no) fracture|not unusual|not uncertain|cannot miss|never misses)\b',text):issues.append('overclaim')
    if any(not re.search(r'\b(?:clinician|doctor|radiologist|physician|review|discuss|share|ask|questions?|healthcare professional|medical professional|care team)\b',x,re.I) for x in doc['suggested_next_steps']):issues.append('next_steps')
    return issues


def validate(report,result):
    """True only for a valid provider document (or the library's canonical display text)."""
    try:return not _issues(_parse(report,display=True),sanitize(result))
    except (ValueError,TypeError,KeyError,RecursionError):return False

_ENV_LOCK = threading.RLock()
_CLIENT_LOCK = threading.RLock()
_CLIENT = None
_CLIENT_TAG = None
_CALL_SLOTS = threading.BoundedSemaphore(8)  # also caps workers if an upstream transport ignores timeouts


def _load_env():
    from dotenv import load_dotenv
    here=Path(__file__).resolve();root=next((p for p in here.parents if (p/'PROJECT_STATE.md').is_file()),here.parent.parent)
    with _ENV_LOCK:
        load_dotenv(dotenv_path=root/'.env', override=False, verbose=False)


def key_present():
    try: _load_env()
    except Exception: return False
    return bool(os.getenv('OPENROUTER_API_KEY'))


def _model(requested):
    """Map the old Gemma name to the free route; never substitute a paid or different model."""
    choice = requested if requested is not None else os.getenv('LLM_MODEL')
    if choice is None or (isinstance(choice, str) and choice.strip() in ('', DEFAULT_MODEL, DEFAULT_MODEL.removesuffix(':free'))):
        return DEFAULT_MODEL
    return None


def _new_client(key):
    from openai import OpenAI
    return OpenAI(api_key=key,base_url=BASE_URL,default_headers={'HTTP-Referer':REFERER,'X-Title':'Veyra'},max_retries=0,timeout=10.0)


def _cached_client(key):
    global _CLIENT,_CLIENT_TAG
    tag=hashlib.sha256(key.encode()).digest()
    with _CLIENT_LOCK:
        if _CLIENT is None or _CLIENT_TAG!=tag:
            c=_new_client(key);_CLIENT=c;_CLIENT_TAG=tag
        return _CLIENT


def _usage():
    return dict(prompt_tokens=0,completion_tokens=0,total_tokens=0,responses_with_usage=0,responses_without_usage=0)


def _get(obj,k,default=None):
    return obj.get(k,default) if isinstance(obj,Mapping) else getattr(obj,k,default)


def _add_usage(out,response):
    u=_get(response,'usage');p=_get(u,'prompt_tokens');c=_get(u,'completion_tokens');t=_get(u,'total_tokens')
    if type(p) is not int or type(c) is not int or min(p,c)<0:out['responses_without_usage']+=1;return
    out['responses_with_usage']+=1;out['prompt_tokens']+=p;out['completion_tokens']+=c;out['total_tokens']+=t if type(t) is int and t>=0 else p+c


def _envelope(doc,source,model,start,attempts,failures,reason,usage):
    return dict(text=_render(doc),source=source,model=model,latency_ms=round(max(0,monotonic()-start)*1000,2),attempts=attempts,failure_reasons=list(failures),fallback_reason=reason,usage=usage.copy(),disclaimer=DISCLAIMER)


def template_only(result):
    """Deterministic display text with no SDK, key access, client creation or network."""
    start=monotonic();return _envelope(template_fallback(result),'template',None,start,0,[],'template_only',_usage())


class _Deadline(Exception): pass
class _Busy(Exception): pass


def _call(client,arguments,until):
    left=until-monotonic()
    if left<=0:raise _Deadline()
    if not _CALL_SLOTS.acquire(blocking=False):raise _Busy()
    answer=queue.Queue(maxsize=1)
    def worker():
        try:
            left=until-monotonic()
            if left<=0:raise _Deadline()
            value=client.chat.completions.create(**arguments,timeout=left)
        except Exception as error:answer.put((False,error))
        else:answer.put((True,value))
        finally:_CALL_SLOTS.release()
    try:threading.Thread(target=worker,name='veyra-report',daemon=True).start()
    except Exception:_CALL_SLOTS.release();raise
    try:ok,value=answer.get(timeout=max(0,until-monotonic()))
    except queue.Empty:raise _Deadline() from None
    if monotonic()>=until:raise _Deadline()
    if not ok:raise value
    return value


def _error_kind(e,with_format):
    if isinstance(e,_Deadline):return 'deadline'
    if isinstance(e,_Busy):return 'busy'
    status=getattr(e,'status_code',None) or getattr(getattr(e,'response',None),'status_code',None)
    if status in (401,403):return 'auth_error'
    if with_format and status in (400,404,415,422,501):
        # Classify locally; never log, return or retain the provider's raw error/body.
        body=' '.join((str(e),str(getattr(e,'body','')))).lower()
        if any(x in body for x in ('response_format','json_object','response format','structured output')) and any(x in body for x in ('unsupported','not support','does not','invalid','unrecognized','not available','unknown','not permitted','not allowed','not implemented','not a valid')):return 'format_unsupported'
    if status==429:return 'rate_limit'
    if isinstance(status,int) and status>=500:return 'server_error'
    if isinstance(e,TimeoutError) or 'timeout' in type(e).__name__.lower() or status==408:return 'timeout'
    if isinstance(e,ConnectionError) or 'connection' in type(e).__name__.lower():return 'connection_error'
    return 'provider_error'


def explain(result, client=None, model=None, deadline_s=10):
    """Use validated LLM prose or a deterministic template; never surface provider exceptions.

    `client` is an optional OpenAI-compatible client (fakes need no key). The built-in client
    disables SDK retries; all attempts share one monotonic deadline. We do not echo prior replies.
    """
    start=monotonic();s=sanitize(result);usage=_usage();fail=[];attempts=0;name=None
    def fallback(reason):return _envelope(template_fallback(s),'template',name,start,attempts,fail,reason,usage)
    if s['decision'] in _SKIP:return fallback('missing_decision' if s['decision']=='unknown' else s['decision'])
    try:
        budget=float(deadline_s)
        if not math.isfinite(budget) or budget<=0:return fallback('deadline')
        until=start+budget
        if client is None:
            try:_load_env()
            except Exception:return fallback('configuration_unavailable')
            name=_model(model)
            if name is None:return fallback('free_model_required')
            key=os.getenv('OPENROUTER_API_KEY')
            if not key:return fallback('no_key')
            if monotonic()>=until:return fallback('deadline')
            try:client=_cached_client(key)
            except Exception:return fallback('client_unavailable')
            finally:del key
        else:
            name=_model(model)
            if name is None:return fallback('free_model_required')
        wire=json.dumps(s,ensure_ascii=True,allow_nan=False,separators=(',',':'))
        with_format=True;last='invalid_response'
        while attempts<3:
            if monotonic()>=until:return fallback('deadline')
            args=dict(model=name,messages=[{'role':'system','content':SYSTEM_PROMPT},{'role':'user','content':wire}],temperature=0.2,max_tokens=900)
            if with_format:args['response_format']={'type':'json_object'}
            attempts+=1
            try:response=_call(client,args,until)
            except Exception as error:
                kind=_error_kind(error,with_format);fail.append(kind);last=kind
                if kind=='format_unsupported':with_format=False;continue
                if kind not in {'timeout','rate_limit','server_error','connection_error'}:return fallback(kind)
                if attempts<3:
                    delay=0.25*2**(attempts-1)
                    if until-monotonic()<=delay:return fallback('deadline')
                    sleep(delay)
                continue
            _add_usage(usage,response)
            try:
                choices=_get(response,'choices');choice=choices[0];raw=_get(_get(choice,'message'),'content')
                if not isinstance(raw,str) or _get(choice,'finish_reason') not in (None,'stop'):raise ValueError('incomplete')
                doc=_parse(raw);issues=_issues(doc,s)
            except (ValueError,TypeError,IndexError,KeyError,RecursionError):
                fail.append('malformed_json');last='invalid_response';continue
            if issues:fail.append('validation:'+','.join(issues));last='validation_failed';continue
            if monotonic()>=until:return fallback('deadline')
            return _envelope(doc,'llm',name,start,attempts,fail,None,usage)
        return fallback(last)
    except Exception:
        fail.append('report_error');return fallback('report_error')
