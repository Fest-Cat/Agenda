# Imatges de l'agenda per a Instagram

Llegeix l'agenda publicada (només les files amb la casella **Web** marcada) i genera un carrusel 1080×1350
amb els concerts que triïs: portada + pàgines d'agenda + final, i un `text_publicacio.txt`.

## Com s'usa (2 passos)
1. **Llista.** GitHub → **Actions** → "Genera imatges agenda Instagram" → **Run workflow**.
   Període (buit = mes vinent, `2026-12` = mes, `2026-12-07..2026-12-13` = setmana) i accio = `llista`.
   Obre l'execució: a *Summary* hi ha la llista numerada.
2. **Imatges.** Torna a fer **Run workflow** amb el mateix període, accio = `imatges` i a *seleccio* els números
   dels destacats: `1,3,5-8` (aquests), `!2,4` (tots menys aquests) o buit (tots).
   Als 1-2 min, baixa **agenda-instagram** de l'apartat *Artifacts*.

(Si canvies el Sheet entre els dos passos, la numeració pot canviar: torna a fer la llista.)

## Què es pot canviar (a dalt de `generate.py`)
`FILES_MAX_PER_IMATGE`, `ARTISTES_MAX`, `MOSTRA_TIPUS`, `ESPAI_LOGO`, `WEB_URL`, `HASHTAGS`, `CORREU`, `INSTAGRAM`.
Colors i fons vénen de la web (`assets/`). Per treure portada i final: `--sense-portada-final`.

## Logos dels festivals (opcional)
Deixa un PNG a `instagram/assets/logos/` amb el nom del festival en minúscules, sense accents i amb guions:
`Festival Accents` → `festival-accents.png`. Si existeix, surt a la dreta del tiquet; si no, queda en blanc.

## Prova al teu ordinador (opcional)
    pip install playwright && playwright install chromium
    python instagram/generate.py 2026-12        (et pregunta quins vols)
