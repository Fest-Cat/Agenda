# Imatges de l'agenda per a Instagram

Llegeix l'agenda publicada (només les files amb la casella **Web** marcada) i genera un carrusel 1080×1350:
portada + pàgines d'agenda + final, i un `text_publicacio.txt`.

## Com s'usa
1. Al Sheet, marca Web a les propostes verificades.
2. GitHub → pestanya **Actions** → "Genera imatges agenda Instagram" → **Run workflow**.
3. Període: buit (mes vinent), `2026-12` (mes) o `2026-12-07..2026-12-13` (setmana).
4. Espera 1-2 min, obre l'execució i baixa **agenda-instagram** de l'apartat *Artifacts*.

## Què es pot canviar (a dalt de `generate.py`)
`FILES_MAX_PER_IMATGE`, `ARTISTES_MAX`, `WEB_URL`, `HASHTAGS`, `CORREU`, `INSTAGRAM`.
Els colors i el fons venen de la web (`assets/`). Per treure portada i final: `--sense-portada-final`.

## Prova al teu ordinador (opcional)
    pip install playwright && playwright install chromium
    python instagram/generate.py 2026-12
