"""
AI Problem Curator for VNOJ
Powered by Gemini 3.7 Flash via api.adtwalf.io.vn
Separates classification and markdown beautification for 100% reliability
"""
import os
import re
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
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

def call_ai_raw(prompt):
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
        print(f"Lỗi AI: {e}")
        return None

def process_problem(prob_id):
    try:
        p = Problem.objects.get(id=prob_id)
        if not p.description or len(p.description.strip()) < 10:
            return False

        prompt = f"""Bạn là chuyên gia biên tập đề thi VNOI / HSG Quốc Gia.
Hãy thực hiện 2 nhiệm vụ cho bài toán sau:
Mã bài: {p.code}
Tên bài: {p.name}
Nội dung đề bài hiện tại:
{p.description}

Danh sách các dạng bài:
{TYPES_LIST_STR}

BẮT BUỘC TRẢ VỀ THEO CẤU TRÚC 2 PHẦN NHƯ SAU:
===DANG_BAI===
[Điền 1 mã dạng bài phù hợp nhất từ danh sách trên, ví dụ: ctrn hoặc 2 hoặc mmc hoặc hsg]
===MARKDOWN===
[Toàn bộ nội dung đề bài đã được làm đẹp chuẩn Markdown phân cấp: Tiêu đề bài #, ## Dữ liệu vào, ## Giới hạn, ## Dữ liệu ra, ### Ví dụ vào, ### Ví dụ ra, công thức LaTeX $...$]
"""
        reply = call_ai_raw(prompt)
        if not reply or "===MARKDOWN===" not in reply:
            return False

        parts = reply.split("===MARKDOWN===")
        header_part = parts[0]
        markdown_part = parts[1].strip()

        # Extract type
        t_code = ""
        if "===DANG_BAI===" in header_part:
            raw_t = header_part.split("===DANG_BAI===")[1].strip()
            # Clean type code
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
        with open("/site/ai_curator.log", "a", encoding="utf-8") as lf:
            lf.write(f"[AI THÀNH CÔNG] {p.code} ({p.name}) -> Dạng: {t_code or 'giữ nguyên'}\n")
        print(f"[AI THÀNH CÔNG] {p.code} ({p.name}) -> Dạng: {t_code or 'giữ nguyên'}")
        return True
    except Exception as e:
        print(f"Lỗi {prob_id}: {e}")
        return False

def run_curator(start=0, count=50, max_workers=3):
    prob_ids = list(Problem.objects.values_list("id", flat=True)[start:start+count])
    print(f"Bắt đầu AI chuẩn hóa từ bài {start} đến {start+count} ({len(prob_ids)} bài)...")
    success = 0
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futures = {ex.submit(process_problem, pid): pid for pid in prob_ids}
        for f in as_completed(futures):
            if f.result():
                success += 1
    print(f"=== ĐÃ XỬ LÝ XONG: {success}/{len(prob_ids)} bài ===")
