"""External integration adapters (Phases 3, 4, 7, 8).

Linux filesystem, journald/syslog collection, the approved file-detection engine,
optional reputation, and update verification live here. Platform-specific code is
isolated in subpackages and must not leak into the UI or business logic.
"""

from __future__ import annotations
