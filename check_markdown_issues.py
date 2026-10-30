from judge.models import Problem
import re

problems = Problem.objects.all()
issues = {
    "no_input_heading": 0,
    "no_output_heading": 0,
    "no_sample": 0,
    "broken_formula": 0,
    "total": len(problems)
}

for p in problems:
    desc = p.description or ""
    if not re.search(r'#+\s*(Đầu vào|Input)', desc, re.I):
        issues["no_input_heading"] += 1
    if not re.search(r'#+\s*(Đầu ra|Output)', desc, re.I):
        issues["no_output_heading"] += 1
    if not re.search(r'#+\s*(Ví dụ|Sample|Test)', desc, re.I):
        issues["no_sample"] += 1

print("Issues summary:", issues)
