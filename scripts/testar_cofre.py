"""Guarda, lê e apaga uma senha no cofre do sistema de verdade (Windows, macOS ou Linux)."""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.pop("MODO_COFRE", None)

from modo.cofre import Vault  # noqa: E402

with tempfile.TemporaryDirectory() as d:
    v = Vault(Path(d))
    print("Cofre:", v.name or "nenhum", "· disponível:", v.available)
    if not v.available:
        sys.exit(0 if os.environ.get("COFRE_OPCIONAL") else 1)
    secret = "s3nh@ \"teste\" ção"
    assert v.add("https://exemplo.modo.test/login", "teste", secret)
    entry = v.logins_for("exemplo.modo.test")[0]
    assert v.password(entry["id"]) == secret, "a senha lida é diferente da guardada"
    assert secret not in (Path(d) / "senhas.json").read_text(encoding="utf-8")
    v.remove(entry["id"])
    assert v.password(entry["id"]) is None
    print("ok: guardou, leu e apagou")
