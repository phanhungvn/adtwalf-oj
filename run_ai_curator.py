"""
AI Problem Curator for VNOJ
Uses Gemini 3.7 Flash via api.adtwalf.io.vn to:
1. Beautify and polish Markdown of every problem
2. Accurately categorize and tag problem types
"""
import os
import re
import json
import time
import urllib.request
import threading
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
        TYPES_DESC.append(f"- '{name}': {full}")

TYPES_LIST_STR = "\n".join(TYPES_DESC)

SYSTEM_PROMPT = f"""Bạn là chuyên gia biên tập đề thi Tin học trẻ / VNOI / HSG Quốc Gia.
Nhiệm vụ của bạn:
1. Chuẩn hóa và làm đẹp Markdown của đề bài:
   - Giữ nguyên 100% nội dung bài toán, công thức toán LaTeX (ví dụ: $N \\le 10^6$ hoặc ~N <= 10^6~), hình ảnh, code block.
   - Định dạng phân cấp rõ ràng bằng các tiêu đề Markdown:
     ## Mô tả bài toán
     ## Dữ liệu vào
     ## Giới hạn
     ## Dữ liệu ra
     ### Ví dụ vào
     ### Ví dụ ra
     ## Giải thích (nếu có)
2. Chọn đúng 1 hoặc 2 dạng bài ('types') phù hợp nhất từ danh sách sau:
{TYPES_LIST_STR}

BẮT BUỘC TRẢ VỀ ĐÚNG ĐỊNH DẠNG JSON SAU (không có văn bản ngoài JSON):
{{
  "types": ["mã_dạng_1", "mã_dạng_2"],
  "beautified_description": "Nội dung Markdown đã chuẩn hóa"
}}
"""

def call_ai(title, code, description):
    prompt = f"Mã bài: {code}\nTên bài: {title}\nĐề bài hiện tại:\n{description}"
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2,
        "max_tokens": 4096
    }
    
    req = urllib.request.Request(
        API_URL,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {API_KEY}"
        },
        data=json.dumps(payload).encode("utf-8")
    )
    
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            m = re.search(r'\{[\\s\\S]*\}', content)
            if m:
                return json.loads(m.group(0))
    except Exception as e:
        print(f"[{code}] Lỗi gọi AI: {e}")
    return None

def process_problem(prob_id):
    try:
        p = Problem.objects.get(id=prob_id)
        if not p.description or len(p.description.strip()) < 10:
            return False
            
        res = call_ai(p.name, p.code, p.description)
        if not res:
            return False
            
        new_desc = res.get("beautified_description")
        assigned_types = res.get("types", [])
        
        if new_desc and len(new_desc) > 20:
            p.description = new_desc
            
        if assigned_types:
            for t_code in assigned_types:
                if t_code in TYPES_MAP:
                    p.types.add(TYPES_MAP[t_code])
            uncat = ProblemType.objects.filter(name="uncategorized").first()
            if uncat and p.types.filter(id__gt=1).exists():
                p.types.remove(uncat)
                
        p.save()
        print(f"[AI] Đã chuẩn hóa thành công: {p.code} - {p.name}")
        return True
    except Exception as e:
        print(f"Error {prob_id}: {e}")
        return False

def main(limit=10, workers=3):
    problems = list(Problem.objects.values_list("id", flat=True)[:limit])
    print(f"Bắt đầu chạy AI chuẩn hóa cho {len(problems)} bài tập (Số luồng: {workers})...")
    
    success = 0
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(process_problem, pid): pid for pid in problems}
        for f in as_completed(futures):
            if f.result():
                success += 1
                
    print(f"=== HOÀN TẤT: Đã cập nhật thành công {success}/{len(problems)} bài bằng AI! ===")

if __name__ == "__main__":
    main(10, 3)
