"""
Single-threaded, rate-limited AI Curator for VNOJ
Avoids queue exhaustion on gemini-web2api
"""
import os
import re
import json
import time
import urllib.request
from judge.models import Problem, ProblemType

API_URL = "http://172.17.0.1:909/v1/chat/completions"
API_KEY = "phanhungai-25112011"
MODEL = "gemini-3.7-flash"

TYPES_MAP = {}
TYPES_DESC = []
for pt in ProblemType.objects.all():
    name = pt.name
    full = pt.full_name or pt.name
    if name != "uncategorized":
        TYPES_MAP[name] = pt
        TYPES_DESC.append(f"{name}: {full}")

TYPES_LIST_STR = "\n".join(TYPES_DESC)

def call_ai(title, code, description):
    prompt = f"""Bạn là chuyên gia biên tập đề thi VNOI / HSG Quốc Gia.
Nhiệm vụ:
1. Chuẩn hóa và làm đẹp Markdown của đề bài sau (giữ nguyên yêu cầu thuật toán, công thức toán LaTeX, hình ảnh, code block):
Mã bài: {code}
Tên bài: {title}
Nội dung đề bài hiện tại:
{description}

Danh sách các dạng bài:
{TYPES_LIST_STR}

BẮT BUỘC TRẢ VỀ THEO CẤU TRÚC 2 PHẦN NHƯ SAU:
===DANG_BAI===
[Điền 1 mã dạng bài phù hợp nhất từ danh sách trên]
===MARKDOWN===
[Toàn bộ nội dung đề bài đã được làm đẹp chuẩn Markdown phân cấp: Tiêu đề bài #, ## Dữ liệu vào, ## Giới hạn, ## Dữ liệu ra, ### Ví dụ vào, ### Ví dụ ra, công thức LaTeX $...$]
"""
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
        "max_tokens": 4096
    }
    req = urllib.request.Request(
        API_URL,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"},
        data=json.dumps(payload).encode("utf-8")
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]
    except Exception as e:
        print(f"[{code}] Lỗi AI: {e}")
        return None

def process_one(p):
    try:
        if not p.description or len(p.description.strip()) < 10:
            return False

        reply = call_ai(p.name, p.code, p.description)
        if not reply or "===MARKDOWN===" not in reply:
            return False

        parts = reply.split("===MARKDOWN===")
        header_part = parts[0]
        markdown_part = parts[1].strip()

        t_code = ""
        if "===DANG_BAI===" in header_part:
            raw_t = header_part.split("===DANG_BAI===")[1].strip()
            for k in TYPES_MAP.keys():
                if k.lower() == raw_t.lower() or f"'{k}'" in raw_t or f'"{k}"' in raw_t:
                    t_code = k
                    break
            if not t_code and raw_t in TYPES_MAP:
                t_code = raw_t

        if markdown_part and len(markdown_part) > 20:
            p.description = markdown_part

        if t_code and t_code in TYPES_MAP:
            p.types.add(TYPES_MAP[t_code])
            uncat = ProblemType.objects.filter(name="uncategorized").first()
            if uncat and p.types.filter(id__gt=1).exists():
                p.types.remove(uncat)

        p.save()
        log_line = f"[AI OK] {p.code} ({p.name}) -> Dạng: {t_code or 'giữ nguyên'}\n"
        with open("/site/ai_curator.log", "a", encoding="utf-8") as lf:
            lf.write(log_line)
        print(log_line.strip())
        return True
    except Exception as e:
        print(f"Error {p.code}: {e}")
        return False

def main():
    problems = list(Problem.objects.all())
    print(f"Bắt đầu xử lý tuần tự {len(problems)} bài...")
    for idx, p in enumerate(problems):
        print(f"[{idx+1}/{len(problems)}] Đang xử lý: {p.code}...")
        process_one(p)
        time.sleep(1.5) # Giãn cách an toàn để không bị nghẽn queue hoặc 503

if __name__ == "__main__":
    main()
