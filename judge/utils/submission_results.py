import copy
import hashlib
import hmac
import io
import json
import logging
import os
import re
import zipfile

import yaml

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from celery import shared_task

from judge.utils.storage_helpers import storage_delete_file

logger = logging.getLogger("judge.utils.submission_results")

RESULT_JSON_VERSION = 1
RESULT_JSON_PREFIX = "submission-results"

# How much of a test case's input / expected answer is embedded into the
# result JSON (per field), and how much in total per submission. Both keep
# the JSON file (fetched whole by the frontend) reasonably small.
CASE_FIELD_MAX_BYTES = int(getattr(settings, "SUBMISSION_CASE_FIELD_MAX_BYTES", 4096))
CASE_FIELD_MAX_TOKENS = int(getattr(settings, "SUBMISSION_CASE_FIELD_MAX_TOKENS", 100))
CASE_TOTAL_MAX_BYTES = int(getattr(settings, "SUBMISSION_CASE_TOTAL_MAX_BYTES", 1048576))


def _secret():
    return getattr(settings, "SUBMISSION_RESULT_STORAGE_SECRET", settings.SECRET_KEY)


def submission_result_token(submission_id):
    message = "submission-result:v1:%d" % int(submission_id)
    return hmac.new(
        _secret().encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def submission_result_path(submission_id):
    token = submission_result_token(submission_id)
    return "%s/%s/%s/result.json" % (RESULT_JSON_PREFIX, token[:2], token)


def submission_result_url(submission_id):
    return default_storage.url(submission_result_path(submission_id))


def delete_submission_result(submission_id):
    storage_delete_file(default_storage, submission_result_path(submission_id))


@shared_task(soft_time_limit=30, time_limit=45)
def delete_submission_result_async(submission_id):
    delete_submission_result(submission_id)


def _write_exact(path, content):
    storage = default_storage
    if hasattr(storage, "file_overwrite"):
        write_storage = copy.copy(storage)
        if write_storage is not storage:
            write_storage.file_overwrite = True
        else:
            storage_delete_file(storage, path)
    else:
        storage_delete_file(storage, path)
        write_storage = storage

    saved_path = write_storage.save(path, ContentFile(content))
    if saved_path != path:
        storage_delete_file(write_storage, saved_path)
        raise RuntimeError(
            "Submission result JSON saved to unexpected path: %s" % saved_path
        )


def truncate_tokens(text, max_tokens=CASE_FIELD_MAX_TOKENS):
    if not text or not isinstance(text, str):
        return text
    count = 0
    pos = 0
    for m in re.finditer(r"\S+", text):
        count += 1
        if count == max_tokens:
            pos = m.end()
            break
    if count >= max_tokens and pos < len(text.rstrip()):
        return text[:pos] + "\n..."
    return text


def _normalize_case(case):
    result = {
        "case": int(case["case"]),
        "output": truncate_tokens(case.get("output") or ""),
    }
    if case.get("input_available", "input" in case):
        result["input"] = truncate_tokens(case.get("input") or "")
        result["input_available"] = True
    if case.get("answer_available", "answer" in case):
        result["answer"] = truncate_tokens(case.get("answer") or "")
        result["answer_available"] = True
    if case.get("feedback"):
        result["feedback"] = case["feedback"]
    if case.get("extended_feedback"):
        result["extended_feedback"] = case["extended_feedback"]
    return result


def submission_result_payload(cases):
    return {
        "version": RESULT_JSON_VERSION,
        "cases": [
            _normalize_case(case) for case in sorted(cases, key=lambda c: c["case"])
        ],
    }


def submission_result_content(cases):
    return json.dumps(
        submission_result_payload(cases), ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")


def save_submission_result(submission_id, cases):
    path = submission_result_path(submission_id)
    content = submission_result_content(cases)
    _write_exact(path, content)
    return path


def _case_judge_sequence(init, pretests_only):
    """Expand init.yml's case lists into the judge's case order.

    Mirrors dmoj's ``Problem.cases()``: a ``pretests-only`` grading runs only
    the ``pretest_test_cases`` (falling back to ``test_cases`` when the problem
    defines no pretest section); a complete grading runs the pretests first,
    then the remaining cases. Batched groups are flattened because each member
    gets its own judge case position.
    """
    def expand(entries):
        cases = []
        for entry in entries or []:
            if not isinstance(entry, dict):
                continue
            batched = entry.get("batched")
            if isinstance(batched, list) and batched:
                cases.extend(item for item in batched if isinstance(item, dict))
            else:
                cases.append(entry)
        return cases

    pretests = expand(init.get("pretest_test_cases"))
    main = expand(init.get("test_cases"))
    if pretests_only:
        sequence = pretests if pretests else main
    else:
        sequence = (pretests + main) if pretests else main
    return [(case.get("in"), case.get("out")) for case in sequence]


def _make_case_file_reader(problem, init):
    """Build a reader of the problem's test data files.

    Returns ``read(name) -> (prefix_bytes, full_size_or_None)`` (or ``None``
    when test data cannot be opened). Files are sourced from the data archive
    when the problem ships zipped, else from loose files on disk.
    """
    from judge.models.problem_data import problem_data_storage

    code = problem.code
    zip_file = None
    zip_names = {}
    archive_name = init.get("archive")
    if archive_name:
        archive_storage_name = os.path.join(code, archive_name)
        try:
            zip_path = problem_data_storage.path(archive_storage_name)
        except Exception:
            zip_path = None
        try:
            if zip_path is not None:
                zip_file = zipfile.ZipFile(zip_path)
            else:
                with problem_data_storage.open(archive_storage_name) as f:
                    zip_file = zipfile.ZipFile(io.BytesIO(f.read()))
            for info in zip_file.infolist():
                zip_names.setdefault(info.filename, info)
                base = info.filename.rsplit("/", 1)[-1]
                zip_names.setdefault(base, info)
        except Exception:
            logger.exception("Failed to open test data archive of %s", code)
            zip_file = None

    def read(name):
        if not name or not isinstance(name, str):
            return None
        try:
            if zip_file is not None:
                info = zip_names.get(name)
                if info is None:
                    return None
                with zip_file.open(info) as extracted:
                    return extracted.read(CASE_FIELD_MAX_BYTES + 1), info.file_size
            storage_name = os.path.join(code, name)
            if not problem_data_storage.exists(storage_name):
                return None
            with problem_data_storage.open(storage_name) as f:
                prefix = f.read(CASE_FIELD_MAX_BYTES + 1)
            try:
                size = problem_data_storage.size(storage_name)
            except Exception:
                size = None
            return prefix, size
        except Exception:
            logger.exception("Failed to read test case file %s of %s", name, code)
            return None

    return read


def _prepare_case_data_sources(problem, pretests_only):
    """Resolve (names, reader) locating each judge position's in/out files.

    ``names`` holds ``(input_name, answer_name)`` in the judge's 1-based
    (position - 1) order; ``reader`` reads a named test data file. Returns
    ``None`` when nothing can be resolved.
    """
    from judge.models.problem_data import problem_data_storage

    code = problem.code
    init_name = os.path.join(code, "init.yml")
    try:
        if not problem_data_storage.exists(init_name):
            return None
        with problem_data_storage.open(init_name) as f:
            init = yaml.safe_load(f.read().decode("utf-8", "replace"))
    except Exception:
        logger.exception(
            "Failed to load init.yml of %s for case data enrichment", code
        )
        return None
    if not isinstance(init, dict):
        return None

    names = _case_judge_sequence(init, pretests_only)
    if not names:
        return None

    reader = _make_case_file_reader(problem, init)
    if reader is None:
        return None
    return names, reader


def _case_text_from_bytes(payload):
    prefix, size = payload
    truncated = len(prefix) > CASE_FIELD_MAX_BYTES
    if truncated:
        prefix = prefix[:CASE_FIELD_MAX_BYTES]
    if b"\x00" in prefix:
        return "[binary data]" if size is None else "[binary data, %d bytes]" % size
    text = prefix.decode("utf-8", errors="replace")
    if truncated:
        mark = "[truncated"
        if size is not None:
            mark += ", file has %d bytes" % size
        mark += "]"
        text += "\n" + mark
    return text


def enrich_cases_with_problem_data(submission, cases):
    """Attach input / expected-answer previews to graded case results.

    The judge packet only carries the contestant's output, so the site fills
    in ``input`` and ``answer`` per case from the problem's own test data,
    following the exact order the judge graded (pretests, batches, and
    generator-only cases included). Best-effort on purpose: any failure keeps
    the case's judge-provided fields so the result JSON still gets written.
    """
    try:
        if not cases:
            return cases
        prepared = _prepare_case_data_sources(
            submission.problem, bool(getattr(submission, "is_pretested", False))
        )
        if not prepared:
            return cases
        names, reader = prepared

        budget = CASE_TOTAL_MAX_BYTES
        for case in cases:
            try:
                position = int(case.get("case"))
            except (TypeError, ValueError):
                continue
            if position < 1 or position > len(names):
                continue
            if "input" in case and "answer" in case:
                continue  # the judge already provided both
            input_name, answer_name = names[position - 1]
            for key, available, name in (
                ("input", "input_available", input_name),
                ("answer", "answer_available", answer_name),
            ):
                if not name:
                    continue  # generator-driven or output-only case
                payload = None
                try:
                    payload = reader(name)
                except Exception:
                    logger.exception(
                        "Failed to read %s for submission %s case %s",
                        name,
                        getattr(submission, "id", "?"),
                        position,
                    )
                if payload is None or budget <= 0:
                    continue
                text = _case_text_from_bytes(payload)
                case[key] = text
                case[available] = True
                budget -= len(text)
    except Exception:
        logger.exception(
            "Failed to attach input/answer details to submission %s result JSON",
            getattr(submission, "id", "?"),
        )
    return cases
