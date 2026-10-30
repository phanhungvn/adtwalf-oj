import os
import sys
import json
import time
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
import django
from pypdf import PdfReader

# Setup Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "dmoj.settings")
django.setup()

from django.db import connection, connections
from judge.models import Problem, ProblemType
from ai_features.problem_tag_service import get_config
from ai_features.markdown_improver import MarkdownImprover
from ai_features.problem_tagger import ProblemTagger

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(threadName)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("batch_markdown_fix")

PROGRESS_FILE = "/site/batch_markdown_fix_progress.json"

INVALID_PHRASES = [
    "sorry, something went wrong",
    "having a hard time fulfilling your request",
    "seem to be encountering an error",
    "encountered an error doing what you asked",
    "xin lỗi bạn",
    "it looks like",
    "the user wants",
    "can i help you with something else",
    "could you please provide",
]

def load_progress():
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading progress file: {e}")
    return {"completed": []}

def save_progress(progress_data):
    try:
        tmp_file = PROGRESS_FILE + ".tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(progress_data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_file, PROGRESS_FILE)
    except Exception as e:
        logger.error(f"Error saving progress file: {e}")

def extract_pdf_content(problem):
    if not problem.pdf_description or not problem.pdf_description.name:
        return ""
    try:
        pdf_path = problem.pdf_description.path
        if not os.path.exists(pdf_path):
            return ""
        
        # 1. Text extraction
        import fitz
        doc = fitz.open(pdf_path)
        extracted = []
        for page in doc:
            txt = page.get_text()
            if txt and txt.strip():
                extracted.append(txt.strip())
        
        text_content = "\n\n".join(extracted)
        if len(text_content.strip()) >= 50:
            return text_content
            
        # 2. OCR for scanned images
        logger.info(f"[{problem.code}] PDF is scanned/image-based. Running OCR (vie)...")
        import pytesseract
        from PIL import Image
        import io
        
        ocr_extracted = []
        for i, page in enumerate(doc):
            pix = page.get_pixmap(dpi=180)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            txt = pytesseract.image_to_string(img, lang="vie")
            if txt and txt.strip():
                ocr_extracted.append(f"--- Trang {i+1} ---\n" + txt.strip())
        return "\n\n".join(ocr_extracted)
    except Exception as e:
        logger.warning(f"[{problem.code}] Error extracting PDF/OCR: {e}")
    return ""

def is_valid_markdown_result(text):
    if not text or len(text.strip()) < 30:
        return False
    lower = text.lower()
    for phrase in INVALID_PHRASES:
        if phrase in lower:
            return False
    return True

def process_problem(problem_id, available_tags_dict, model_name="gemini-flash-lite"):
    connections.close_all()
    config = get_config()
    improver = MarkdownImprover(api_key=config.api_key, bot_name=model_name, sleep_time=2.0)
    tagger = ProblemTagger(api_key=config.api_key, bot_name=model_name, sleep_time=2.0)

    try:
        problem = Problem.objects.get(id=problem_id)
        code = problem.code
        name = problem.name

        pdf_text = extract_pdf_content(problem)
        curr_desc = problem.description or ""
        
        has_pdf = bool(pdf_text.strip())
        if has_pdf:
            statement = f"NỘI DUNG TỪ ĐỀ BÀI PDF:\n\n{pdf_text}\n"
            if curr_desc.strip():
                statement += f"\nMÔ TẢ HIỆN TẠI:\n{curr_desc}\n"
        else:
            statement = curr_desc

        if not statement.strip():
            logger.warning(f"[{code}] No content to improve (no text and no extractable PDF).")
            return {"success": True, "code": code, "skipped": True}

        logger.info(f"==> Improving [{code}] ({name}) - Input length: {len(statement)}")
        
        improved_md = None
        for attempt in range(4):
            res = improver.improve_markdown(statement, problem_name=name, problem_code=code)
            candidate = res.get("improved_markdown")
            if res.get("success") and is_valid_markdown_result(candidate):
                improved_md = candidate
                break
            else:
                logger.warning(f"[{code}] Attempt {attempt+1} failed or returned error text. Retrying...")
                time.sleep(3.0 * (attempt + 1))

        if improved_md:
            problem.description = improved_md
            
            # Tag / Points update if missing
            needs_tag = (problem.types.count() == 0 or problem.points is None or problem.points <= 1.0)
            if needs_tag:
                for t_attempt in range(2):
                    tag_res = tagger.analyze_and_tag_problem(improved_md, list(available_tags_dict.keys()), problem_obj=problem)
                    if tag_res.get("is_valid"):
                        pts = tag_res.get("points")
                        tags = tag_res.get("tags", [])
                        if pts is not None:
                            try:
                                problem.points = float(pts)
                            except Exception:
                                pass
                        if tags:
                            for tname in tags:
                                tobj = available_tags_dict.get(tname)
                                if tobj:
                                    problem.types.add(tobj)
                        logger.info(f"[{code}] Tagged: Points={pts}, Tags={tags}")
                        break
                    time.sleep(2.0)

            problem._bypass_points_cap = True
            problem.save()
            logger.info(f"[{code}] Successfully updated markdown ({len(improved_md)} chars)!")
            return {"success": True, "code": code}
        else:
            logger.error(f"[{code}] Failed to improve markdown after all retries.")
            return {"success": False, "code": code, "error": "All attempts failed"}

    except Exception as e:
        logger.error(f"[{problem_id}] Exception: {e}")
        return {"success": False, "id": problem_id, "error": str(e)}
    finally:
        connections.close_all()

def main():
    logger.info("Starting Batch Markdown Fix Worker...")
    progress = load_progress()
    completed_codes = set(progress.get("completed", []))

    # Available tags
    tags_dict = {t.name: t for t in ProblemType.objects.all()}

    # Select problems needing reformatting
    # We prioritize:
    # 1. Missing admonition "!!! question"
    # 2. Corrupted text
    all_problems = Problem.objects.all().order_by("id")
    candidates = []
    for p in all_problems:
        desc = p.description or ""
        has_admonition = "!!! question" in desc
        has_error = any(phrase in desc.lower() for phrase in INVALID_PHRASES)
        has_pdf = bool(p.pdf_description and p.pdf_description.name)
        
        if not has_admonition or has_error or (not desc.strip() and has_pdf):
            if p.code not in completed_codes:
                candidates.append((p.id, p.code))

    logger.info(f"Found {len(candidates)} problems needing markdown fix (Already completed: {len(completed_codes)})")

    if not candidates:
        logger.info("All candidates already completed!")
        return

    workers = 2
    logger.info(f"Processing {len(candidates)} problems using {workers} concurrent threads...")

    completed_count = len(completed_codes)
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="AIWorker") as executor:
        future_map = {
            executor.submit(process_problem, pid, tags_dict): pcode
            for pid, pcode in candidates
        }

        for future in as_completed(future_map):
            pcode = future_map[future]
            try:
                res = future.result()
                if res.get("success"):
                    completed_codes.add(pcode)
                    progress["completed"] = list(completed_codes)
                    save_progress(progress)
                    completed_count += 1
                    logger.info(f"PROGRESS: [{completed_count} total done] {pcode} finished")
                else:
                    logger.warning(f"Problem {pcode} failed: {res.get('error')}")
            except Exception as e:
                logger.error(f"Task exception for {pcode}: {e}")

    logger.info("Batch Markdown Fix finished!")

if __name__ == "__main__":
    main()
