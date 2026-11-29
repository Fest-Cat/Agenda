#!/usr/bin/env python3
"""
FestCat · Genera les imatges de l'agenda per a Instagram (carrusel 1080x1350).

Pas 1 · veure la llista numerada d'un període:
    python instagram/generate.py 2026-12 --llista
Pas 2 · generar les imatges només amb els destacats:
    python instagram/generate.py 2026-12 --seleccio "1,3,5-8"     (només aquests)
    python instagram/generate.py 2026-12 --seleccio "!2,4"        (tots menys aquests)
    python instagram/generate.py 2026-12                          (a l'ordinador et pregunta quins vols)

Període: 2026-12 (mes) · 2026-12-07..2026-12-13 (rang) · buit = mes vinent.
Llegeix l'endpoint públic de l'Apps Script (només files amb la casella "Web" marcada).
Resultat a instagram/sortida/: 01_portada.png, 02_agenda.png ..., NN_final.png i text_publicacio.txt
"""
import argparse
import calendar
import datetime as dt
import html
import json
import math
import os
import re
import sys
import unicodedata
import urllib.request

# ───────────────────────── CONFIGURACIÓ (el que potser voldràs canviar) ─────────────────────────
API_URL = os.environ.get(
    "FESTCAT_API",
    "https://script.google.com/macros/s/AKfycbwcgUJ-nqnFKwoJ_b-QYjw_EGxbcdRcKfPHyCvQeIdLBDCiw_fWCD1WcMa-m-sPtkQ13A/exec",
)
FILES_MAX_PER_IMATGE = 6          # màxim de tiquets per imatge
ARTISTES_MAX = 3                  # artistes que es mostren abans de "+N més"
MOSTRA_TIPUS = True               # etiqueta Festival / Concert / Festa major dins del tiquet (com a la web)
ESPAI_LOGO = 190                  # px reservats a la dreta del tiquet per al logo del festival (0 = fer servir l'espai pel text)
WEB_URL = ""                      # p. ex. "fest.cat" -> surt a la imatge final i al text. Buit = no es mostra
CORREU = "contacte.festcat@gmail.com"
INSTAGRAM = "@fest.cat"
HASHTAGS = "#MúsicaCatalana #FestCat #FestivalsCatalans #MúsicaEnViu #Agenda"
AMPLADA, ALCADA = 1080, 1350      # format 4:5
# ─────────────────────────────────────────────────────────────────────────────────────────────

CARPETA = os.path.dirname(os.path.abspath(__file__))
SORTIDA = os.path.join(CARPETA, "sortida")
LOGOS = os.path.join(CARPETA, "assets", "logos")   # opcional: un PNG per festival, p. ex. festival-accents.png

MESOS = ["gener", "febrer", "març", "abril", "maig", "juny", "juliol",
         "agost", "setembre", "octubre", "novembre", "desembre"]
DIES = ["dilluns", "dimarts", "dimecres", "dijous", "divendres", "dissabte", "diumenge"]
CLASSE_TIPUS = {"Festival": "festival", "Concert": "concert", "Festa major": "festa"}


# ───────────────────────────────────── Dades ─────────────────────────────────────
def carrega_events(ruta_json=None):
    if ruta_json:
        with open(ruta_json, encoding="utf-8") as f:
            dades = json.load(f)
    else:
        req = urllib.request.Request(API_URL, headers={"User-Agent": "festcat-agenda/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            dades = json.loads(r.read().decode("utf-8"))
    if not dades.get("ok"):
        sys.exit("L'endpoint ha respost amb error: %s" % dades.get("error"))
    return dades["events"]


def interpreta_periode(text):
    text = (text or "").strip()
    if not text:  # mes vinent
        avui = dt.date.today()
        any_, mes = (avui.year + 1, 1) if avui.month == 12 else (avui.year, avui.month + 1)
        text = "%04d-%02d" % (any_, mes)
    if ".." in text:
        a, b = text.split("..", 1)
        return dt.date.fromisoformat(a.strip()), dt.date.fromisoformat(b.strip())
    try:
        any_, mes = [int(x) for x in text.split("-")]
        inici = dt.date(any_, mes, 1)
    except ValueError:
        sys.exit("Període no vàlid: usa 2026-12 o 2026-12-07..2026-12-13")
    return inici, dt.date(any_, mes, calendar.monthrange(any_, mes)[1])


def filtra(events, inici, fi):
    out = []
    for e in events:
        try:
            d = dt.date.fromisoformat(e["data"])
        except (KeyError, ValueError):
            continue
        if inici <= d <= fi:
            e = dict(e)
            e["_d"] = d
            out.append(e)
    ordre = {"Festival": 0, "Festa major": 1, "Concert": 2}
    out.sort(key=lambda e: (e["_d"], ordre.get(e.get("tipus"), 9), e.get("nom", "").lower()))
    return out


def es_mes_complet(inici, fi):
    return (inici.year, inici.month) == (fi.year, fi.month) and inici.day == 1 \
        and fi.day == calendar.monthrange(fi.year, fi.month)[1]


def reparteix(events, max_per_pagina):
    """Reparteix de manera equilibrada (evita una última imatge amb un sol tiquet)."""
    n = len(events)
    pagines = max(1, math.ceil(n / max_per_pagina))
    per = math.ceil(n / pagines)
    return [events[i:i + per] for i in range(0, n, per)]


# ───────────────────────────────────── Llista i selecció ─────────────────────────────────────
def linia_llista(i, e):
    return "%2d. %02d/%02d · %s — %s (%s)" % (i, e["_d"].day, e["_d"].month, e.get("nom", ""),
                                               e.get("artistes", ""), e.get("municipi", ""))


def llista_text(events):
    return "\n".join(linia_llista(i, e) for i, e in enumerate(events, 1))


def llista_markdown(events, inici, fi):
    f = ["## Esdeveniments %s → %s" % (inici, fi), "",
         "| # | Data | Nom | Artistes | Municipi |", "|--:|---|---|---|---|"]
    for i, e in enumerate(events, 1):
        c = lambda s: str(s or "").replace("|", "/")
        f.append("| %d | %02d/%02d | %s | %s | %s |" % (i, e["_d"].day, e["_d"].month, c(e.get("nom")),
                                                         c(e.get("artistes")), c(e.get("municipi"))))
    f += ["", "Ara torna a executar el workflow amb **accio = imatges** i, a *seleccio*, els números que vols "
              "(p. ex. `1,3,5-8`, o `!2,4` per a tots menys aquests)."]
    return "\n".join(f)


def tria(events, text):
    text = (text or "").strip()
    if not text:
        return events
    excloure = text[0] in "!-"
    if excloure:
        text = text[1:]
    nums = set()
    for part in re.split(r"[,;\s]+", text):
        if not part:
            continue
        m = re.fullmatch(r"(\d+)-(\d+)", part)
        if m:
            nums.update(range(int(m.group(1)), int(m.group(2)) + 1))
        elif part.isdigit():
            nums.add(int(part))
        else:
            sys.exit("Selecció no vàlida: '%s'. Exemples: 1,3,5-8  ·  !2,4" % part)
    fora = sorted(n for n in nums if n < 1 or n > len(events))
    if fora:
        sys.exit("Aquests números no existeixen (hi ha %d esdeveniments): %s" % (len(events), fora))
    return [e for i, e in enumerate(events, 1) if (i in nums) != excloure]


# ───────────────────────────────────── HTML ─────────────────────────────────────
def esc(s):
    return html.escape(str(s or ""), quote=True)


def titol_periode(inici, fi):
    if (inici.year, inici.month) == (fi.year, fi.month):
        return MESOS[inici.month - 1].upper()
    return "%s–%s" % (MESOS[inici.month - 1][:3].upper(), MESOS[fi.month - 1][:3].upper())


def text_rang(inici, fi):
    return "DEL %02d/%02d AL %02d/%02d" % (inici.day, inici.month, fi.day, fi.month)


def artistes_curt(txt):
    llista = [a.strip() for a in str(txt or "").split(",") if a.strip()]
    if len(llista) <= ARTISTES_MAX:
        return ", ".join(llista)
    return "%s +%d més" % (", ".join(llista[:ARTISTES_MAX]), len(llista) - ARTISTES_MAX)


def slug(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def html_logo_festival(nom):
    """Si existeix assets/logos/<nom-del-festival>.png el posa a la dreta del tiquet; si no, queda en blanc."""
    for ext in ("png", "webp", "jpg", "jpeg", "svg"):
        if os.path.exists(os.path.join(LOGOS, "%s.%s" % (slug(nom), ext))):
            return "<img src='assets/logos/%s.%s' alt=''>" % (slug(nom), ext)
    return ""


CSS = """
@import url('https://fonts.googleapis.com/css2?family=Archivo+Black&family=Archivo:wght@500;600;700;800&display=swap');
:root{--bg:#080b26;--surface:#11153a;--text:#f7f7f2;--muted:#a0a3c8;--coral:#e9846f;--cyan:#23ffeb;--lilac:#b9b6ff;
  --display:'Archivo Black','Arial Black',sans-serif;
  --body:'Archivo','Liberation Sans','Arial',sans-serif;}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:__W__px;height:__H__px;background:var(--bg);overflow:hidden}
.slide{position:relative;width:__W__px;height:__H__px;color:var(--text);font-family:var(--body);
  background:linear-gradient(180deg,rgba(8,11,38,.78) 0%,rgba(8,11,38,.35) 40%,rgba(8,11,38,.55) 100%),
             var(--bg) url('assets/fons.jpg') center/cover no-repeat;}
.t-festival{--c:var(--coral)}.t-concert{--c:var(--cyan)}.t-festa{--c:var(--lilac)}

/* capçalera */
.logo{position:absolute;top:52px;right:64px;width:150px;height:auto}
.cap{position:absolute;top:56px;left:64px;right:250px}
.cap .kicker{font-weight:800;font-size:34px;letter-spacing:.2px;text-transform:uppercase;line-height:1.1}
.cap .kicker b{color:var(--coral);font-weight:800}
.cap .mes{display:block;font-family:var(--display);font-size:150px;line-height:1.12;text-transform:uppercase;
  white-space:nowrap;overflow:hidden;margin-top:6px;letter-spacing:-2px}
.cap .rang{font-weight:800;font-size:32px;margin-top:2px;opacity:.92}
.llista{position:absolute;left:64px;right:64px;display:flex;flex-direction:column;gap:24px}

/* tiquet: mateix disseny que les targetes de la web (escalat) */
.card{--sw:132px;--nr:12px;--b:2px;--bc:color-mix(in srgb,var(--c) 38%,transparent);
  position:relative;isolation:isolate;display:flex;height:var(--ch,128px);border:var(--b) solid transparent;border-radius:26px}
.card::before{content:"";position:absolute;inset:calc(var(--b) * -1);z-index:-1;border-radius:inherit;border:var(--b) solid var(--bc);
  background:linear-gradient(110deg,color-mix(in srgb,var(--c) 10%,var(--surface)),var(--surface) 62%);
  -webkit-mask:radial-gradient(circle var(--nr) at var(--sw) 0,#0000 98%,#000),radial-gradient(circle var(--nr) at var(--sw) 100%,#0000 98%,#000);
  -webkit-mask-composite:source-in;
  mask:radial-gradient(circle var(--nr) at var(--sw) 0,#0000 98%,#000),radial-gradient(circle var(--nr) at var(--sw) 100%,#0000 98%,#000);
  mask-composite:intersect}
.nt,.nb{position:absolute;z-index:2;width:calc(var(--nr) * 2);height:calc(var(--nr) * 2);left:calc(var(--sw) - var(--b) - var(--nr));
  border:var(--b) solid var(--bc);border-radius:50%}
.nt{top:calc(var(--b) * -1 - var(--nr));clip-path:inset(50% 0 0 0)}
.nb{bottom:calc(var(--b) * -1 - var(--nr));clip-path:inset(0 0 50% 0)}
.stub{position:relative;z-index:1;flex:0 0 var(--sw);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;
  color:var(--c);line-height:1;background:color-mix(in srgb,var(--c) 14%,transparent);
  border-right:3px dashed color-mix(in srgb,var(--c) 40%,transparent);border-radius:24px 0 0 24px;
  -webkit-mask:radial-gradient(circle var(--nr) at calc(100% - var(--b)) calc(var(--b) * -1),#0000 98%,#000),radial-gradient(circle var(--nr) at calc(100% - var(--b)) calc(100% + var(--b)),#0000 98%,#000);
  -webkit-mask-composite:source-in;
  mask:radial-gradient(circle var(--nr) at calc(100% - var(--b)) calc(var(--b) * -1),#0000 98%,#000),radial-gradient(circle var(--nr) at calc(100% - var(--b)) calc(100% + var(--b)),#0000 98%,#000);
  mask-composite:intersect}
.stub .wd,.stub .mon{font-size:17px;font-weight:800;letter-spacing:.12em;text-transform:uppercase}
.stub .day{font-family:var(--display);font-size:50px;color:var(--text);margin:4px 0 3px}
.content{flex:1;min-width:0;display:flex;align-items:center;gap:24px;padding:0 24px 0 30px}
.main{flex:1;min-width:0}
.tag{display:inline-block;font-size:15px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;padding:5px 12px;border-radius:8px;
  background:var(--c);color:var(--bg);line-height:1;margin-bottom:9px}
.title{display:block;font-family:var(--display);text-transform:uppercase;font-size:36px;line-height:1.2;white-space:nowrap;overflow:hidden}
.artists{display:block;color:var(--muted);font-size:26px;font-weight:500;line-height:1.3;white-space:nowrap;overflow:hidden;margin-top:3px}
.nologo .tag{margin-bottom:9px}
.logofest{flex:none;width:__LOGO__px;height:92px;display:flex;align-items:center;justify-content:center}
.logofest img{max-width:100%;max-height:100%;object-fit:contain}

/* peu */
.peu{position:absolute;left:0;right:0;bottom:52px;display:flex;justify-content:center;gap:44px;font-weight:600;font-size:27px}
.peu span{display:flex;align-items:center;gap:12px}
.peu svg{width:38px;height:38px}

/* portada */
.portada .centre{position:absolute;left:64px;right:64px;top:0;bottom:0;display:flex;flex-direction:column;justify-content:center;gap:16px}
.portada .logo{position:static;width:320px;display:block;margin-bottom:34px}
.portada .kicker{font-weight:800;font-size:48px;text-transform:uppercase;line-height:1.1}
.portada .kicker b{color:var(--coral);font-weight:800}
.portada .mes{display:block;font-family:var(--display);font-size:250px;line-height:1.12;text-transform:uppercase;white-space:nowrap;overflow:hidden;letter-spacing:-4px}
.portada .rang{font-weight:800;font-size:56px}

/* final */
.final .centre{position:absolute;left:64px;right:64px;top:0;bottom:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:40px;text-align:center}
.final .logo{position:static;width:420px}
.final .web{font-family:var(--display);font-size:46px;text-transform:none}
.final .web small{display:block;font-family:var(--body);font-weight:600;font-size:32px;color:var(--muted);margin-bottom:10px}
"""

SVG_MAIL = ('<svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="12" fill="#f7f7f2"/>'
            '<rect x="5.5" y="7.5" width="13" height="9" rx="1.4" stroke="#080b26" stroke-width="1.5"/>'
            '<path d="M6 8.5l6 4.6 6-4.6" stroke="#080b26" stroke-width="1.5" stroke-linejoin="round"/></svg>')
SVG_IG = ('<svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="12" fill="#f7f7f2"/>'
          '<rect x="6" y="6" width="12" height="12" rx="3.6" stroke="#080b26" stroke-width="1.6"/>'
          '<circle cx="12" cy="12" r="2.9" stroke="#080b26" stroke-width="1.6"/>'
          '<circle cx="15.4" cy="8.6" r=".9" fill="#080b26"/></svg>')

JS = """
function fit(el,min){var s=parseFloat(getComputedStyle(el).fontSize);
  while(el.scrollWidth>el.clientWidth+1&&s>min){s-=1;el.style.fontSize=s+'px';}
  if(el.scrollWidth>el.clientWidth+1){el.style.textOverflow='ellipsis';}}
document.fonts.ready.then(function(){
  document.querySelectorAll('.mes').forEach(function(e){fit(e,40)});
  document.querySelectorAll('.title').forEach(function(e){fit(e,22)});
  document.querySelectorAll('.artists').forEach(function(e){fit(e,18)});
  document.body.setAttribute('data-ready','1');});
"""


def pagina(cos, classe=""):
    css = CSS.replace("__W__", str(AMPLADA)).replace("__H__", str(ALCADA)).replace("__LOGO__", str(ESPAI_LOGO))
    return ("<!doctype html><html lang='ca'><head><meta charset='utf-8'><style>%s</style></head>"
            "<body><div class='slide %s'>%s</div><script>%s</script></body></html>" % (css, classe, cos, JS))


def peu():
    return ("<div class='peu'><span>%s%s</span><span>%s%s</span></div>"
            % (SVG_MAIL, esc(CORREU), SVG_IG, esc(INSTAGRAM)))


def html_tiquet(e):
    d = e["_d"]
    tipus = e.get("tipus", "")
    tag = "<span class='tag'>%s</span>" % esc(tipus) if (MOSTRA_TIPUS and tipus) else ""
    logo = "<div class='logofest'>%s</div>" % html_logo_festival(e.get("nom")) if ESPAI_LOGO else ""
    return ("<article class='card t-%s'><i class='nt'></i><i class='nb'></i>"
            "<div class='stub'><span class='wd'>%s</span><span class='day'>%d</span><span class='mon'>%s</span></div>"
            "<div class='content'><div class='main'>%s<span class='title'>%s</span><span class='artists'>%s</span></div>%s</div>"
            "</article>"
            % (CLASSE_TIPUS.get(tipus, "festival"), esc(DIES[d.weekday()][:3]), d.day, esc(MESOS[d.month - 1][:3]),
               tag, esc(e.get("nom")), esc(artistes_curt(e.get("artistes"))), logo))


def html_agenda(grup, inici, fi):
    rang = "" if es_mes_complet(inici, fi) else "<div class='rang'>%s</div>" % text_rang(inici, fi)
    top = 300 if not rang else 330
    ch = min(150, int((1195 - top - 24 * (len(grup) - 1)) / len(grup)))   # menys tiquets = una mica més alts
    cos = ("<img class='logo' src='assets/logo.png' alt=''>"
           "<div class='cap'><div class='kicker'>L'agenda de <b>%s</b></div>"
           "<span class='mes'>%s</span>%s</div>"
           "<div class='llista' style='top:%dpx;--ch:%dpx'>%s</div>%s"
           % (esc(INSTAGRAM), esc(titol_periode(inici, fi)), rang, top, ch, "".join(html_tiquet(e) for e in grup), peu()))
    return pagina(cos)


def html_portada(inici, fi):
    rang = "" if es_mes_complet(inici, fi) else "<div class='rang'>%s</div>" % text_rang(inici, fi)
    cos = ("<div class='centre'><img class='logo' src='assets/logo.png' alt=''>"
           "<div class='kicker'>L'agenda de <b>%s</b></div>"
           "<span class='mes'>%s</span>%s</div>%s"
           % (esc(INSTAGRAM), esc(titol_periode(inici, fi)), rang, peu()))
    return pagina(cos, "portada")


def html_final():
    web = ("<div class='web'><small>Tota l'agenda a</small>%s</div>" % esc(WEB_URL)) if WEB_URL else ""
    cos = "<div class='centre'><img class='logo' src='assets/logo.png' alt=''>%s</div>%s" % (web, peu())
    return pagina(cos, "final")


# ───────────────────────────────────── Text de la publicació ─────────────────────────────────────
def text_publicacio(inici, fi, tots):
    mes = MESOS[inici.month - 1]
    quant = "l'agenda" if tots else "els destacats"
    if es_mes_complet(inici, fi):
        intro = "Aquí teniu %s de %s perquè no us perdeu cap proposta." % (quant, mes)
    else:
        intro = "Aquí teniu %s del %d al %d de %s perquè no us perdeu cap proposta." % (quant, inici.day, fi.day, mes)
    web = "\n\nTota l'agenda completa a %s" % WEB_URL if WEB_URL else ""
    return "%s%s\n\n%s\n" % (intro, web, HASHTAGS)


# ───────────────────────────────────── Renderitzat ─────────────────────────────────────
def neteja_sortida():
    os.makedirs(SORTIDA, exist_ok=True)
    for f in os.listdir(SORTIDA):
        if f.endswith((".png", ".txt")):
            os.remove(os.path.join(SORTIDA, f))


def renderitza(pagines):
    from playwright.sync_api import sync_playwright
    temp = os.path.join(CARPETA, "_temp")
    os.makedirs(temp, exist_ok=True)
    with sync_playwright() as p:
        nav = p.chromium.launch()
        pag = nav.new_page(viewport={"width": AMPLADA, "height": ALCADA}, device_scale_factor=1)
        for nom, contingut in pagines:
            ruta_html = os.path.join(temp, nom + ".html")
            with open(ruta_html, "w", encoding="utf-8") as f:
                f.write(contingut.replace("'assets/", "'../assets/"))
            pag.goto("file://" + ruta_html)
            pag.wait_for_selector("body[data-ready='1']", timeout=30000)
            pag.screenshot(path=os.path.join(SORTIDA, nom + ".png"))
            print("  ✔", nom + ".png")
        nav.close()
    for f in os.listdir(temp):
        os.remove(os.path.join(temp, f))
    os.rmdir(temp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("periode", nargs="?", default="", help="2026-12  o  2026-12-07..2026-12-13  (buit = mes vinent)")
    ap.add_argument("--llista", action="store_true", help="només mostra la llista numerada (no genera imatges)")
    ap.add_argument("--seleccio", default=None, help="números dels destacats: '1,3,5-8' o '!2,4' (tots menys aquests)")
    ap.add_argument("--json", help="fitxer JSON local en lloc de l'endpoint (per fer proves)")
    ap.add_argument("--sense-portada-final", action="store_true")
    a = ap.parse_args()

    inici, fi = interpreta_periode(a.periode)
    events = filtra(carrega_events(a.json), inici, fi)
    print("Període: %s → %s · %d esdeveniments verificats\n" % (inici, fi, len(events)))
    if not events:
        sys.exit("No hi ha cap esdeveniment verificat (casella Web) en aquest període.")
    print(llista_text(events), "\n")

    neteja_sortida()
    if a.llista:
        with open(os.path.join(SORTIDA, "llista.txt"), "w", encoding="utf-8") as f:
            f.write(llista_text(events) + "\n")
        resum = os.environ.get("GITHUB_STEP_SUMMARY")
        if resum:
            with open(resum, "a", encoding="utf-8") as f:
                f.write(llista_markdown(events, inici, fi) + "\n")
        print("Llista desada. Torna-la a executar amb --seleccio per generar les imatges.")
        return

    seleccio = a.seleccio
    if seleccio is None and sys.stdin.isatty():
        seleccio = input("Quins vols a la publicació? (Enter = tots · 1,3,5-8 · !2,4 = tots menys aquests): ")
    triats = tria(events, seleccio)
    if not triats:
        sys.exit("La selecció ha quedat buida.")
    print("Es publicaran %d de %d.\n" % (len(triats), len(events)))

    pagines, n = [], 1
    if not a.sense_portada_final:
        pagines.append(("%02d_portada" % n, html_portada(inici, fi))); n += 1
    for g in reparteix(triats, FILES_MAX_PER_IMATGE):
        pagines.append(("%02d_agenda" % n, html_agenda(g, inici, fi))); n += 1
    if not a.sense_portada_final:
        pagines.append(("%02d_final" % n, html_final()))

    renderitza(pagines)
    with open(os.path.join(SORTIDA, "text_publicacio.txt"), "w", encoding="utf-8") as f:
        f.write(text_publicacio(inici, fi, len(triats) == len(events)))
    print("Fet. Imatges a", SORTIDA)


if __name__ == "__main__":
    main()
