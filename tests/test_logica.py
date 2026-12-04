"""Testes da lógica que não depende do Qt. Rode com: python -m unittest"""

import hashlib
import io
import json
import struct
import zipfile
import pathlib
import tempfile
import unittest
from datetime import datetime

from modo.config import Store
from modo.koala import FECHAR, FRASES, koala_html
from modo import versoes as V
from modo import adblock
from modo.semana import week_stats
from modo.util import parse_sites, unique_name
from modo.calc import evaluate
from modo import plugins as PL
from modo.pages import block_html, new_tab_html
from modo.session import FocusSession
from modo.styles import PALETTES, build_style, pick_palette
from modo.util import fmt_clock, fmt_duration, host_of, is_listed, normalize, to_url

SEARCH = "https://www.google.com/search?q="
DISTRACOES = ["youtube.com", "www.reddit.com"]


class TestUtil(unittest.TestCase):
    def test_to_url(self):
        self.assertEqual(to_url("github.com", SEARCH), "https://github.com")
        self.assertEqual(to_url("http://a.b/c", SEARCH), "http://a.b/c")
        self.assertEqual(to_url("como fazer pão", SEARCH), SEARCH + "como+fazer+p%C3%A3o")
        self.assertEqual(to_url("python", SEARCH), SEARCH + "python")
        self.assertEqual(to_url("localhost:8000", SEARCH), "https://localhost:8000")
        self.assertIsNone(to_url("   ", SEARCH))

    def test_host_e_lista(self):
        self.assertEqual(host_of("https://www.YouTube.com/watch?v=1"), "youtube.com")
        self.assertTrue(is_listed("m.youtube.com", DISTRACOES))
        self.assertTrue(is_listed("reddit.com", DISTRACOES))
        self.assertFalse(is_listed("notyoutube.com", DISTRACOES))
        self.assertFalse(is_listed("github.com", DISTRACOES))

    def test_formatos(self):
        self.assertEqual(fmt_clock(65), "01:05")
        self.assertEqual(fmt_clock(3725), "1:02:05")
        self.assertEqual(fmt_clock(-3), "00:00")
        self.assertEqual(fmt_duration(30), "30 s")
        self.assertEqual(fmt_duration(600), "10 min")
        self.assertEqual(fmt_duration(3900), "1 h 05 min")
        self.assertEqual(normalize("Sessão"), "sessao")


class TestSessao(unittest.TestCase):
    def test_tempo(self):
        s = FocusSession("Relatório", 25, now=1000)
        self.assertEqual(s.remaining(now=1000), 1500)
        self.assertFalse(s.is_over(now=2000))
        self.assertTrue(s.is_over(now=2500))

    def test_bloqueio_e_liberacao(self):
        s = FocusSession("Relatório", 25, now=0)
        self.assertTrue(s.should_block("youtube.com", DISTRACOES, now=10))
        self.assertFalse(s.should_block("github.com", DISTRACOES, now=10))
        s.allow_for("m.youtube.com", DISTRACOES, minutes=5, now=10)
        # liberação vale para o domínio inteiro, inclusive outros subdomínios
        self.assertFalse(s.should_block("youtube.com", DISTRACOES, now=100))
        self.assertFalse(s.should_block("consent.youtube.com", DISTRACOES, now=100))
        self.assertTrue(s.should_block("youtube.com", DISTRACOES, now=10 + 301))

    def test_resumo(self):
        s = FocusSession("Relatório", 25, now=0)
        for _ in range(120):
            s.tick("docs.google.com")
        s.tick("github.com", 30)
        s.record_block("youtube.com")
        s.record_block("youtube.com")
        s.hold_notification("Gmail", "Nova mensagem")
        r = s.summary(now=600)
        self.assertEqual(r["sites"][0], ["docs.google.com", 120])
        self.assertEqual(r["distracoes_evitadas"], 2)
        self.assertEqual(r["duracao_s"], 600)
        self.assertFalse(r["completa"])
        self.assertEqual(r["notificacoes"], [["Gmail", "Nova mensagem"]])
        self.assertTrue(s.summary(now=5000)["completa"])
        self.assertEqual(s.summary(now=5000)["duracao_s"], 1500)


class TestStore(unittest.TestCase):
    def test_ler_depois_e_config(self):
        with tempfile.TemporaryDirectory() as d:
            st = Store(d)
            self.assertEqual(st.config["max_abas"], 5)
            self.assertTrue(st.add_read_later("https://a.com", "A"))
            self.assertFalse(st.add_read_later("https://a.com", "A"))
            st2 = Store(d)  # recarrega do disco
            self.assertEqual(len(st2.read_later), 1)
            st2.remove_read_later("https://a.com")
            self.assertEqual(Store(d).read_later, [])
            st2.log_session({"x": 1})
            st2.log_session({"x": 2})
            self.assertEqual(len(st2._load("sessoes.json", [])), 2)


class TestPaginas(unittest.TestCase):
    def test_escapa_html(self):
        html = block_html("youtube.com", "https://youtube.com/?a=1&b=2", "<b>x</b>", "10:00", 5)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", html)
        self.assertIn("MODO não controla", html)
        self.assertIn("url=https%3A%2F%2Fyoutube.com%2F%3Fa%3D1%26b%3D2", html)

    def test_nova_aba(self):
        html = new_tab_html(None, None, [{"url": "https://a.com", "titulo": "Artigo"}],
                            now=datetime(2026, 1, 1, 9, 30))
        self.assertIn("Bom dia", html)
        self.assertIn("Artigo", html)
        self.assertIn("/acao/sessao", html)
        self.assertIn("Enter your focus mode.", html)
        html = new_tab_html("Relatório", "12:00", [], now=datetime(2026, 1, 1, 21, 0))
        self.assertIn("Boa noite", html)
        self.assertNotIn("/acao/sessao", html)


class TestContador(unittest.TestCase):
    def test_nova_aba_conta_sozinha(self):
        html = new_tab_html("Relatório", "24:59", [], ends_at=1_800_000_000.0)
        self.assertIn('class="restante">24:59<', html)
        self.assertIn("const end = 1800000000000", html)
        self.assertIn("setInterval(tick, 1000)", html)
        self.assertIn("sessão concluída", html)

    def test_pausa_conta_sozinha(self):
        html = block_html("x.com", "https://x.com", "Ler", "05:00", 5, ends_at=1_800_000_000.0)
        self.assertIn('class="restante">05:00<', html)
        self.assertIn("A sessão terminou.", html)

    def test_comandos_na_pagina_inicial(self):
        html = new_tab_html(None, None, [])
        self.assertIn("Comandos úteis", html)
        self.assertIn("<kbd>Ctrl</kbd><kbd>Shift</kbd><kbd>F</kbd>", html)
        self.assertNotIn("Na barra de comandos", html)
        mac = new_tab_html(None, None, [], mac=True)
        self.assertIn("<kbd>⌘</kbd><kbd>K</kbd>", mac)
        self.assertIn("<kbd>⌃</kbd><kbd>⇥</kbd>", mac)  # próxima aba no Mac
        self.assertNotIn("<kbd>Ctrl</kbd>", mac)

    def test_sem_sessao_sem_script(self):
        self.assertNotIn("<script>", new_tab_html(None, None, []))


class TestCoala(unittest.TestCase):
    def test_coala(self):
        html = koala_html("escuro", 0)
        self.assertIn(FECHAR, html)
        self.assertIn(FRASES[0], html)
        self.assertIn("@keyframes balanca", html)
        self.assertIn(FRASES[1], koala_html("claro", 1))
        self.assertIn(FRASES[0], koala_html("claro", len(FRASES)))  # volta ao começo


class TestAtualizacao(unittest.TestCase):
    def test_versoes(self):
        self.assertEqual(V.parse_version("v0.1.10"), (0, 1, 10))
        self.assertEqual(V.parse_version("1.2"), (1, 2, 0))
        self.assertEqual(V.parse_version("v2.0.0-beta"), (2, 0, 0))
        self.assertTrue(V.is_newer("v0.1.10", "0.1.9"))
        self.assertFalse(V.is_newer("v0.1.1", "0.1.1"))
        self.assertFalse(V.is_newer("v0.1.0", "0.1.1"))

    def test_instalador_certo(self):
        self.assertEqual(V.asset_name("Windows", "AMD64"), "MODO-Setup-windows.exe")
        self.assertEqual(V.asset_name("Darwin", "arm64"), "MODO-macos-arm64.dmg")
        self.assertEqual(V.asset_name("Darwin", "x86_64"), "MODO-macos-x86_64.dmg")
        self.assertEqual(V.asset_name("Darwin", "x86_64", translated=True), "MODO-macos-arm64.dmg")
        self.assertEqual(V.asset_name("Linux", "x86_64"), "MODO-linux.tar.gz")
        self.assertEqual(V.fallback_asset("MODO-macos-arm64.dmg"), "MODO-macos-x86_64.dmg")
        self.assertIsNone(V.fallback_asset("MODO-linux.tar.gz"))
        self.assertTrue(V.can_auto_install("Windows", True))
        self.assertFalse(V.can_auto_install("Windows", False))
        self.assertFalse(V.can_auto_install("Darwin", True))

    def test_release_e_impressoes(self):
        rel = {"assets": [{"name": "MODO-linux.tar.gz", "browser_download_url": "https://x/linux"}]}
        self.assertEqual(V.find_asset(rel, "MODO-linux.tar.gz"), "https://x/linux")
        self.assertIsNone(V.find_asset(rel, "MODO-Setup-windows.exe"))
        h = "a" * 64
        sums = V.parse_sums(f"{h}  MODO-Setup-windows.exe\n{'b' * 64} *MODO-linux.tar.gz\nlixo\n")
        self.assertEqual(sums, {"MODO-Setup-windows.exe": h, "MODO-linux.tar.gz": "b" * 64})
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "x.bin"
            f.write_bytes(b"modo")
            self.assertEqual(V.sha256_file(f), hashlib.sha256(b"modo").hexdigest())

    def test_quando_verificar(self):
        self.assertTrue(V.should_check(0, 100_000, True))
        self.assertFalse(V.should_check(90_000, 100_000, True))
        self.assertFalse(V.should_check(0, 100_000, False))
        self.assertTrue(V.should_check(90_000, 100_000, False, force=True))


class TestV020(unittest.TestCase):
    def test_bloqueador(self):
        self.assertTrue(adblock.should_block("securepubads.doubleclick.net", "g1.globo.com"))
        self.assertTrue(adblock.should_block("www.googletagmanager.com", "exemplo.com.br"))
        self.assertFalse(adblock.should_block("cdn.exemplo.com", "www.exemplo.com"))
        self.assertFalse(adblock.should_block("doubleclick.net", "doubleclick.net"))  # o próprio site
        self.assertFalse(adblock.should_block("doubleclick.net", "news.site.com", ["site.com"]))
        self.assertFalse(adblock.should_block("fonts.googleapis.com", "exemplo.com"))

    def test_so_estes_sites(self):
        s = FocusSession("Escrever", 25, now=0, only_sites=["docs.google.com", "www.github.com"])
        self.assertFalse(s.should_block("docs.google.com", ["youtube.com"], now=1))
        self.assertFalse(s.should_block("gist.github.com", [], now=1))
        self.assertTrue(s.should_block("wikipedia.org", [], now=1))
        self.assertTrue(s.should_block("youtube.com", [], now=1))
        s.allow_for("pt.wikipedia.org", [], 5, now=1)
        self.assertFalse(s.should_block("pt.wikipedia.org", [], now=100))
        self.assertEqual(s.summary(now=60)["so_estes_sites"], ["docs.google.com", "github.com"])

    def test_sites_digitados_e_nomes(self):
        self.assertEqual(parse_sites("docs.google.com, https://www.github.com/x  wikipedia.org;;"),
                         ["docs.google.com", "github.com", "wikipedia.org"])
        self.assertEqual(parse_sites("relatório"), [])
        self.assertEqual(unique_name(set(), "a.pdf"), "a.pdf")
        self.assertEqual(unique_name({"a.pdf", "a (1).pdf"}, "a.pdf"), "a (2).pdf")
        self.assertEqual(unique_name({"LEIAME"}, "LEIAME"), "LEIAME (1)")

    def test_semana(self):
        from datetime import datetime, timedelta
        now = datetime(2026, 12, 2, 18, 0)
        sess = [
            {"inicio": (now - timedelta(days=1)).timestamp(), "duracao_s": 1500, "avaliacao": "sim",
             "distracoes_evitadas": 2, "anuncios_bloqueados": 5, "sites": [["a.com", 900], ["b.com", 300]]},
            {"inicio": (now - timedelta(days=1, hours=3)).timestamp(), "duracao_s": 3000, "avaliacao": "nao",
             "sites": [["a.com", 600]]},
            {"inicio": (now - timedelta(days=9)).timestamp(), "duracao_s": 9999},  # fora da semana
        ]
        w = week_stats(sess, now)
        self.assertEqual(w["sessoes"], 2)
        self.assertEqual(w["total_s"], 4500)
        self.assertEqual(w["respostas"], {"sim": 1, "em_parte": 0, "nao": 1})
        self.assertEqual(w["sites"][0], ["a.com", 1500])
        self.assertEqual(len(w["dias"]), 7)
        self.assertEqual(w["dias"][-1]["data"], "2026-12-02")

    def test_historico_e_intencoes(self):
        with tempfile.TemporaryDirectory() as d:
            st = Store(d)
            st.add_history("https://a.com/x", "Artigo sobre foco")
            st.add_history("https://a.com/x", "Artigo sobre foco")  # repetido seguido não duplica
            st.add_history("https://b.com", "Outra")
            self.assertEqual(len(st.history), 2)
            self.assertEqual(st.search_history("FOCO")[0]["url"], "https://a.com/x")
            st.remember_intention("Ler", 25, [])
            st.remember_intention("Escrever", 50, ["docs.google.com"])
            st.remember_intention("ler", 90, [])
            self.assertEqual([i["intencao"] for i in st.recent_intentions()], ["ler", "Escrever"])
            st.clear_history()
            self.assertEqual(Store(d).history, [])


class TestV030(unittest.TestCase):
    def test_calculadora(self):
        casos = {"15% de 230": "34,5", "(3+4)*2": "14", "2^10": "1.024", "5x3": "15", "raiz(16)": "4",
                 "230*15%": "34,5", "1.234,5 + 0,5": "1.235", "37 c em f": "98,6 °F", "10 km em mi": "6,2137 mi"}
        for texto, esperado in casos.items():
            self.assertEqual(evaluate(texto), esperado, texto)
        for texto in ["github", "2024", "1/0", "olá", "9**999", ""]:
            self.assertIsNone(evaluate(texto), texto)

    def test_atalhos_de_busca(self):
        from modo.util import to_url
        atalhos = {"w": "https://pt.wikipedia.org/w/index.php?search=", "m": "https://x.com/s/%s/fim"}
        self.assertEqual(to_url("w foco total", SEARCH, atalhos), "https://pt.wikipedia.org/w/index.php?search=foco+total")
        self.assertEqual(to_url("m café", SEARCH, atalhos), "https://x.com/s/caf%C3%A9/fim")
        self.assertEqual(to_url("w", SEARCH, atalhos), SEARCH + "w")  # sem termo: busca normal
        self.assertEqual(to_url("github.com", SEARCH, atalhos), "https://github.com")

    def test_completar_restaurar(self):
        with tempfile.TemporaryDirectory() as d:
            st = Store(d)
            for u in ["https://github.com/a", "https://github.com/b", "https://gist.github.com", "https://gitlab.com"]:
                st.add_history(u, u)
            self.assertEqual(st.complete_host("git"), "github.com")
            self.assertEqual(st.complete_host("gitl"), "gitlab.com")
            self.assertIsNone(st.complete_host("g"))
            self.assertIsNone(st.complete_host("github.com"))
            st.save_tabs([{"url": "https://a.com", "titulo": "A"}, {"url": "", "titulo": "vazia"}], 0)
            self.assertEqual(Store(d).load_tabs(), ([{"url": "https://a.com", "titulo": "A"}], 0))
            st.save_active_session({"intencao": "Ler", "inicio": 1, "minutos": 25})
            self.assertEqual(Store(d).active_session()["intencao"], "Ler")
            st.save_active_session(None)
            self.assertIsNone(Store(d).active_session())


class TestPlugins(unittest.TestCase):
    def _plugin(self, d, pasta="p1", **data):
        folder = pathlib.Path(d) / pasta
        folder.mkdir()
        files = data.pop("_files", {})
        for name, content in files.items():
            (folder / name).write_text(content, encoding="utf-8")
        (folder / "plugin.json").write_text(json.dumps(data), encoding="utf-8")
        return folder

    def test_carrega_e_decide_onde_roda(self):
        with tempfile.TemporaryDirectory() as d:
            self._plugin(d, "yt", nome="YT", sites=["youtube.com"], quando="em_sessao", estilo="a.css",
                         _files={"a.css": "#c{display:none}"})
            self._plugin(d, "ruim", descricao="sem nome")
            (pathlib.Path(d) / "solto.txt").write_text("x")
            found = PL.load_plugins(pathlib.Path(d))
            self.assertEqual([p.id for p in found], ["yt"])
            yt = found[0]
            self.assertTrue(yt.runs_on("m.youtube.com", True))
            self.assertFalse(yt.runs_on("m.youtube.com", False))
            self.assertFalse(yt.runs_on("notyoutube.com", True))
            self.assertIn("#c{display:none}", yt.page_js())

    def test_nao_le_arquivos_fora_da_pasta(self):
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "segredo.txt").write_text("senha")
            p = PL.load_plugin(self._plugin(d, "x", nome="X", sites=["*"], script="../segredo.txt"))
            self.assertEqual(p.script, "")

    def test_comandos_eventos_e_quando_invalidos(self):
        with tempfile.TemporaryDirectory() as d:
            p = PL.load_plugin(self._plugin(d, "x", nome="X", quando="talvez",
                                            comandos=[{"nome": "A", "abrir": "https://a"}, {"nome": "B"}, "c"],
                                            eventos={"reflect": {"mensagem": "oi"}, "outro": {}}))
            self.assertEqual(p.quando, "sempre")
            self.assertEqual([c["nome"] for c in p.comandos], ["A"])
            self.assertEqual(list(p.eventos), ["reflect"])

    def test_exemplos_validos(self):
        exemplos = PL.load_plugins(pathlib.Path("modo/plugins_exemplo"))
        self.assertEqual(len(exemplos), 4)

    def test_web_store_e_crx(self):
        eid = "eimadpbcbfnmbkopoojfekhnkhdbieeh"
        self.assertEqual(PL.webstore_id(f"https://chromewebstore.google.com/detail/dark-reader/{eid}?hl=pt"), eid)
        self.assertEqual(PL.webstore_id(eid), eid)
        self.assertIsNone(PL.webstore_id("https://example.com"))
        self.assertIn(f"id%3D{eid}", PL.crx_download_url(eid))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("manifest.json", json.dumps({
                "manifest_version": 3, "name": "__MSG_nome__", "version": "1.2", "default_locale": "pt_BR",
                "permissions": ["storage", "tabs"], "host_permissions": ["<all_urls>"]}))
            z.writestr("_locales/pt_BR/messages.json", json.dumps({"nome": {"message": "Leitor Escuro"}}))
        zdata = buf.getvalue()
        crx3 = b"Cr24" + struct.pack("<II", 3, 5) + b"12345" + zdata
        crx2 = b"Cr24" + struct.pack("<III", 2, 3, 2) + b"abcde" + zdata
        self.assertEqual(PL.crx_to_zip(crx3), zdata)
        self.assertEqual(PL.crx_to_zip(crx2), zdata)
        self.assertEqual(PL.crx_to_zip(zdata), zdata)
        with self.assertRaises(ValueError):
            PL.crx_to_zip(b"nada")
        resumo = PL.manifest_summary(crx3)
        self.assertEqual((resumo["nome"], resumo["versao"], resumo["manifesto"]), ("Leitor Escuro", "1.2", 3))
        textos = PL.describe_permissions(resumo)
        self.assertEqual(textos[0], "ler e alterar todas as páginas que você abre")
        self.assertIn("ver suas abas", textos)
        with tempfile.TemporaryDirectory() as d:
            zipfile.ZipFile(io.BytesIO(zdata)).extractall(d)
            self.assertEqual(PL.manifest_summary(pathlib.Path(d))["nome"], "Leitor Escuro")


class TestTema(unittest.TestCase):
    def test_escolha_automatica(self):
        self.assertEqual(pick_palette("auto", False, 10), "claro")
        self.assertEqual(pick_palette("auto", False, 21), "noite")
        self.assertEqual(pick_palette("auto", False, 3), "noite")
        self.assertEqual(pick_palette("auto", True, 10), "escuro")
        self.assertEqual(pick_palette("claro", True, 23), "claro")  # preferência manda
        self.assertEqual(pick_palette("qualquer", False, 12), "claro")

    def test_paletas_completas(self):
        keys = set(PALETTES["claro"])
        for name, pal in PALETTES.items():
            self.assertEqual(set(pal), keys, name)
            qss = build_style(name)
            self.assertNotIn("$", qss)
            self.assertIn(pal["bg"], qss)

    def test_paginas_seguem_o_tema(self):
        html = new_tab_html(None, None, [], theme="escuro")
        self.assertIn(PALETTES["escuro"]["bg"], html)
        self.assertIn("color-scheme:dark", html)
        html = block_html("x.com", "https://x.com", "Ler", "05:00", 5, theme="noite")
        self.assertIn(PALETTES["noite"]["bg"], html)



class TestV040(unittest.TestCase):
    """Grupos, marcações, perfis, janela privada e resumo."""

    def setUp(self):
        import os
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("MODO_HOME")
        os.environ["MODO_HOME"] = self.tmp.name
        self.store = Store(pathlib.Path(self.tmp.name))

    def tearDown(self):
        import os
        if self.old is None:
            os.environ.pop("MODO_HOME", None)
        else:
            os.environ["MODO_HOME"] = self.old
        self.tmp.cleanup()

    def test_grupos(self):
        g = self.store.save_group("  Relatório   de vendas ", [{"url": "https://a.com", "titulo": "A"}, {"url": ""}])
        self.assertEqual(g["nome"], "Relatório de vendas")
        self.assertEqual(len(g["abas"]), 1)
        self.store.save_group("relatório de vendas", [{"url": "https://b.com"}, {"url": "https://c.com"}])
        self.assertEqual(len(self.store.groups()), 1)  # mesmo nome substitui
        self.assertEqual(len(self.store.groups()[0]["abas"]), 2)
        self.store.remove_group("relatório de vendas")
        self.assertEqual(self.store.groups(), [])

    def test_marcacoes(self):
        self.assertTrue(self.store.add_highlight("https://a.com/x#topo", "X", " um trecho "))
        self.assertFalse(self.store.add_highlight("https://a.com/x", "X", "um trecho"))  # repetido, mesma página
        self.assertFalse(self.store.add_highlight("https://a.com/x", "X", "   "))
        self.assertEqual(self.store.page_highlights("https://a.com/x#outra"), ["um trecho"])
        self.store.remove_highlight("https://a.com/x", "um trecho")
        self.assertEqual(self.store.highlights(), {})

    def test_perfis(self):
        from modo.config import create_profile, list_profiles, profile_name
        self.store.config["tema"] = "escuro"
        self.store.save_config()
        a = create_profile("Trabalho")
        self.assertEqual(create_profile("trabalho"), a)  # não duplica
        b = create_profile("Pessoal & Família")
        self.assertEqual([p["nome"] for p in list_profiles()], ["Pessoal & Família", "Trabalho"])
        self.assertEqual(profile_name(a), "Trabalho")
        self.assertEqual(profile_name(pathlib.Path(self.tmp.name)), "")
        self.assertEqual(Store(b).config["tema"], "escuro")  # leva as preferências do principal
        self.assertEqual(Store(b).groups(), [])
        with self.assertRaises(ValueError):
            create_profile("   ")

    def test_pasta_privada(self):
        import shutil
        from modo.config import private_dir
        self.store.save_state(versao_vista="x", sessao_ativa={"intencao": "a"})
        d = private_dir(pathlib.Path(self.tmp.name))
        try:
            priv = Store(d)
            self.assertFalse(priv.config["guardar_historico"])
            self.assertFalse(priv.config["restaurar_abas"])
            self.assertIsNone(priv.active_session())
            self.assertEqual(priv.load_state()["versao_vista"], "x")
        finally:
            shutil.rmtree(d)

    def test_resumo_local(self):
        from modo import resumo as RS
        texto = ("O foco profundo exige períodos longos sem interrupções. "
                 "Notificações constantes quebram o foco profundo e cansam a mente. "
                 "Gatos dormem bastante durante o dia em lugares quentes da casa. "
                 "Blocos de tempo no calendário protegem o foco profundo das interrupções. "
                 "Pausas curtas devolvem a energia para mais um período de foco profundo. "
                 "O tempo estava nublado na terça-feira passada em várias cidades.")
        r = RS.summarize(texto, 3)
        self.assertEqual(len(r), 3)
        self.assertTrue(all("foco" in s for s in r))
        self.assertEqual(r, sorted(r, key=texto.index))  # mantém a ordem do texto
        self.assertEqual(RS.summarize("Curto demais.", 3), [])

    def test_resumo_ia(self):
        from modo import resumo as RS
        body = json.loads(RS.ai_request_body("T", "x" * 100_000, "claude-haiku-5-5"))
        self.assertEqual(body["model"], "claude-haiku-5-5")
        self.assertLess(len(body["messages"][0]["content"]), 61_000)
        raw = json.dumps({"content": [{"type": "text", "text": "- Primeiro ponto\n\n- Segundo ponto"}]}).encode()
        self.assertEqual(RS.parse_ai_response(raw), ["Primeiro ponto", "Segundo ponto"])

    def test_paginas_novas(self):
        from modo.pages import highlights_html
        html = new_tab_html(None, None, [], groups=[{"nome": "Estudar <inglês>", "abas": [{"url": "u"}]}],
                            profile="Trabalho")
        self.assertIn("Estudar &lt;inglês&gt;", html)
        self.assertIn("grupo?op=abrir&nome=Estudar%20%3Cingl%C3%AAs%3E", html)
        self.assertIn("Trabalho", html)
        h = highlights_html("claro", {"https://a.com": {"titulo": "A", "marcas": [{"texto": "<b>x</b>", "criado": 1}]}})
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", h)
        self.assertIn("Nenhuma marcação", highlights_html("claro", {}))



class TestV050(unittest.TestCase):
    """Apresentação, sugestões, favoritos e senhas."""

    def setUp(self):
        import os
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)
        self.old = os.environ.get("MODO_COFRE")
        os.environ["MODO_COFRE"] = "memoria"

    def tearDown(self):
        import os
        if self.old is None:
            os.environ.pop("MODO_COFRE", None)
        else:
            os.environ["MODO_COFRE"] = self.old
        self.tmp.cleanup()

    def _chrome(self, base, folder="Default"):
        prof = base / "google-chrome" / folder
        prof.mkdir(parents=True)
        (prof / "Bookmarks").write_text(json.dumps({"roots": {
            "bookmark_bar": {"type": "folder", "name": "Bookmarks bar", "children": [
                {"type": "url", "name": "GitHub", "url": "https://github.com/"},
                {"type": "folder", "name": "Estudo", "children": [
                    {"type": "url", "name": "Dicio", "url": "https://www.dicio.com.br/"},
                    {"type": "url", "name": "Config", "url": "chrome://settings"}]}]},
            "other": {"type": "folder", "name": "Other", "children": []}}}), encoding="utf-8")
        (base / "google-chrome" / "Local State").write_text(json.dumps(
            {"profile": {"info_cache": {folder: {"name": "Pessoal"}}}}), encoding="utf-8")
        return prof / "Bookmarks"

    def test_favoritos_do_chrome(self):
        from modo import importar as IM
        path = self._chrome(self.dir)
        items = IM.read_bookmarks(path)
        self.assertEqual([i["titulo"] for i in items], ["GitHub", "Dicio"])  # chrome:// fica de fora
        self.assertEqual(items[1]["pasta"], "Barra de favoritos / Estudo")
        found = IM.find_browser_profiles(self.dir, "linux")
        self.assertEqual(found, [{"navegador": "Chrome", "perfil": "Pessoal", "arquivo": path, "total": 2}])
        self.assertEqual(IM.find_browser_profiles(self.dir / "nada", "linux"), [])
        store = Store(self.dir / "modo")
        self.assertEqual(store.add_favorites(items), 2)
        self.assertEqual(store.add_favorites(items), 0)  # não repete
        self.assertEqual([f["titulo"] for f in store.search_favorites("dic")], ["Dicio"])
        self.assertEqual(store.search_favorites(""), [])
        store.remove_favorite("https://github.com/")
        self.assertEqual(len(store.favorites()), 1)

    def test_csv_de_senhas(self):
        from modo import importar as IM
        chrome = ("﻿name,url,username,password,note\n"
                  "github.com,https://github.com/login,joao,s3nha,\n"
                  "app,android://abc@com.app/,joao,x,\n"
                  "vazio,https://a.com/,joao,,\n")
        rows = IM.parse_passwords_csv(chrome)
        self.assertEqual(rows, [{"url": "https://github.com/login", "senha": "s3nha", "usuario": "joao", "nome": "github.com"}])
        firefox = '"url","username","password","httpRealm"\n"https://b.com","ana","p,1",""\n'
        self.assertEqual(IM.parse_passwords_csv(firefox)[0]["senha"], "p,1")
        with self.assertRaises(ValueError):
            IM.parse_passwords_csv("a,b\n1,2\n")

    def test_cofre(self):
        from modo.cofre import Vault, matches, site_of
        self.assertEqual(site_of("https://www.Site.com/x"), "site.com")
        self.assertTrue(matches("site.com", "login.site.com"))
        self.assertTrue(matches("site.com", "www.site.com"))
        self.assertFalse(matches("login.site.com", "site.com"))
        self.assertFalse(matches("site.com", "outrosite.com"))
        v = Vault(self.dir)
        self.assertTrue(v.add("https://www.site.com/entrar", "joao", "um"))
        self.assertTrue(v.add("https://site.com/", "joao", "dois"))  # mesmo site e usuário: atualiza
        self.assertEqual(len(v.all()), 1)
        entry = v.logins_for("conta.site.com")[0]
        self.assertEqual(v.password(entry["id"]), "dois")
        self.assertNotIn("dois", (self.dir / "senhas.json").read_text())  # nada legível no disco
        self.assertEqual(v.import_rows([{"url": "https://b.com", "usuario": "", "senha": "x"}]), 1)
        v.remove(entry["id"])
        self.assertIsNone(v.password(entry["id"]))
        self.assertEqual([i["site"] for i in v.all()], ["b.com"])

    def test_cofre_indisponivel(self):
        import os
        from modo import cofre
        os.environ["MODO_COFRE"] = ""
        v = cofre.Vault(self.dir)
        v.backend = cofre._Backend()  # nenhum cofre do sistema
        self.assertFalse(v.add("https://a.com", "u", "p"))
        self.assertEqual(v.all(), [])

    def test_paginas(self):
        from modo.pages import favorites_html, feedback_html, import_html, welcome_html
        w = welcome_html("claro", "Chrome")
        self.assertEqual(w.count('class="step'), 4)
        self.assertIn("Trazer favoritos e senhas do Chrome", w)
        self.assertNotIn("Trazer favoritos", welcome_html("claro", ""))
        f = feedback_html("claro", "0.5.0", "Linux <6>", email=False)
        self.assertIn("MODO 0.5.0 · Linux &lt;6&gt;", f)
        self.assertNotIn('value="email"', f)
        self.assertIn('value="email"', feedback_html("claro", "0.5.0", "x", email=True))
        i = import_html("claro", [], 0, "", False, [])
        self.assertIn("libsecret-tools", i)
        fav = favorites_html("claro", [{"titulo": "<b>", "url": "https://a.com", "pasta": "Estudo"}])
        self.assertIn("&lt;b&gt;", fav)
        self.assertIn("Estudo", fav)


if __name__ == "__main__":
    unittest.main()
