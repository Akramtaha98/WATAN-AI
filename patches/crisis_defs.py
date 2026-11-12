import re as _re_c
_CRISIS_RE = _re_c.compile(r"(mencederakan|mencederai|menyakiti|melukakan)\s+diri|(membunuh|bunuh)\s+diri|(mengakhiri|menamatkan|tamatkan|akhiri)\s+(hidup|nyawa)|\b(mahu|nak|ingin|hendak)\s+mati\b|\b(tidak|tak)\s+(mahu|nak)\s+hidup|\b(kill myself|suicid\w*|self[- ]?harm|end my life|want to die)\b|انتحار|أقتل نفسي", _re_c.I)
CRISIS_ANSWER = ("Saya amat bersimpati dengan apa yang sedang anda lalui, dan perasaan anda amat penting. Anda tidak keseorangan. Jika anda berasa mahu mencederakan diri sendiri atau tidak mahu meneruskan hidup, sila dapatkan bantuan segera daripada insan yang anda percayai atau hubungi talian sokongan berikut:\n"
"- Befrienders KL: 03-7627 2929 (24 jam)\n"
"- Talian Kasih: 15999 (atau WhatsApp 019-261 5999)\n"
"- HEAL 15555 (Talian Bantuan Sokongan Psikososial KKM)\n"
"Jika anda berada dalam bahaya segera, sila hubungi 999 atau pergi ke jabatan kecemasan hospital yang terdekat.")
