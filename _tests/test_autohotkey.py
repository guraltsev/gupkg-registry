"""Cover the one package with a hook: `autohotkey` adds the Ahk2Exe compiler, its second download, to `App`.

Behaviour covered: the hook puts the compiler at `Compiler/Ahk2Exe.exe`; a download with another SHA-256 is refused and adds
nothing; every pinned version carries the same hook as the tracker.

Real: the hook, gupkg's HTTP client, cache and unpacking. Replaced: the network (`FakeSystem`), and the pinned hash, because
the test serves an archive of its own.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from _tests.support import REGISTRY_ROOT, FakeSystem, environment, make_zip, tree
from gupkg.services.hooks import HookContext, HookPaths, call_prepare, load_hook
from gupkg.services.http import DownloadMismatch

PACKAGE = REGISTRY_ROOT / "autohotkey"
HOOK = "pkg.local/add_ahk2exe.py"


def prepared(system: FakeSystem, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, matches: bool) -> Path:
    """Run the hook on an empty `App` with a served archive whose hash is the pinned one, or not; return the `App`."""
    env = environment(system, tmp_path, package="autohotkey")
    version, app = PACKAGE / "_check_updates", tmp_path / "App"
    app.mkdir()
    hook = load_hook(version, HOOK, env.scope, forbid_track=True)
    body = make_zip(tmp_path / "compiler.zip", {"Ahk2Exe.exe": "compiler"}).read_bytes()
    system.add_url(hook.URL, body)
    if matches:
        monkeypatch.setattr(hook, "SHA256", hashlib.sha256(body).hexdigest())
    call_prepare(hook, HookContext("autohotkey", "2.0", system, env.scope, env.http, HookPaths(PACKAGE, version, app)))
    return app


def test_the_hook_adds_the_compiler(system: FakeSystem, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The compiler lands in the folder the shim and the shortcut name."""
    assert tree(prepared(system, tmp_path, monkeypatch, matches=True)) == {"Compiler/Ahk2Exe.exe": "compiler"}


def test_a_compiler_with_another_hash_is_refused(system: FakeSystem, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The real pinned hash does not match the served archive: the hook fails and nothing is added."""
    with pytest.raises(DownloadMismatch):
        prepared(system, tmp_path, monkeypatch, matches=False)

    assert tree(tmp_path / "App") == {}


def test_every_pinned_version_has_the_trackers_hook() -> None:
    """A changed compiler pin in one place only would make versions differ without a reason."""
    hooks = {path.read_bytes() for path in PACKAGE.glob(f"*/{HOOK}")}

    assert len(hooks) == 1 and len(list(PACKAGE.glob(f"*/{HOOK}"))) == len(list(PACKAGE.glob("*/pkg.toml")))
