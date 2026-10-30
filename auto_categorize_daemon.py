import os
import sys
import json
import time
import re
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'dmoj.settings')
django.setup()

from django.db import connection, transaction
from judge.models import Problem, ProblemType
from ai_features.problem_tag_service import get_config
from llm_service.llm_api import LLMService

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] [%(threadName)s] %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('/site/categorize_ai.log', encoding='utf-8')
    ]
)
logger = logging.getLogger("categorize_ai")

PROGRESS_FILE = "/site/categorize_progress.json"

def load_progress():
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading progress: {e}")
    return {"completed": [], "failed": {}}

def save_progress(progress_data):
    try:
        tmp = PROGRESS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(progress_data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, PROGRESS_FILE)
    except Exception as e:
        logger.error(f"Error saving progress: {e}")

def parse_json_from_response(raw_text):
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()

    match = re.search(r'\{.*\}', cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except Exception:
            pass
    try:
        return json.loads(cleaned)
    except Exception:
        return None

def process_single_problem(problem_id, cfg):
    try:
        connection.close()  # refresh db connection for thread
        problem = Problem.objects.get(id=problem_id)
        service = LLMService(cfg.api_key, cfg.bot_name, feature="problem_tagging")

        statement = (problem.description or "").strip()
        if not statement:
            statement = f"Tên bài: {problem.name}, Mã bài: {problem.code}"

        prompt = f"""Bạn là chuyên gia Olympic Tin học & Competitive Programming. Hãy phân tích đề bài sau và xác định các dạng bài / thuật toán / cấu trúc dữ liệu cụ thể dùng để giải quyết bài toán này.

QUY TẮC PHÂN LOẠI:
1. Đưa ra từ 1 đến 3 dạng bài / thuật toán CHI TIẾT NHẤT.
   - TUYỆT ĐỐI KHÔNG dùng nhãn quá chung chung như: "Cơ bản", "Toán học", "Mảng", "Xâu", "Đồ thị", "Quy hoạch động".
   - PHẢI phân loại chi tiết đến thuật toán / kỹ thuật cụ thể.
     Ví dụ chuẩn:
     + Thay vì "Mảng" -> "Mảng cộng dồn 2 chiều (2D Prefix Sum)", "Hai con trỏ (Two Pointers)", "Cửa sổ trượt (Sliding Window)", "Mảng hiệu (Difference Array)"
     + Thay vì "Quy hoạch động" -> "DP Dãy con tăng dài nhất (LIS)", "DP Knapsack (Balo)", "DP Chữ số (Digit DP)", "DP Cây (Tree DP)", "DP Trạng thái (Bitmask DP)"
     + Thay vì "Đồ thị" -> "Đồ thị - Dijkstra", "Đồ thị - BFS / DFS", "Đồ thị - Tìm khớp và cầu (Bridges & Articulation)", "Cây khung nhỏ nhất (MST - Kruskal / Prim)", "Luồng cực đại (Max Flow)"
     + Thay vì "Toán" -> "Sàng số nguyên tố (Sieve of Eratosthenes)", "Nghịch đảo modulo (Modular Inverse)", "Tổ hợp & Chỉnh hợp (Combinatorics)", "Nhân ma trận (Matrix Exponentiation)"
     + Cấu trúc dữ liệu: "Cây phân đoạn (Segment Tree)", "Cây chỉ số nhị phân (Fenwick / BIT)", "Ngăn xếp đơn điệu (Monotonic Stack)", "Tập hợp rời rạc (DSU - Disjoint Set Union)"

2. Trả về đúng định dạng JSON duy nhất như sau:
{{
  "types": [
    {{
      "name": "<slug_không_dấu_viết_thường_tối_đa_20_ký_tự>",
      "full_name": "<Tên tiếng Việt chuẩn, chi tiết, tối đa 80 ký tự>"
    }}
  ]
}}

ĐỀ BÀI:
- Tên bài: {problem.name}
- Mã bài: {problem.code}
- Nội dung:
{statement[:4000]}
"""

        res = service.call_llm(prompt)
        parsed = parse_json_from_response(res)
        if not parsed or "types" not in parsed or not isinstance(parsed["types"], list) or not parsed["types"]:
            return False, f"Invalid LLM output: {res[:200]}"

        types_added = []
        with transaction.atomic():
            for t_info in parsed["types"]:
                name = str(t_info.get("name", "")).strip().lower()
                # sanitize slug name: max 20 chars
                name = re.sub(r'[^a-z0-9_-]', '', name)[:20]
                full_name = str(t_info.get("full_name", "")).strip()[:100]

                if not name or not full_name:
                    continue

                # get or create ProblemType
                pt, _ = ProblemType.objects.get_or_create(
                    name=name,
                    defaults={"full_name": full_name}
                )
                if pt.full_name != full_name and len(full_name) > len(pt.full_name):
                    pt.full_name = full_name
                    pt.save()

                problem.types.add(pt)
                types_added.append(f"{pt.full_name} ({pt.name})")

        return True, ", ".join(types_added)

    except Exception as e:
        logger.exception(f"Error processing problem {problem_id}: {e}")
        return False, str(e)

def main():
    logger.info("=== BẮT ĐẦU QUY TRÌNH PHÂN LOẠI DẠNG BÀI TOÀN HỆ THỐNG ===")
    
    # Bước 1: Xóa toàn bộ liên kết types hiện có của các bài tập và xóa các ProblemType cũ
    logger.info("Đang xóa toàn bộ dạng bài (ProblemType) cũ...")
    try:
        from judge.models import ProblemType
        total_types = ProblemType.objects.count()
        # Xóa tất cả m2m quan hệ
        for p in Problem.objects.all().iterator():
            p.types.clear()
        ProblemType.objects.all().delete()
        logger.info(f"Đã xóa thành công {total_types} dạng bài cũ và gỡ toàn bộ tag khỏi bài tập!")
    except Exception as e:
        logger.error(f"Lỗi khi xóa dạng bài cũ: {e}")
        return

    progress = load_progress()
    cfg = get_config()

    problems = list(Problem.objects.all().order_by('id'))
    total = len(problems)
    logger.info(f"Tổng số bài tập cần phân loại: {total}")

    # Chạy đa luồng vừa phải để đảm bảo tốc độ và không làm nghẽn LLM proxy
    max_workers = 3
    with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="AI-Tagger") as executor:
        future_to_pid = {}
        for p in problems:
            if p.code in progress["completed"]:
                continue
            future = executor.submit(process_single_problem, p.id, cfg)
            future_to_pid[future] = (p.id, p.code, p.name)

        done_count = len(progress["completed"])
        for future in as_completed(future_to_pid):
            pid, code, name = future_to_pid[future]
            try:
                success, msg = future.result()
                if success:
                    done_count += 1
                    progress["completed"].append(code)
                    if code in progress["failed"]:
                        del progress["failed"][code]
                    logger.info(f"[{done_count}/{total}] [THÀNH CÔNG] [{code}] {name}: {msg}")
                else:
                    progress["failed"][code] = msg
                    logger.warning(f"[{done_count}/{total}] [THẤT BẠI] [{code}] {name}: {msg}")
            except Exception as exc:
                progress["failed"][code] = str(exc)
                logger.error(f"[{code}] Exception: {exc}")

            save_progress(progress)

    logger.info(f"=== HOÀN TẤT! Đã phân loại thành công {len(progress['completed'])}/{total} bài ===")

if __name__ == "__main__":
    main()
