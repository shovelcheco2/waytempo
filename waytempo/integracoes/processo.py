from __future__ import annotations

import shutil
import subprocess


def tem(binario: str) -> bool:
    return shutil.which(binario) is not None


def rodar(cmd: list[str], cwd=None, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def soltar(cmd: list[str], cwd=None) -> None:
    subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
