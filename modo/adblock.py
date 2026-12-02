"""Bloqueador de anúncios e rastreadores: uma lista enxuta de domínios conhecidos.

Só bloqueia pedidos de TERCEIROS: um site nunca é bloqueado dentro dele mesmo
(abrir doubleclick.net diretamente funciona). Sem dependência do Qt.
"""

AD_DOMAINS = frozenset("""
doubleclick.net googlesyndication.com googleadservices.com adservice.google.com
pagead2.googlesyndication.com googletagservices.com google-analytics.com
analytics.google.com googletagmanager.com
amazon-adsystem.com aax.amazon-adsystem.com
adnxs.com adsrvr.org criteo.com criteo.net taboola.com outbrain.com
scorecardresearch.com pubmatic.com rubiconproject.com openx.net casalemedia.com
moatads.com quantserve.com quantcount.com hotjar.com hotjar.io
adform.net bidswitch.net smartadserver.com teads.tv yieldmo.com sharethrough.com
3lift.com triplelift.com indexww.com media.net contextweb.com lijit.com
sovrn.com gumgum.com spotxchange.com spotx.tv springserve.com zedo.com
adroll.com adsymptotic.com bluekai.com krxd.net exelator.com demdex.net
everesttech.net mathtag.com rlcdn.com agkn.com crwdcntrl.net tapad.com
adition.com serving-sys.com flashtalking.com doubleverify.com adsafeprotected.com
ads-twitter.com ads.linkedin.com analytics.tiktok.com ads.tiktok.com
bat.bing.com clarity.ms mgid.com revcontent.com zergnet.com
mc.yandex.ru adfox.ru popads.net popcash.net propellerads.com
onclickads.net exoclick.com juicyads.com trafficjunky.com adsterra.com
hotjar-cdn.com mouseflow.com fullstory.com crazyegg.com luckyorange.com
segment.io segment.com mixpanel.com amplitude.com heap.io optimizely.com
newrelic.com nr-data.net chartbeat.com chartbeat.net parsely.com
""".split())


def _base(host: str) -> str:
    """Domínio 'registrável' aproximado: as duas últimas partes (três para .com.br etc.)."""
    parts = host.lower().strip(".").split(".")
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in ("com", "net", "org", "gov", "edu", "co"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def is_ad_host(host: str) -> bool:
    host = host.lower().strip(".")
    while host:
        if host in AD_DOMAINS:
            return True
        if "." not in host:
            return False
        host = host.split(".", 1)[1]
    return False


def should_block(request_host: str, first_party_host: str, exceptions: list[str] | tuple = ()) -> bool:
    """True se o pedido deve ser bloqueado.

    request_host: domínio do recurso pedido (script, imagem...);
    first_party_host: domínio da página aberta;
    exceptions: sites onde a pessoa desligou o bloqueador.
    """
    if not request_host or not first_party_host:
        return False
    first = first_party_host.lower()
    if first.startswith("www."):
        first = first[4:]
    if any(first == e or first.endswith("." + e) for e in exceptions):
        return False
    if _base(request_host) == _base(first):
        return False  # o próprio site
    return is_ad_host(request_host)
