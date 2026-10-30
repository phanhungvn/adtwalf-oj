import os
import sys
import json
import time
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
import django
from pypdf import PdfReader

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'dmoj.settings')
django.setup()

from django.db import connection, connections
from judge.models import Problem, ProblemType
from ai_features.problem_tag_service import get_config
from ai_features.markdown_improver import MarkdownImprover
from ai_features.problem_tagger import ProblemTagger

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] [%(threadName)s] %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("batch_ai")

PROGRESS_FILE = "/site/batch_ai_progress.json"

def load_progress():
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading progress file: {e}")
    return {"completed": [], "failed": {}}

def save_progress(progress_data):
    try:
        tmp_file = PROGRESS_FILE + ".tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(progress_data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_file, PROGRESS_FILE)
    except Exception as e:
        logger.error(f"Error saving progress file: {e}")

def extract_pdf_content(problem):
    """Trích xuất toàn bộ text từ file PDF đính kèm của bài toán."""
    if not problem.pdf_description or not problem.pdf_description.name:
        return ""
    try:
        pdf_path = problem.pdf_description.path
        if os.path.exists(pdf_path):
            reader = PdfReader(pdf_path)
            extracted = []
            for page in reader.pages:
                txt = page.extract_text()
                if txt and txt.strip():
                    extracted.append(txt.strip())
            return "\n\n".join(extracted)
    except Exception as e:
        logger.warning(f"[{problem.code}] Error reading PDF file: {e}")
    return ""

def process_single_problem(problem_id, problem_code, available_tags_dict, model_name="gemini-flash-lite"):
    connections.close_all()
    
    config = get_config()
    tagger = ProblemTagger(api_key=config.api_key, bot_name=model_name, sleep_time=2.0)
    improver = MarkdownImprover(api_key=config.api_key, bot_name=model_name, sleep_time=2.0)

    try:
        problem = Problem.objects.get(id=problem_id)
        logger.info(f"==> Processing [{problem.code}] (ID: {problem.id}, Name: {problem.name})")

        # 1. Trích xuất nội dung từ PDF hoặc Description
        pdf_text = extract_pdf_content(problem)
        curr_desc = problem.description or ""
        
        has_pdf = bool(pdf_text.strip())
        if has_pdf:
            logger.info(f"[{problem.code}] Found PDF file, extracted {len(pdf_text)} characters")
            # Tạo prompt chỉ dẫn AI chuyển đổi toàn bộ PDF thành Markdown chuẩn
            statement_for_ai = (
                f"ĐÂY LÀ NỘI DUNG ĐƯỢC TRÍCH XUẤT TỪ FILE ĐỀ BÀI PDF GỐC CỦA BÀI TOÁN:\n\n"
                f"{pdf_text}\n\n"
            )
            if curr_desc.strip():
                statement_for_ai += f"GHI CHÚ/MÔ TẢ HIỆN TẠI TRONG HỆ THỐNG:\n{curr_desc}\n"
        else:
            statement_for_ai = curr_desc

        improved_markdown = None
        if statement_for_ai.strip():
            for m_attempt in range(3):
                imp_res = improver.improve_markdown(
                    statement_for_ai,
                    problem_name=problem.name,
                    problem_code=problem.code
                )
                if imp_res.get("success") and imp_res.get("improved_markdown"):
                    improved_markdown = imp_res["improved_markdown"]
                    problem.description = improved_markdown
                    logger.info(f"[{problem.code}] Markdown generated/improved ({len(improved_markdown)} chars)")
                    break
                else:
                    err_msg = str(imp_res.get('error'))
                    logger.warning(f"[{problem.code}] Markdown attempt {m_attempt+1} failed: {err_msg}")
                    time.sleep(2.5 * (m_attempt + 1))

        # 2. Tag and Difficulty
        tag_desc = improved_markdown if improved_markdown else statement_for_ai
        predicted_points = None
        predicted_types = []

        if tag_desc.strip():
            for t_attempt in range(3):
                tag_res = tagger.analyze_and_tag_problem(tag_desc, list(available_tags_dict.keys()), problem_obj=problem)
                if tag_res.get("is_valid"):
                    predicted_points = tag_res.get("points")
                    predicted_types = tag_res.get("tags", [])
                    
                    if predicted_points is not None:
                        try:
                            problem.points = float(predicted_points)
                        except Exception:
                            pass
                    
                    problem._bypass_points_cap = True
                    problem.save()
                    
                    if predicted_types:
                        for tname in predicted_types:
                            tobj = available_tags_dict.get(tname)
                            if tobj:
                                problem.types.add(tobj)
                                
                    logger.info(f"[{problem.code}] Tagged: Points={predicted_points}, Types={predicted_types}")
                    break
                else:
                    reason = str(tag_res.get("reason", ""))
                    logger.warning(f"[{problem.code}] Tagging attempt {t_attempt+1} failed/invalid: {reason}")
                    if "Failed to get" in reason or "502" in reason or "503" in reason:
                        time.sleep(2.5 * (t_attempt + 1))
                    else:
                        problem._bypass_points_cap = True
                        problem.save()
                        break
        else:
            problem._bypass_points_cap = True
            problem.save()

        return {
            "success": True,
            "code": problem.code,
            "points": predicted_points,
            "types": predicted_types,
            "markdown_updated": bool(improved_markdown),
            "had_pdf": has_pdf
        }

    except Exception as e:
        logger.exception(f"[{problem_code}] Exception occurred: {e}")
        return {
            "success": False,
            "code": problem_code,
            "error": str(e)
        }
    finally:
        connections.close_all()

def main():
    logger.info("Initializing Batch AI Problem Processor (with PDF extraction)...")
    progress = load_progress()
    
    # Những bài có PDF đính kèm mà chưa có markdown description, ta đảm bảo luôn được xử lý
    completed_set = set(progress.get("completed", []))
    
    available_types = list(ProblemType.objects.all())
    available_tags_dict = {t.name: t for t in available_types}
    logger.info(f"Loaded {len(available_tags_dict)} problem types.")

    all_problems = list(Problem.objects.values_list("id", "code").order_by("id"))
    total_count = len(all_problems)
    
    # Ưu tiên đưa các bài có PDF vào xử lý nếu chưa được chuyển đổi thành Markdown đầy đủ
    remaining_problems = [p for p in all_problems if p[1] not in completed_set]
    logger.info(f"Total problems: {total_count} | Already completed: {len(completed_set)} | Remaining: {len(remaining_problems)}")

    if not remaining_problems:
        logger.info("All problems are already completed!")
        return

    workers = 2
    logger.info(f"Starting execution pool with {workers} parallel threads...")
    
    success_count = len(completed_set)
    failed_count = len(progress.get("failed", {}))

    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="AIWorker") as executor:
        future_to_prob = {
            executor.submit(process_single_problem, pid, pcode, available_tags_dict, "gemini-flash-lite"): (pid, pcode)
            for pid, pcode in remaining_problems
        }
        
        for future in as_completed(future_to_prob):
            pid, pcode = future_to_prob[future]
            try:
                res = future.result()
                if res.get("success"):
                    success_count += 1
                    completed_set.add(pcode)
                    progress["completed"] = list(completed_set)
                    if pcode in progress.get("failed", {}):
                        del progress["failed"][pcode]
                else:
                    failed_count += 1
                    if "failed" not in progress:
                        progress["failed"] = {}
                    progress["failed"][pcode] = res.get("error", "Unknown")
            except Exception as e:
                failed_count += 1
                if "failed" not in progress:
                    progress["failed"] = {}
                progress["failed"][pcode] = str(e)
                logger.error(f"Worker exception for {pcode}: {e}")

            save_progress(progress)
            logger.info(f"PROGRESS: [{success_count}/{total_count}] completed ({failed_count} errors)")

    logger.info(f"Batch processing finished! Success: {success_count}, Errors: {failed_count}")

if __name__ == "__main__":
    main()
