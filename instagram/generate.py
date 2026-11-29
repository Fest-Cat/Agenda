#!/usr/bin/env python3
"""
FestCat · Genera les imatges de l'agenda per a Instagram (carrusel 1080x1350).

Ús:
    python instagram/generate.py                          -> mes vinent
    python instagram/generate.py 2026-12                  -> tot el desembre
    python instagram/generate.py 2026-12-07..2026-12-13   -> una setmana (o qualsevol rang)
    python instagram/generate.py 2026-12 --json prova.json   (prova sense internet: fitxer JSON local)

Llegeix els esdeveniments de l'endpoint públic de l'Apps Script (només surten
les files amb la casella "Web" marcada) i deixa a instagram/sortida/ :
    01_portada.png, 02_agenda.png, 03_agenda.png ..., NN_final.png i text_publicacio.txt
"""
import argparse
import datetime as dt
import html
import json
import math
import os
import sys
import urllib.request

# ───────────────────────── CONFIGURACIÓ (el que potser voldràs canviar) ─────────────────────────
API_URL = os.environ.get(
    "FESTCAT_API",
    "https://script.google.com/macros/s/AKfycbwcgUJ-nqnFKwoJ_b-QYjw_EGxbcdRcKfPHyCvQeIdLBDCiw_fWCD1WcMa-m-sPtkQ13A/exec",
)
FILES_MAX_PER_IMATGE = 7          # màxim d'esdeveniments per imatge
ARTISTES_MAX = 3                  # artistes que es mostren abans de "+N més"
WEB_URL = ""                      # p. ex. "fest.cat" -> surt a la imatge final. Buit = no es mostra
CORREU = "contacte.festcat@gmail.com"
INSTAGRAM = "@fest.cat"
HASHTAGS = "#MúsicaCatalana #FestCat #FestivalsCatalans #MúsicaEnViu #Agenda"
AMPLADA, ALCADA = 1080, 1350      # format 4:5
# ─────────────────────────────────────────────────────────────────────────────────────────────

CARPETA = os.path.dirname(os.path.abspath(__file__))
SORTIDA = os.path.join(CARPETA, "sortida")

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
    """Retorna (inici, fi) com a dates."""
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
    except ValueError:
        sys.exit("Període no vàlid: usa 2026-12 o 2026-12-07..2026-12-13")
    inici = dt.date(any_, mes, 1)
    fi = (dt.date(any_ + (mes == 12), mes % 12 + 1, 1)) - dt.timedelta(days=1)
    return inici, fi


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


def reparteix(events, max_per_pagina):
    """Reparteix de manera equilibrada (evita una última imatge amb un sol esdeveniment)."""
    n = len(events)
    pagines = max(1, math.ceil(n / max_per_pagina))
    per = math.ceil(n / pagines)
    return [events[i:i + per] for i in range(0, n, per)]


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


CSS = """
@import url('https://fonts.googleapis.com/css2?family=Archivo+Black&family=Archivo+Narrow:ital,wght@0,400..700;1,400..700&display=swap');
:root{--bg:#080b26;--text:#f7f7f2;--coral:#e9846f;--cyan:#23ffeb;--lilac:#b9b6ff;--ink:#080b26;
  --display:'Archivo Black','Arial Black',sans-serif;
  --narrow:'Archivo Narrow','Liberation Sans Narrow','Arial Narrow',sans-serif;}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:%(w)dpx;height:%(h)dpx;background:var(--bg);overflow:hidden}
.slide{position:relative;width:%(w)dpx;height:%(h)dpx;color:var(--text);font-family:var(--narrow);
  background:linear-gradient(180deg,rgba(8,11,38,.78) 0%%,rgba(8,11,38,.35) 40%%,rgba(8,11,38,.55) 100%%),
             var(--bg) url('assets/fons.jpg') center/cover no-repeat;}
.logo{position:absolute;top:52px;right:64px;width:150px;height:auto}
.cap{position:absolute;top:56px;left:64px;right:250px}
.cap .kicker{font-weight:700;font-size:36px;letter-spacing:.2px;text-transform:uppercase;line-height:1}
.cap .kicker b{color:var(--coral);font-weight:700}
.cap .mes{display:block;font-family:var(--display);font-size:150px;line-height:1.12;text-transform:uppercase;
  white-space:nowrap;overflow:hidden;margin-top:6px;letter-spacing:-2px}
.cap .rang{font-weight:700;font-size:34px;margin-top:2px;opacity:.92}
.llista{position:absolute;left:64px;right:64px;top:322px;display:flex;flex-direction:column;gap:12px}
.fila{position:relative;height:114px;display:flex;align-items:stretch;color:var(--ink);background:var(--c);
  -webkit-mask:radial-gradient(circle 15px at 0 50%%,#0000 97%%,#000) left/51%% 100%% no-repeat,
               radial-gradient(circle 15px at 100%% 50%%,#0000 97%%,#000) right/51%% 100%% no-repeat;
          mask:radial-gradient(circle 15px at 0 50%%,#0000 97%%,#000) left/51%% 100%% no-repeat,
               radial-gradient(circle 15px at 100%% 50%%,#0000 97%%,#000) right/51%% 100%% no-repeat;}
.t-festival{--c:var(--coral)}.t-concert{--c:var(--cyan)}.t-festa{--c:var(--lilac)}
.dia{width:150px;flex:none;display:flex;flex-direction:column;align-items:center;justify-content:center;
  border-right:3px solid rgba(8,11,38,.35);margin:20px 0}
.dia .n{font-weight:700;font-size:62px;line-height:.9}
.dia .s{font-weight:500;font-size:22px;text-transform:uppercase;margin-top:5px;letter-spacing:.3px}
.cos{flex:1;min-width:0;display:flex;flex-direction:column;justify-content:center;padding:0 22px 0 26px}
.nom{display:block;font-weight:700;font-size:42px;line-height:1.2;text-transform:uppercase;white-space:nowrap;overflow:hidden}
.art{display:block;font-style:italic;font-weight:500;font-size:29px;line-height:1.15;white-space:nowrap;overflow:hidden;margin-top:3px}
.lloc{width:300px;flex:none;display:flex;flex-direction:column;align-items:flex-end;justify-content:center;padding-right:42px;text-align:right}
.lloc .mun{display:block;width:100%%;font-family:var(--display);font-size:32px;line-height:1.25;text-transform:uppercase;white-space:nowrap;overflow:hidden}
.lloc .rec{display:block;width:100%%;font-weight:500;font-size:22px;line-height:1.15;white-space:nowrap;overflow:hidden;margin-top:4px}
.peu{position:absolute;left:0;right:0;bottom:52px;display:flex;justify-content:center;gap:44px;font-weight:500;font-size:28px}
.peu span{display:flex;align-items:center;gap:12px}
.peu svg{width:38px;height:38px}
/* portada */
.portada .logo{position:static;width:300px;display:block}
.portada .centre{position:absolute;left:64px;right:64px;top:150px;display:flex;flex-direction:column;gap:18px}
.portada .kicker{font-weight:700;font-size:48px;text-transform:uppercase;line-height:1;margin-top:34px}
.portada .kicker b{color:var(--coral)}
.portada .mes{display:block;font-family:var(--display);font-size:250px;line-height:1.12;text-transform:uppercase;white-space:nowrap;overflow:hidden;letter-spacing:-4px}
.portada .rang{font-weight:700;font-size:56px}
.portada .quants{font-weight:500;font-size:40px;opacity:.9}
.llegenda{position:absolute;left:64px;right:64px;bottom:160px;display:flex;gap:22px}
.llegenda div{flex:1;height:86px;display:flex;align-items:center;justify-content:center;background:var(--c);color:var(--ink);
  font-weight:700;font-size:34px;text-transform:uppercase;border-radius:6px}
/* final */
.final .centre{position:absolute;left:64px;right:64px;top:210px;display:flex;flex-direction:column;gap:28px}
.final .logo{position:static;width:240px}
.final h2{font-family:var(--display);font-size:104px;line-height:1.02;text-transform:uppercase;margin-top:30px}
.final h2 em{font-style:normal;color:var(--cyan)}
.final p{font-weight:500;font-size:46px;line-height:1.2;max-width:880px}
.final .web{font-family:var(--display);font-size:64px;color:var(--coral)}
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
  document.querySelectorAll('.nom').forEach(function(e){fit(e,26)});
  document.querySelectorAll('.art').forEach(function(e){fit(e,20)});
  document.querySelectorAll('.mun').forEach(function(e){fit(e,18)});
  document.querySelectorAll('.rec').forEach(function(e){fit(e,16)});
  document.body.setAttribute('data-ready','1');});
"""


def pagina(cos, classe=""):
    return ("<!doctype html><html lang='ca'><head><meta charset='utf-8'><style>%s</style></head>"
            "<body><div class='slide %s'>%s</div><script>%s</script></body></html>"
            % (CSS % {"w": AMPLADA, "h": ALCADA}, classe, cos, JS))


def peu():
    return ("<div class='peu'><span>%s%s</span><span>%s%s</span></div>"
            % (SVG_MAIL, esc(CORREU), SVG_IG, esc(INSTAGRAM)))


def html_agenda(grup, inici, fi):
    files = []
    for e in grup:
        d = e["_d"]
        sub = e.get("recinte", "")
        if e.get("preu") == "Gratuït":
            sub = (sub + " · " if sub else "") + "Gratuït"
        files.append(
            "<div class='fila t-%s'>"
            "<div class='dia'><span class='n'>%d</span><span class='s'>%s</span></div>"
            "<div class='cos'><span class='nom'>%s</span><span class='art'>%s</span></div>"
            "<div class='lloc'><span class='mun'>%s</span><span class='rec'>%s</span></div>"
            "</div>" % (CLASSE_TIPUS.get(e.get("tipus"), "festival"), d.day, DIES[d.weekday()],
                        esc(e.get("nom")), esc(artistes_curt(e.get("artistes"))),
                        esc(e.get("municipi")), esc(sub)))
    cos = ("<img class='logo' src='assets/logo.png' alt=''>"
           "<div class='cap'><div class='kicker'>L'agenda de <b>%s</b></div>"
           "<span class='mes'>%s</span><div class='rang'>%s</div></div>"
           "<div class='llista'>%s</div>%s"
           % (esc(INSTAGRAM), esc(titol_periode(inici, fi)), text_rang(inici, fi), "".join(files), peu()))
    return pagina(cos)


def html_portada(inici, fi, n):
    cos = ("<div class='centre'><img class='logo' src='assets/logo.png' alt=''>"
           "<div class='kicker'>L'agenda de <b>%s</b></div>"
           "<span class='mes'>%s</span><div class='rang'>%s</div>"
           "<div class='quants'>%d propostes de música catalana</div></div>"
           "<div class='llegenda'><div class='t-festival'>Festival</div><div class='t-concert'>Concert</div>"
           "<div class='t-festa'>Festa major</div></div>%s"
           % (esc(INSTAGRAM), esc(titol_periode(inici, fi)), text_rang(inici, fi), n, peu()))
    return pagina(cos, "portada")


def html_final():
    web = "<div class='web'>%s</div>" % esc(WEB_URL) if WEB_URL else ""
    cos = ("<div class='centre'><img class='logo' src='assets/logo.png' alt=''>"
           "<h2>Hi falta <em>el teu</em> concert?</h2>"
           "<p>Proposa'l a la web i el revisem per afegir-lo a l'agenda.</p>%s"
           "<p>Guarda aquesta publicació i comparteix-la amb qui t'acompanya.</p></div>%s" % (web, peu()))
    return pagina(cos, "final")


# ───────────────────────────────────── Text de la publicació ─────────────────────────────────────
def text_publicacio(events, inici, fi):
    mes = MESOS[inici.month - 1]
    if (inici.year, inici.month) == (fi.year, fi.month) and inici.day == 1 and fi.day >= 28:
        intro = "Aquí teniu l'agenda de %s perquè no us perdeu cap proposta." % mes
    else:
        intro = "Aquí teniu l'agenda del %d al %d de %s perquè no us perdeu cap proposta." % (inici.day, fi.day, mes)
    linies = []
    for e in events:
        linies.append("📅 %02d/%02d · %s (%s)" % (e["_d"].day, e["_d"].month, e.get("nom", ""), e.get("municipi", "")))
    cos = "\n".join(linies)
    text = "%s\n\n%s\n\nPropostes de la llista? Escriu-nos a %s\n\n%s\n" % (intro, cos, CORREU, HASHTAGS)
    if len(text) > 2150:  # límit d'Instagram: 2.200 caràcters
        text = "%s\n\nTota l'agenda a les imatges 👆\n\n%s\n" % (intro, HASHTAGS)
    return text


# ───────────────────────────────────── Renderitzat ─────────────────────────────────────
def renderitza(pagines):
    from playwright.sync_api import sync_playwright
    os.makedirs(SORTIDA, exist_ok=True)
    for f in os.listdir(SORTIDA):
        if f.endswith((".png", ".txt")):
            os.remove(os.path.join(SORTIDA, f))
    temp = os.path.join(CARPETA, "_temp")
    os.makedirs(temp, exist_ok=True)
    with sync_playwright() as p:
        nav = p.chromium.launch()
        pag = nav.new_page(viewport={"width": AMPLADA, "height": ALCADA}, device_scale_factor=1)
        for nom, contingut in pagines:
            ruta_html = os.path.join(temp, nom + ".html")
            with open(ruta_html, "w", encoding="utf-8") as f:
                f.write(contingut.replace("assets/", "../assets/"))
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
    ap.add_argument("--json", help="fitxer JSON local en lloc de l'endpoint (per fer proves)")
    ap.add_argument("--sense-portada-final", action="store_true")
    a = ap.parse_args()

    inici, fi = interpreta_periode(a.periode)
    events = filtra(carrega_events(a.json), inici, fi)
    print("Període: %s → %s · %d esdeveniments" % (inici, fi, len(events)))
    if not events:
        sys.exit("No hi ha cap esdeveniment verificat (casella Web) en aquest període.")

    grups = reparteix(events, FILES_MAX_PER_IMATGE)
    pagines = []
    n = 1
    if not a.sense_portada_final:
        pagines.append(("%02d_portada" % n, html_portada(inici, fi, len(events)))); n += 1
    for g in grups:
        pagines.append(("%02d_agenda" % n, html_agenda(g, inici, fi))); n += 1
    if not a.sense_portada_final:
        pagines.append(("%02d_final" % n, html_final()))

    renderitza(pagines)
    with open(os.path.join(SORTIDA, "text_publicacio.txt"), "w", encoding="utf-8") as f:
        f.write(text_publicacio(events, inici, fi))
    print("Fet. Imatges a", SORTIDA)


if __name__ == "__main__":
    main()
