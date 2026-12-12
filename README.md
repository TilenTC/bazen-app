
# Plavalnik

Flask aplikacija za meritve kakovosti vode v bazenu in urnike za črpalko ter luči.

## Zagon

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Odpri `http://localhost:5000` ali naslov Raspberry Pija v domačem omrežju.

## Upravljanje naprav

Zavihek **Črpalka in luči** trenutno deluje v predstavitvenem načinu: urniki in ročni gumbi shranijo nastavitve ter prikažejo izračunano stanje, ne preklapljajo pa fizičnih relejev. Za resnično upravljanje je potrebna povezava z relejsko ploščo in nastavitev GPIO pinov.
