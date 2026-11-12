def _split_items(q):
    marks = list(_re_c.finditer(r"\(\s*(\d+)\s*\)|(?:(?<=\s)|^)(\d+)[.)]\s", q))
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(q)
        text = q[m.end():end].strip()
        sent = _re_c.split(r"(?<=[.?!])\s+", text)[0] if text else ""
        if sent:
            out.append((int(m.group(1) or m.group(2)), sent))
    return out
