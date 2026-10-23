"""Conservative educational surface repairs; never edit quoted source examples."""
from __future__ import annotations
import re

_QUOTED=re.compile(r'''(```[\s\S]*?```|`[^`\n]*`|"[^"\n]*"|'[^'\n]*'|“[^”\n]*”|‘[^’\n]*’)''')
_NOMINAL=re.compile(r'\badalah(?=\s+(?:seorang|sebuah|sekumpulan|sesuatu|suatu|satu(?:-satunya)?)\b)',re.I)
_BAD_EXAMPLE=re.compile(r'\b(?:salah|tidak betul|tidak gramatis|masih kabur|tidak jelas)\s*:\s*[^.!?\n]*$',re.I)


def polish_educational_answer(question: str,answer: str) -> str:
    """Repair clear classifier predicates and a narrow instrument-attachment frame.

    This is not a general grammar checker. Facts, quotations and administrative
    extracts must not be rewritten through this utility.
    """
    frame=None
    if re.search(r'\b(?:kabur|kekaburan|tafsiran|ambiguiti)\b',question,re.I):
        for quoted in _QUOTED.findall(question):
            text=quoted.strip("'\"“”‘’`").strip()
            match=re.fullmatch(r'([A-Z][\w-]*(?:\s+[A-Z][\w-]*){0,2})\s+(melihat|memerhati|mengintai)\s+([\w -]{1,60}?)\s+dengan\s+([\w -]{1,40})[.!?]?',text)
            if match:
                subject,verb,obj,instrument=(x.strip() for x in match.groups())
                pattern=re.compile(r'\b'+re.escape(subject)+r'\s+'+re.escape(verb)+r'\s+'+re.escape(obj)+r'\s+menggunakan\s+'+re.escape(instrument)+r'\b',re.I)
                frame=(pattern,f'{subject} menggunakan {instrument} untuk {verb} {obj}')
                break
    def edit(text: str) -> str:
        def copula(match: re.Match) -> str:
            if _BAD_EXAMPLE.search(text[max(0,match.start()-100):match.start()]):return match.group(0)
            word=match.group(0)
            return 'IALAH' if word.isupper() else 'Ialah' if word[0].isupper() else 'ialah'
        text=_NOMINAL.sub(copula,text)
        if frame:
            pattern,replacement=frame
            def instrument(match: re.Match) -> str:
                return match.group(0) if _BAD_EXAMPLE.search(text[max(0,match.start()-100):match.start()]) else replacement
            text=pattern.sub(instrument,text)
        return text
    parts=_QUOTED.split(answer)
    return ''.join(part if i%2 else edit(part) for i,part in enumerate(parts))
