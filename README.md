# Plavalnik — dnevnik bazena

Lokalna Flask aplikacija za beleženje meritev domačega bazena. SQLite baza `bazen.db` se ustvari v mapi projekta ob prvem zagonu.

## Zagon na Raspberry Pi

```bash
cd ~/bazen-app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Na drugi napravi v domačem omrežju odpri `http://IP-NASLOV-PI:5000`. Naslov Raspberry Pi preveri z `hostname -I`.

Aplikacija ponuja ročni vnos in validacijo meritev, lokalni graf, iskanje po zgodovini, brisanje zapisa ter izvoz CSV. Za trajno nastavitev podpisnega ključa Flask lahko pred zagonom nastaviš `BAZEN_SECRET_KEY`.

Vrednosti kakovosti vode so informativne. Upoštevaj navodila proizvajalca in lokalne predpise.
