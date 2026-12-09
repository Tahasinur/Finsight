"""Caching hook for the shared calculations.

The functions that use it take whole ledgers as arguments, which cannot be hashed cheaply, so
this returns them unchanged. It stays as the one place to add caching later.
"""

from __future__ import annotations


def cache_data(function):
    return function
