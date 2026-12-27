"""Add the Ahk2Exe compiler to AutoHotkey's ``App``, as ``Compiler/Ahk2Exe.exe``.

Why no service: AutoHotkey and its compiler are two downloads from two repositories, and ``[source]`` names only one.

The compiler is pinned here by address and SHA-256 (the digest GitHub publishes), because its releases do not follow
AutoHotkey's. For a newer compiler change both constants in ``_check_updates``; the versions pinned after that carry them.
"""

from __future__ import annotations

from gupkg.hooklib import HookContext, extract_archive

PKG_MODULE_API = 2

URL = "https://github.com/AutoHotkey/Ahk2Exe/releases/download/Ahk2Exe1.1.37.02a2/Ahk2Exe1.1.37.02a2.zip"
SHA256 = "c29b8c3a5124850d79fc9e66e2ca79677c377d7f31631ad3022ba159c5d9e3be"


def prepare(ctx: HookContext) -> None:
    """Download the pinned compiler, which fails on any other SHA-256, and unpack it into ``App/Compiler``."""
    archive = ctx.http.download(URL, expected_sha256=SHA256)
    extract_archive(ctx, archive.path, ctx.paths.app / "Compiler", kind="zip", require=("Ahk2Exe.exe",))
    ctx.reporter.step("Added the Ahk2Exe compiler (Compiler/Ahk2Exe.exe)", "add")
