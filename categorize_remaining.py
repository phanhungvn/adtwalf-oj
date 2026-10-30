import re
from judge.models import Problem, ProblemType

types = {t.name: t for t in ProblemType.objects.all()}
uncat = types.get("uncategorized")

remaining = Problem.objects.filter(types__name="uncategorized")
count = 0

keyword_map = [
    # Topic keywords
    (r'(quy hoạch động|dynamic programming|knapsack|balo|lis|lcs)', types.get("8")),
    (r'(đồ thị|graph|cây|tree|dijkstra|floyd|kruskal|topo)', types.get("14")),
    (r'(bfs|dfs|loang|tìm kiếm theo chiều)', types.get("35")),
    (r'(chuỗi|xâu|string|palindrom|ký tự|từ thuận nghịch)', types.get("4")),
    (r'(nguyên tố|ước số|bội số|ước chung|bội chung|fibonacci|modulo|chia hết|phân số)', types.get("5")),
    (r'(mảng|dãy số|vector|phần tử lớn nhất|sắp xếp|tìm kiếm)', types.get("mmc")),
    (r'(vòng lặp|for|while|tính tổng từ 1 đến n|giai thừa)', types.get("2")),
    (r'(chẵn lẻ|chia hết|năm nhuận|điều kiện|tam giác hợp lệ|nếu)', types.get("ctrn")),
    (r'(tập hợp|set|map|đếm tần suất|phần tử phân biệt)', types.get("22")),
    (r'(ngăn xếp|stack|ngoặc hợp lệ)', types.get("19")),
    (r'(hàng đợi|queue|biến đổi số)', types.get("38")),
    (r'(nhị phân|binary search|chặt nhị phân)', types.get("13")),
    (r'(ma trận|bảng vuông|mảng 2 chiều|đường chéo)', types.get("7")),
    (r'(quay lui|backtracking|hoán vị|tổ hợp)', types.get("9")),
]

for p in remaining:
    content = ((p.name or "") + " " + (p.description or "")).lower()
    matched_type = None
    for pat, pt in keyword_map:
        if pt and re.search(pat, content):
            matched_type = pt
            break
            
    if matched_type:
        p.types.add(matched_type)
        p.types.remove(uncat)
        p.save()
        count += 1

print(f"Phân loại tiếp dựa trên nội dung đề bài: {count} bài.")
