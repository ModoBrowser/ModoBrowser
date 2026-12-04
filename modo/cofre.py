"""Cofre de senhas do MODO.

O MODO não inventa criptografia: cada senha vai para o cofre do próprio sistema.
- Windows: DPAPI (o mesmo que o Windows usa para proteger dados de cada usuário).
- macOS: as Chaves (Keychain), pelo comando `security`.
- Linux: o chaveiro do sistema (GNOME Keyring / KWallet), pelo comando `secret-tool`.

Em senhas.json fica só o índice (site, usuário e um id); no Windows, também a senha
já protegida pelo DPAPI. Nenhuma senha fica legível no disco.
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

SERVICE = "MODO"


def site_of(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def matches(saved: str, host: str) -> bool:
    """A senha de 'site.com' vale em 'login.site.com'; a de 'login.site.com' não vale em 'site.com'."""
    host = host.lower()
    host = host[4:] if host.startswith("www.") else host
    return bool(saved) and (host == saved or host.endswith("." + saved))


# --- Backends ------------------------------------------------------------------
class _Backend:
    name = ""
    keeps_blob = False  # True: a senha protegida fica no índice (Windows)

    def available(self) -> bool:
        return False

    def put(self, key: str, secret: str) -> str | None:
        raise NotImplementedError

    def get(self, key: str, blob: str | None) -> str | None:
        raise NotImplementedError

    def delete(self, key: str) -> None:
        pass


class _Windows(_Backend):
    name = "cofre do Windows"
    keeps_blob = True

    def available(self) -> bool:
        return sys.platform == "win32"

    @staticmethod
    def _call(fn_name: str, data: bytes) -> bytes:
        import ctypes
        from ctypes import wintypes

        class Blob(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        buf = ctypes.create_string_buffer(data, len(data))
        blob_in = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        blob_out = Blob()
        fn = getattr(ctypes.windll.crypt32, fn_name)
        if not fn(ctypes.byref(blob_in), None, None, None, None, 0x1, ctypes.byref(blob_out)):  # sem janelas
            raise OSError("O Windows recusou proteger a senha.")
        try:
            return ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            ctypes.windll.kernel32.LocalFree(blob_out.pbData)

    def put(self, key: str, secret: str) -> str:
        return base64.b64encode(self._call("CryptProtectData", secret.encode())).decode()

    def get(self, key: str, blob: str | None) -> str | None:
        return self._call("CryptUnprotectData", base64.b64decode(blob)).decode() if blob else None


class _Mac(_Backend):
    name = "Chaves do macOS"

    def available(self) -> bool:
        return sys.platform == "darwin" and shutil.which("security") is not None

    def put(self, key: str, secret: str) -> None:
        # O comando `security` só recebe a senha como argumento; ela fica visível por um instante
        # na lista de processos do próprio usuário, como em qualquer uso desse comando.
        # Guardada em base64: o `security -w` devolve em hexadecimal senhas com acentos ou símbolos.
        encoded = "b64:" + base64.b64encode(secret.encode()).decode()
        subprocess.run(["security", "add-generic-password", "-U", "-s", SERVICE, "-a", key, "-w", encoded],
                       check=True, capture_output=True, timeout=20)
        return None

    def get(self, key: str, blob: str | None) -> str | None:
        r = subprocess.run(["security", "find-generic-password", "-s", SERVICE, "-a", key, "-w"],
                           capture_output=True, text=True, timeout=20)
        if r.returncode != 0:
            return None
        value = r.stdout.rstrip("\n")
        return base64.b64decode(value[4:]).decode() if value.startswith("b64:") else value

    def delete(self, key: str) -> None:
        subprocess.run(["security", "delete-generic-password", "-s", SERVICE, "-a", key],
                       capture_output=True, timeout=20)


class _Linux(_Backend):
    name = "chaveiro do sistema"

    def available(self) -> bool:
        return sys.platform.startswith("linux") and shutil.which("secret-tool") is not None

    def put(self, key: str, secret: str) -> None:
        subprocess.run(["secret-tool", "store", f"--label={SERVICE}: senha", "app", "modo", "id", key],
                       input=secret, text=True, check=True, capture_output=True, timeout=20)
        return None

    def get(self, key: str, blob: str | None) -> str | None:
        r = subprocess.run(["secret-tool", "lookup", "app", "modo", "id", key],
                           capture_output=True, text=True, timeout=20)
        return r.stdout if r.returncode == 0 else None

    def delete(self, key: str) -> None:
        subprocess.run(["secret-tool", "clear", "app", "modo", "id", key], capture_output=True, timeout=20)


class _Memory(_Backend):
    """Só para os testes automáticos (MODO_COFRE=memoria): nada sai da memória."""
    name = "memória (testes)"
    _data: dict[str, str] = {}

    def available(self) -> bool:
        return True

    def put(self, key: str, secret: str) -> None:
        self._data[key] = secret
        return None

    def get(self, key: str, blob: str | None) -> str | None:
        return self._data.get(key)

    def delete(self, key: str) -> None:
        self._data.pop(key, None)


def _backend() -> _Backend:
    if os.environ.get("MODO_COFRE") == "memoria":
        return _Memory()
    for backend in (_Windows(), _Mac(), _Linux()):
        if backend.available():
            return backend
    return _Backend()


# --- Cofre -----------------------------------------------------------------------
class Vault:
    def __init__(self, directory: Path):
        self.path = Path(directory) / "senhas.json"
        self.backend = _backend()

    @property
    def available(self) -> bool:
        return self.backend.available()

    @property
    def name(self) -> str:
        return self.backend.name

    def _load(self) -> list[dict]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def _save(self, items: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

    def all(self) -> list[dict]:
        """O índice (sem senhas), ordenado por site."""
        return sorted(({k: v for k, v in i.items() if k != "protegida"} for i in self._load()),
                      key=lambda i: (i["site"], i["usuario"].lower()))

    def logins_for(self, host: str) -> list[dict]:
        return [i for i in self.all() if matches(i["site"], host)]

    def add(self, url: str, username: str, password: str, name: str = "") -> bool:
        """Guarda (ou atualiza) uma senha. Devolve False se o cofre não estiver disponível."""
        if not self.available or not password:
            return False
        site = site_of(url)
        if not site:
            return False
        items = self._load()
        entry = next((i for i in items if i["site"] == site and i["usuario"] == username), None)
        if entry is None:
            entry = {"id": uuid.uuid4().hex, "site": site, "usuario": username}
            items.append(entry)
        entry.update(url=url, nome=name or site, atualizada=time.time())
        blob = self.backend.put(entry["id"], password)
        if self.backend.keeps_blob:
            entry["protegida"] = blob
        self._save(items)
        return True

    def import_rows(self, rows: list[dict]) -> int:
        return sum(1 for r in rows if self.add(r["url"], r.get("usuario", ""), r["senha"], r.get("nome", "")))

    def password(self, entry_id: str) -> str | None:
        entry = next((i for i in self._load() if i["id"] == entry_id), None)
        if entry is None:
            return None
        return self.backend.get(entry_id, entry.get("protegida"))

    def remove(self, entry_id: str) -> None:
        items = self._load()
        if any(i["id"] == entry_id for i in items):
            self.backend.delete(entry_id)
            self._save([i for i in items if i["id"] != entry_id])


# Preenche usuário e senha no formulário da página (roda no mundo isolado do MODO).
def fill_js(username: str, password: str) -> str:
    return r"""
(() => {
  const user = %s, pass = %s;
  const visible = e => e && !e.disabled && e.offsetParent !== null && e.type !== 'hidden';
  const pw = [...document.querySelectorAll('input[type=password]')].find(visible);
  const set = (el, v) => {
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    el.focus(); setter.call(el, v);
    el.dispatchEvent(new Event('input', {bubbles: true}));
    el.dispatchEvent(new Event('change', {bubbles: true}));
  };
  let filled = 0;
  const scope = (pw && pw.form) || document;
  const fields = [...scope.querySelectorAll('input')].filter(visible);
  const candidates = fields.filter(e => /^(email|text|tel)$/i.test(e.type) || e.autocomplete === 'username');
  let userField = candidates.find(e => /user|email|login|cpf|conta/i.test(e.name + e.id + e.autocomplete));
  if (pw) {
    const before = candidates.filter(e => e.compareDocumentPosition(pw) & Node.DOCUMENT_POSITION_FOLLOWING);
    userField = userField || before[before.length - 1];
  } else {
    userField = userField || candidates[0];
  }
  if (user && userField) { set(userField, user); filled++; }
  if (pw) { set(pw, pass); filled++; }
  return pw ? 'senha' : (filled ? 'usuario' : '');
})()
""" % (json.dumps(username), json.dumps(password))


HAS_PASSWORD_FIELD_JS = "!!document.querySelector('input[type=password]')"
