import re
from judge.models import Problem, ProblemType

def beautify_markdown(text):
    if not text:
        return text
    
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    
    # 1. Standardize headings
    header_patterns = [
        (r'(?i)^\s*(#+\s*)?\*{0,3}\s*(input\s*format|dữ liệu vào|đầu vào|input)\s*\*{0,3}\s*:?', '## Dữ liệu vào'),
        (r'(?i)^\s*(#+\s*)?\*{0,3}\s*(output\s*format|dữ liệu ra|đầu ra|output)\s*\*{0,3}\s*:?', '## Dữ liệu ra'),
        (r'(?i)^\s*(#+\s*)?\*{0,3}\s*(constraints|giới hạn|ràng buộc)\s*\*{0,3}\s*:?', '## Giới hạn'),
        (r'(?i)^\s*(#+\s*)?\*{0,3}\s*(sample\s*input\s*\d*|ví dụ\s*\d*|input\s*ví dụ\s*\d*|input\s*\d*)\s*\*{0,3}\s*:?', '### Ví dụ vào'),
        (r'(?i)^\s*(#+\s*)?\*{0,3}\s*(sample\s*output\s*\d*|output\s*ví dụ\s*\d*|output\s*\d*)\s*\*{0,3}\s*:?', '### Ví dụ ra'),
        (r'(?i)^\s*(#+\s*)?\*{0,3}\s*(explanation|giải thích|chú thích)\s*\*{0,3}\s*:?', '## Giải thích')
    ]
    
    lines = text.split('\n')
    new_lines = []
    for line in lines:
        sline = line.strip()
        matched = False
        for pat, repl in header_patterns:
            if re.match(pat, sline):
                new_lines.append('')
                new_lines.append(repl)
                new_lines.append('')
                matched = True
                break
        if not matched:
            new_lines.append(line)
            
    res = '\n'.join(new_lines)
    res = re.sub(r'\n{3,}', '\n\n', res)
    return res.strip()

# Load types
types = {t.name: t for t in ProblemType.objects.all()}
uncat = types.get("uncategorized")

problems = Problem.objects.all()
updated_count = 0
categorized_count = 0

for p in problems:
    modified = False
    
    # Beautify markdown
    new_desc = beautify_markdown(p.description)
    if new_desc != p.description:
        p.description = new_desc
        modified = True
        updated_count += 1
        
    # Categorization based on code & name
    c = p.code.lower()
    n = (p.name or "").lower()
    
    target_type = None
    if c.startswith("ts10"):
        target_type = types.get("ts10")
    elif c.startswith("hsg") or "hsg" in c or "học sinh giỏi" in n:
        target_type = types.get("Đề HSG TỈNH") or types.get("hsg")
    elif c.startswith("ctrn"):
        target_type = types.get("ctrn")
    elif c.startswith("loop"):
        target_type = types.get("2")
    elif c.startswith("mmc"):
        target_type = types.get("mmc")
    elif c.startswith("str"):
        target_type = types.get("4")
    elif c.startswith("math"):
        target_type = types.get("5")
    elif c.startswith("sxtk"):
        target_type = types.get("6")
    elif c.startswith("mhc"):
        target_type = types.get("7")
    elif c.startswith("sinh"):
        target_type = types.get("9")
    elif c.startswith("queu"):
        target_type = types.get("38") or types.get("20")
    elif c.startswith("stac"):
        target_type = types.get("19")
    elif c.startswith("grap"):
        target_type = types.get("14")
    elif c.startswith("setm"):
        target_type = types.get("22")
    elif c.startswith("vect"):
        target_type = types.get("15")
    elif c.startswith("qtri"):
        target_type = types.get("chondt")
    elif c.startswith("cppro"):
        target_type = types.get("coban")
        
    current_types = list(p.types.all())
    # If currently only has uncategorized and we found a target_type
    if target_type and target_type not in current_types:
        p.types.add(target_type)
        if uncat and uncat in current_types:
            p.types.remove(uncat)
        modified = True
        categorized_count += 1
    elif len(current_types) > 1 and uncat in current_types:
        # If problem already has specific types, clean up 'uncategorized'
        p.types.remove(uncat)
        modified = True

    if modified:
        p.save()

print(f"Hoàn thành làm đẹp {updated_count} bài.")
print(f"Đã phân loại / điền dạng chuẩn cho {categorized_count} bài.")
