from django.utils.translation import gettext_lazy

from judge.contest_format.ioi import IOIContestFormat
from judge.contest_format.registry import register_contest_format


@register_contest_format("voi")
class VOIContestFormat(IOIContestFormat):
    name = gettext_lazy("VOI")
    config_defaults = {"cumtime": False}
    """
    VOI: xếp hạng theo tổng điểm cao nhất đạt được ở từng bài (điểm từng bài = điểm thành phần tốt nhất trên mọi lần nộp),
    không tính thời gian vào điểm số.
    - ``cumtime``: nếu bật ``True``, tie-break sẽ cộng thêm thời gian chạm điểm giống IOI (mặc định False).
    """
