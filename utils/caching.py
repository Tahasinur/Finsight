"""Caching decorators shared by the Streamlit app and the API.

Under ``streamlit run`` Streamlit is already imported, so its caches are used.
Anywhere else (API, tests) importing it would only slow start-up and log warnings.
"""

from __future__ import annotations

import sys
from functools import lru_cache

_streamlit = sys.modules.get("streamlit")


def cache_data(function):
    if _streamlit is None:
        return function
    return _streamlit.cache_data(show_spinner=False)(function)


def cache_resource(message: str):
    def decorate(function):
        if _streamlit is None:
            return lru_cache(maxsize=4)(function)
        return _streamlit.cache_resource(show_spinner=message)(function)

    return decorate
