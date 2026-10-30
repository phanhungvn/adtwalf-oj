import itertools
import json

from urllib.parse import quote
from jinja2.ext import Extension
from mptt.utils import get_cached_trees
from statici18n.templatetags.statici18n import inlinei18n

from django.conf import settings

from judge.highlight_code import highlight_code
from judge.user_translations import gettext
from . import (
    camo,
    chat,
    datetime,
    filesize,
    gravatar,
    language,
    markdown,
    rating,
    reference,
    render,
    social,
    spaceless,
    timedelta,
    comment,
    upload,
    voting,
)
from . import registry

from judge.utils.catbox import file_public_url

registry.function("str", str)
registry.filter("str", str)
registry.filter("json", json.dumps)
registry.filter("json_loads", json.loads)
registry.filter("highlight", highlight_code)
registry.filter("urlquote", quote)
registry.filter("roundfloat", round)
# Public URL for FileField/ImageField values that may hold an external
# (catbox.moe) URL instead of a local media path.
registry.filter("file_url", file_public_url)
registry.function("inlinei18n", inlinei18n)
registry.function("mptt_tree", get_cached_trees)
registry.function("user_trans", gettext)
registry.function("USE_ML_ENABLED", lambda: getattr(settings, "USE_ML", False))


@registry.function
def counter(start=1):
    return itertools.count(start).__next__


class DMOJExtension(Extension):
    def __init__(self, env):
        super(DMOJExtension, self).__init__(env)
        env.globals.update(registry.globals)
        env.filters.update(registry.filters)
        env.tests.update(registry.tests)
