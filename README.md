# Costalot

Een web-app voor een groep die samen op vakantie gaat: één gedeelde boodschappenlijst, bonnetjes op de foto en aan het
eind een eerlijke afrekening. Deelnemers hoeven niets te installeren, ze openen hun eigen link uit een appje.

- **Lijst**: typen of een barcode scannen, voor iedereen meteen zichtbaar, met wie iets heeft afgestreept.
- **Bonnetjes**: foto maken, de app leest het bedrag en de datum (op de eigen server, met Tesseract), en je tikt uit wie niet meedeed.
- **Eindafrekening**: zo weinig mogelijk betalingen. Wie geld krijgt, plakt per persoon een Tikkie-link en stuurt die via WhatsApp vanaf de eigen telefoon.
- **Groepen**: tot 5 vakanties tegelijk, elke deelnemer ziet alleen de eigen vakanties.
- **Thema's**: de beheerder kiest per vakantie Standaard, Sneeuw of Zomer.
- **Privacy**: een maand na het sluiten van de rekening wordt alles gewist, ook foto's, namen en nummers.

Python (FastAPI), SQLite en gewone JavaScript, zonder build-stap.

## Op een server zetten

Nodig: een Linux-server met Docker, en een (gratis) Tailscale-account waarin MagicDNS en HTTPS-certificaten aanstaan.

```bash
git clone https://github.com/afyijcd/costalot /opt/costalot
bash /opt/costalot/deploy/install.sh
```

Het script maakt een beheerderscode, start de app en geeft hem met
[Tailscale Funnel](https://tailscale.com/kb/1223/funnel) een eigen openbaar https-adres. De eerste keer verschijnt er een
link om in te loggen bij Tailscale. Aan het eind staan het adres en de code op het scherm.

- Bijwerken: `cd /opt/costalot && git pull && bash deploy/install.sh`
- Dagelijkse reservekopie: `BACKUP_DIR=/pad/naar/map bash deploy/install.sh` (de nieuwste 10 blijven bewaard)
- Hangt de NAS aan een andere machine? Draai daar `deploy/nas-setup.sh <server> <map>`; die haalt de kopie dan elke nacht op.
- Zet in de Tailscale-beheerconsole bij het apparaat `costalot` **Disable key expiry** aan, anders verloopt het adres na een half jaar.

Alles wat van jou is, staat in `.env`, `data/` en `tailscale/`. Die mappen horen niet in git.

## Zelf eraan werken

```bash
pip install -r requirements.txt pytest
ADMIN_CODE=minstens-twaalf-tekens uvicorn app.main:app --reload
pytest
```

Voor het lezen van bonnetjes is `tesseract` met de Nederlandse taal nodig. Verander je `static/style.css` of
`static/app.js`, verhoog dan het versienummer in `index.html` en `sw.js` (een test controleert dat).

Barcodes worden opgezocht via een niet-officiële route van Albert Heijn (uit te zetten met `AH_ENABLED=0`) en
[Open Food Facts](https://world.openfoodfacts.org). Costalot hoort niet bij Albert Heijn, Tikkie of WhatsApp.
