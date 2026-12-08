"""Persistence layer (Phase 2).

Owns SQLite connections, migrations, repositories, configuration storage, and
retention. Implements contracts from ``cerberus.contracts``. Must not import
``cerberus.ui`` or ``cerberus.application``.
"""

from __future__ import annotations
