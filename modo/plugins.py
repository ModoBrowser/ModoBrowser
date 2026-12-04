"""Plugins do MODO e extensões do Chrome: a parte que não depende do Qt.

Plugin do MODO = uma pasta com um plugin.json (e, se quiser, script.js e estilo.css):

    {
      "nome": "Sem distrações no YouTube",
      "descricao": "Esconde comentários e recomendações durante o foco.",
      "versao": "1.0",
      "sites": ["youtube.com"],          # domínios (e subdomínios); ["*"] = todos
      "quando": "em_sessao",             # sempre | em_sessao | fora_de_sessao
      "estilo": "estilo.css",            # CSS aplicado nas páginas desses sites
      "script": "script.js",             # JavaScript rodado nas páginas desses sites
      "comandos": [                      # aparecem na barra de comandos (Ctrl+K)
        {"nome": "Dicionário", "abrir": "https://www.dicio.com.br/"},
        {"nome": "Rolar ao topo", "js": "scrollTo(0, 0)"}
      ],
      "eventos": {                       # reações aos momentos da sessão
        "entrar_foco": {"mensagem": "Bom trabalho."},
        "reflect": {"abrir": "https://..."}
      }
    }

O JavaScript dos plugins roda num "mundo" separado do da página: enxerga e muda
a página, mas não as variáveis do site, e o site não enxerga o plugin.
"""

import io
import json
import re
import struct
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

WHEN = ("sempre", "em_sessao", "fora_de_sessao")
EVENTS = ("entrar_foco", "sair_foco", "reflect")
MAX_FILE = 512 * 1024


@dataclass
class Plugin:
    pasta: str
    nome: str
    descricao: str = ""
    versao: str = ""
    sites: list[str] = field(default_factory=list)
    quando: str = "sempre"
    estilo: str = ""   # conteúdo do CSS
    script: str = ""   # conteúdo do JS
    comandos: list[dict] = field(default_factory=list)
    eventos: dict = field(default_factory=dict)

    @property
    def id(self) -> str:
        return Path(self.pasta).name

    def runs_on(self, host: str, in_session: bool) -> bool:
        if not (self.estilo or self.script):
            return False
        if self.quando == "em_sessao" and not in_session:
            return False
        if self.quando == "fora_de_sessao" and in_session:
            return False
        return site_matches(host, self.sites)

    def page_js(self) -> str:
        """Um único JavaScript que aplica o estilo e roda o script, uma vez por página."""
        key = json.dumps(self.id)
        # Registro no "mundo" do plugin (isolado do site): cada plugin roda uma vez por página.
        parts = ["window.__modoPlugins = window.__modoPlugins || new Set();",
                 f"if (!window.__modoPlugins.has({key})) {{",
                 f"window.__modoPlugins.add({key});"]
        if self.estilo:
            parts.append("{ const s = document.createElement('style'); "
                         f"s.dataset.modoPlugin = {json.dumps(self.id)}; s.textContent = {json.dumps(self.estilo)}; "
                         "(document.head || document.documentElement).appendChild(s); }")
        if self.script:
            parts.append(f"try {{ (function () {{\n{self.script}\n}})(); }} catch (e) {{ console.warn('Plugin {self.id}:', e); }}")
        parts.append("}")
        return "\n".join(parts)


def site_matches(host: str, sites: list[str]) -> bool:
    host = host.lower().removeprefix("www.")
    for s in sites:
        s = s.lower().strip().removeprefix("www.")
        if s == "*" or (s and (host == s or host.endswith("." + s))):
            return True
    return False


def _read(folder: Path, name: str) -> str:
    if not name:
        return ""
    path = (folder / name).resolve()
    if folder.resolve() not in path.parents or not path.is_file() or path.stat().st_size > MAX_FILE:
        return ""  # nada fora da pasta do plugin, nada enorme
    return path.read_text(encoding="utf-8", errors="replace")


def load_plugin(folder: Path) -> Plugin | None:
    """Lê uma pasta de plugin. Retorna None se o plugin.json não existir ou estiver errado."""
    try:
        data = json.loads((folder / "plugin.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not str(data.get("nome", "")).strip():
        return None
    quando = data.get("quando", "sempre")
    comandos = [c for c in data.get("comandos", []) if isinstance(c, dict) and c.get("nome")
                and (isinstance(c.get("abrir"), str) or isinstance(c.get("js"), str))]
    eventos = {k: v for k, v in (data.get("eventos") or {}).items() if k in EVENTS and isinstance(v, dict)}
    return Plugin(
        pasta=str(folder), nome=str(data["nome"]).strip()[:80], descricao=str(data.get("descricao", ""))[:300],
        versao=str(data.get("versao", ""))[:20],
        sites=[str(s) for s in data.get("sites", []) if isinstance(s, str)][:50],
        quando=quando if quando in WHEN else "sempre",
        estilo=_read(folder, str(data.get("estilo", ""))), script=_read(folder, str(data.get("script", ""))),
        comandos=comandos[:20], eventos=eventos,
    )


def load_plugins(root: Path) -> list[Plugin]:
    if not root.is_dir():
        return []
    found = (load_plugin(p) for p in sorted(root.iterdir()) if p.is_dir())
    return [p for p in found if p is not None]


# ---------------------------------------------------------------------------
# Extensões do Chrome
# ---------------------------------------------------------------------------
WEBSTORE_ID = re.compile(r"(?<![a-p])([a-p]{32})(?![a-p])")


def webstore_id(text: str) -> str | None:
    """'https://chromewebstore.google.com/detail/dark-reader/eimadpbcbfnmbkopoojfekhnkhdbieeh' -> o ID."""
    m = WEBSTORE_ID.search(text.strip().lower())
    return m.group(1) if m else None


def crx_download_url(extension_id: str, chrome_version: str = "130.0.0.0") -> str:
    return ("https://clients2.google.com/service/update2/crx?response=redirect"
            f"&prodversion={chrome_version}&acceptformat=crx2,crx3&x=id%3D{extension_id}%26uc")


def crx_to_zip(data: bytes) -> bytes:
    """Um .crx é um .zip com um cabeçalho de assinatura na frente: remove o cabeçalho."""
    if data[:4] == b"PK\x03\x04":
        return data
    if data[:4] != b"Cr24":
        raise ValueError("Isto não parece uma extensão do Chrome (.crx).")
    version = struct.unpack("<I", data[4:8])[0]
    if version == 3:
        header = struct.unpack("<I", data[8:12])[0]
        start = 12 + header
    elif version == 2:
        key_len, sig_len = struct.unpack("<II", data[8:16])
        start = 16 + key_len + sig_len
    else:
        raise ValueError(f"Formato de extensão desconhecido (versão {version}).")
    if data[start:start + 4] != b"PK\x03\x04":
        raise ValueError("Extensão corrompida.")
    return data[start:]


def _message(text: str, messages: dict) -> str:
    """Resolve nomes traduzidos (__MSG_nome__) usando _locales."""
    m = re.fullmatch(r"__MSG_(\w+)__", text or "")
    if not m:
        return text or ""
    entry = messages.get(m.group(1).lower()) or {}
    return entry.get("message", text)


def _reader(source: Path | bytes):
    """Função que lê um arquivo de dentro da extensão (pasta, .zip ou .crx)."""
    if isinstance(source, (bytes, bytearray)):
        data = crx_to_zip(bytes(source))
    else:
        path = Path(source)
        if path.is_dir():
            def read_dir(name: str) -> bytes | None:
                f = path / name
                return f.read_bytes() if f.is_file() else None
            return read_dir
        data = crx_to_zip(path.read_bytes())
    archive = zipfile.ZipFile(io.BytesIO(data))
    names = set(archive.namelist())
    return lambda name: archive.read(name) if name in names else None


def manifest_summary(source: Path | bytes) -> dict:
    """Nome, versão e permissões de uma extensão (pasta, .zip ou .crx), para confirmar antes de instalar."""
    read = _reader(source)
    raw = read("manifest.json")
    if raw is None:
        raise ValueError("A extensão não tem manifest.json.")
    manifest = json.loads(raw.decode("utf-8-sig"))
    locale = manifest.get("default_locale", "")
    messages = {}
    if locale:
        loc = read(f"_locales/{locale}/messages.json")
        if loc:
            try:
                messages = {k.lower(): v for k, v in json.loads(loc.decode("utf-8-sig")).items()}
            except ValueError:
                messages = {}
    perms = [str(p) for p in manifest.get("permissions", []) if isinstance(p, str)]
    hosts = [str(h) for h in manifest.get("host_permissions", []) if isinstance(h, str)]
    for cs in manifest.get("content_scripts", []) or []:
        hosts += [str(h) for h in cs.get("matches", []) if isinstance(h, str)]
    return {
        "nome": _message(str(manifest.get("name", "")), messages) or "Extensão sem nome",
        "versao": str(manifest.get("version", "")),
        "descricao": _message(str(manifest.get("description", "")), messages),
        "manifesto": int(manifest.get("manifest_version", 0) or 0),
        "permissoes": sorted(set(perms)),
        "sites": sorted(set(hosts)),
    }


_PERM_TEXT = {
    "<all_urls>": "ler e alterar todas as páginas que você abre",
    "tabs": "ver suas abas", "storage": "guardar dados próprios", "cookies": "ler e alterar cookies",
    "history": "ler seu histórico", "downloads": "gerenciar downloads", "clipboardRead": "ler a área de transferência",
    "webRequest": "observar o que as páginas carregam", "declarativeNetRequest": "bloquear ou alterar o que as páginas carregam",
    "scripting": "rodar scripts nas páginas", "notifications": "mostrar notificações",
    "contextMenus": "adicionar itens ao menu do botão direito", "activeTab": "acessar a aba atual quando você usar a extensão",
}


def describe_permissions(summary: dict) -> list[str]:
    """Permissões em português claro, para a confirmação."""
    out = []
    sites = summary.get("sites", [])
    if any(s in ("<all_urls>", "*://*/*", "http://*/*", "https://*/*") for s in sites):
        out.append(_PERM_TEXT["<all_urls>"])
    elif sites:
        out.append("ler e alterar páginas de: " + ", ".join(sites[:4]) + ("…" if len(sites) > 4 else ""))
    for p in summary.get("permissoes", []):
        if p in _PERM_TEXT and _PERM_TEXT[p] not in out:
            out.append(_PERM_TEXT[p])
    return out
