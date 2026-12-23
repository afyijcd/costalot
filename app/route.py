"""Winkelroute: zet boodschappen in de looproute van een gemiddelde Albert Heijn.

Eerst wordt de AH-categorie gebruikt (als het product uit AH komt), anders trefwoorden in de naam.
"""
from .parse import normalize_key

# (volgorde, afdeling) in de looproute: binnenkomst -> kassa.
AISLES = [
    "Groente en fruit",
    "Brood en bakkerij",
    "Kaas en vleeswaren",
    "Vlees, kip en vis",
    "Maaltijden en salades",
    "Zuivel en eieren",
    "Ontbijt en beleg",
    "Pasta, rijst en wereldkeuken",
    "Soepen, sauzen en kruiden",
    "Conserven",
    "Snoep, koek en chips",
    "Koffie en thee",
    "Frisdrank en sappen",
    "Bier en wijn",
    "Huishouden",
    "Huisdier",
    "Baby en kind",
    "Drogisterij",
    "Diepvries",
]
OTHER = "Overig"

# Trefwoorden in de AH-hoofdcategorie (mainCategory) -> afdeling.
AH_CATEGORY = [
    ("groente", "Groente en fruit"), ("fruit", "Groente en fruit"), ("aardappel", "Groente en fruit"),
    ("bakkerij", "Brood en bakkerij"), ("brood", "Brood en bakkerij"),
    ("kaas", "Kaas en vleeswaren"), ("vleeswaren", "Kaas en vleeswaren"), ("tapas", "Kaas en vleeswaren"),
    ("vlees", "Vlees, kip en vis"), ("vis", "Vlees, kip en vis"), ("vega", "Vlees, kip en vis"),
    ("maaltijd", "Maaltijden en salades"), ("salade", "Maaltijden en salades"), ("pizza", "Maaltijden en salades"),
    ("zuivel", "Zuivel en eieren"), ("eieren", "Zuivel en eieren"),
    ("ontbijt", "Ontbijt en beleg"), ("beleg", "Ontbijt en beleg"),
    ("pasta", "Pasta, rijst en wereldkeuken"), ("wereldkeuken", "Pasta, rijst en wereldkeuken"),
    ("soep", "Soepen, sauzen en kruiden"), ("saus", "Soepen, sauzen en kruiden"), ("kruiden", "Soepen, sauzen en kruiden"),
    ("conserv", "Conserven"),
    ("snoep", "Snoep, koek en chips"), ("koek", "Snoep, koek en chips"), ("chips", "Snoep, koek en chips"),
    ("chocola", "Snoep, koek en chips"), ("tussendoor", "Snoep, koek en chips"),
    ("koffie", "Koffie en thee"), ("thee", "Koffie en thee"),
    ("frisdrank", "Frisdrank en sappen"), ("sap", "Frisdrank en sappen"), ("water", "Frisdrank en sappen"),
    ("bier", "Bier en wijn"), ("wijn", "Bier en wijn"), ("aperitie", "Bier en wijn"),
    ("huishoud", "Huishouden"), ("schoonmaak", "Huishouden"), ("koken, tafelen", "Huishouden"),
    ("huisdier", "Huisdier"), ("baby", "Baby en kind"),
    ("drogist", "Drogisterij"), ("verzorging", "Drogisterij"),
    ("diepvries", "Diepvries"),
]

# Trefwoorden in de productnaam -> afdeling. Specifiek gaat voor algemeen (de eerste treffer wint).
KEYWORDS = [
    ("Diepvries", "diepvries ijs ijsjes magnum diepvriespizza friet patat bevroren vissticks"),
    ("Drogisterij", "tandpasta tandenborstel shampoo conditioner douchegel zeep deodorant deo scheer maandverband "
                    "tampons pleisters paracetamol ibuprofen zonnebrand bodylotion wattenstaafjes"),
    ("Baby en kind", "luiers babyvoeding billendoekjes flesvoeding"),
    ("Huisdier", "kattenvoer hondenvoer kattenbak brokjes kattenbakvulling"),
    ("Huishouden", "wc papier toiletpapier keukenrol keukenpapier afwasmiddel vaatwastabletten vaatwasblokjes "
                   "wasmiddel wasverzachter allesreiniger vuilniszakken afvalzakken aluminiumfolie folie "
                   "bakpapier schoonmaak sponsjes batterijen kaarsen servetten lucifers"),
    ("Bier en wijn", "bier wijn rose prosecco cava champagne radler"),
    ("Koffie en thee", "koffie koffiebonen koffiepads cups thee espresso"),
    ("Frisdrank en sappen", "cola fanta sprite frisdrank sinas spa water bronwater sap jus siroop limonade "
                            "ice tea icetea tonic energiedrank"),
    ("Snoep, koek en chips", "chips koek koekjes snoep drop chocolade chocola reep nootjes pinda borrelnoten "
                             "stroopwafels ontbijtkoek popcorn winegums mueslireep"),
    ("Conserven", "blik bonen kidneybonen kikkererwten mais tomatenblokjes passata tonijn"),
    ("Soepen, sauzen en kruiden", "soep bouillon saus ketchup mayonaise mayo mosterd pesto olijfolie olie azijn "
                                  "peper zout kruiden paprikapoeder kerrie sambal ketjap sojasaus suiker bloem "
                                  "bakmeel gist vanillesuiker"),
    ("Pasta, rijst en wereldkeuken", "pasta spaghetti macaroni penne fusilli rijst noedels mie couscous "
                                     "tortilla wraps taco nasi bami"),
    ("Ontbijt en beleg", "hagelslag pindakaas jam honing nutella muesli cornflakes havermout granola cruesli "
                         "ontbijtgranen vlokken appelstroop chocopasta"),
    ("Zuivel en eieren", "melk halfvolle volle karnemelk yoghurt kwark vla room slagroom kookroom boter "
                         "margarine roomboter eieren ei toetje skyr chocolademelk zuivel creme fraiche"),
    ("Maaltijden en salades", "maaltijd salade maaltijdsalade quiche sushi pizza lasagne"),
    ("Vlees, kip en vis", "kip kipfilet kippendijen gehakt rundergehakt worst rookworst braadworst hamburger "
                          "biefstuk vlees speklapjes spek spekjes shoarma zalm vis kabeljauw garnalen tilapia "
                          "schnitzel varkenshaas vegaburger tofu tempeh"),
    ("Kaas en vleeswaren", "kaas geraspte jong belegen oud brie mozzarella feta ham salami kipfilet beleg "
                           "rosbief filet americain vleeswaren smeerkaas hummus cervelaat cervelaatworst leverworst "
                           "boterhamworst snijworst pastrami chorizo fricandeau kipkerrie"),
    ("Brood en bakkerij", "brood volkoren bruin wit tijger casino stokbrood croissant croissants bolletjes "
                          "pistolets beschuit krentenbollen afbakbroodjes broodjes toast crackers knackebrod "
                          "pita naan"),
    ("Groente en fruit", "appel appels peer peren banaan bananen sinaasappel sinaasappels mandarijn mandarijnen "
                         "druiven aardbeien blauwe bessen frambozen kiwi mango ananas meloen citroen limoen "
                         "avocado tomaat tomaten komkommer paprika ui uien rode ui knoflook prei wortel wortels "
                         "winterpeen sla ijsbergsla spinazie broccoli bloemkool courgette aubergine champignons "
                         "paddenstoelen aardappel aardappelen krieltjes zoete aardappel sperziebonen boontjes "
                         "spruitjes andijvie boerenkool zuurkool rucola veldsla radijs bleekselderij gember "
                         "peterselie basilicum koriander bieslook gemengde groenten roerbakgroente mais kolf"),
]
_KEYWORDS = [(aisle, set(words.split())) for aisle, words in KEYWORDS]


def aisle_for(name: str, category: str | None = None) -> str:
    if category:
        c = category.lower()
        for kw, aisle in AH_CATEGORY:
            if kw in c:
                return aisle
    words = normalize_key(name).split()
    if not words:
        return OTHER
    if "gebraden" in words or "gerookte" in words and words[-1] in ("kipfilet", "ham"):
        return "Kaas en vleeswaren"  # "gebraden gehakt" is broodbeleg, geen vers vlees
    if "diepvries" in words or any(w.startswith("diepvries") for w in words):
        return "Diepvries"
    # Het laatste woord is meestal het product zelf ("griekse yoghurt", "rode ui"); dat weegt het zwaarst.
    for candidate in [words[-1]] + words[-2::-1]:
        for aisle, kws in _KEYWORDS:
            if candidate in kws:
                return aisle
    # Samengestelde woorden: "volkorenbrood", "rundergehakt", "aardbeienjam"
    joined = "".join(words)
    for aisle, kws in _KEYWORDS:
        for kw in kws:
            if len(kw) >= 3 and joined.endswith(kw):
                return aisle
    return OTHER


def aisle_order(aisle: str) -> int:
    return AISLES.index(aisle) if aisle in AISLES else len(AISLES)
