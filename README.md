# Naysay

**Než koupíš, zeptej se.** Druhý názor na akcii: řekne i ne, ukáže možnou ztrátu v penězích, hlídá, co už máš, a měří vlastní úspěšnost. Stahuje aktuální data. Běží na tvém počítači, nebo zdarma na internetu pro lidi, které pozveš.

![Úvodní stránka](nahled.png)

| Stránka | K čemu je |
|---|---|
| Firmy | Kdo z 54 sledovaných firem dnes obstál. Filtr podle tématu a řazení. Našeptávač hledá od prvního písmene i s cenou a dnešním pohybem, v celém Yahoo Finance včetně pražské burzy |
| Trendy | Deset témat proti světovému trhu |
| Moje | Hodnota tvých akcií ve tvé měně, srovnání se světovým fondem, upozornění, co je u tvých firem nového, rozložení peněz podle oborů, zemí a měn a dividendy (po zdanění zatím jen podle českých daní, tedy při měně CZK). Nákupy načte z XTB a Trading 212 |
| Plán | Šance dojít k cíli s obyčejným světovým fondem |
| Jak se mi daří | Všechny uložené závěry a jak dopadly |

## Spuštění
Potřebuješ [Python 3.11 nebo novější](https://www.python.org/downloads/).

- **Windows:** dvakrát klikni na `spustit.bat`
- **macOS a Linux:** v terminálu spusť `./spustit.sh`

Aplikace se otevře na http://localhost:8000. Ukončíš ji zavřením okna terminálu.

Na internet ho dostaneš podle návodu [NASAZENI.md](NASAZENI.md).

Bez internetu si ji prohlédneš se simulovanými daty: nastav proměnnou `AKCIE_DEMO=1`.

## Značka
Logo, znak a ikona jsou ve složce [znacka](znacka). Jak s nimi zacházet, jaké barvy co znamenají a jak Naysay mluví, popisuje `znacka/manual.html` (otevři v prohlížeči).

## Jazyky a měny
Česky, anglicky, německy a španělsky. Jazyk i měna se napoprvé zvolí podle prohlížeče a změnit je jde v patičce. Měny: CZK, EUR, USD, GBP, PLN, CHF, CAD a AUD. Starší nákupy se při změně měny přepočítají kurzem dne nákupu.

Každý jazyk je jeden soubor ve `web/jazyky/`. Nový přidáš bez zásahu do kódu:

1. `python jazyk.py novy fr Français` založí `web/jazyky/fr.json` se všemi větami.
2. Uprav oddíl `jazyk` (zápis data a procent, příklady firem, vydání zpráv) a doplň překlady. V závorkách `{0}` jsou proměnné části, ty zachovej. Co necháš prázdné, ukáže se anglicky.
3. `python jazyk.py` vypíše, co chybí nebo nesedí. Po novém spuštění se jazyk sám objeví v nabídce.

Nová věta v kódu se píše česky do ``L`…` `` na stránce nebo `tx("…")` na serveru a přidá se do `en.json` a ostatních jazyků. Testy neprojdou, dokud překlad chybí.

## Účty
Na internetu se dovnitř dostane jen ten, komu správce pošle pozvánku, a zapomenuté heslo vyřeší jednorázový odkaz od správce. Dál platí pro Naysay na vlastním počítači.

Prohlížet jde bez účtu. Tvoje akcie a AI rešerše potřebují účet, který si založíš přímo v aplikaci. Účty zůstávají v tomto počítači a každý má vlastní akcie, rešerše i Clauda. Zapomenuté heslo obnovit nejde. Data ve složce `data/` nejsou šifrovaná, takže kdo má přístup k souborům v počítači, přečte je.

## Načtení nákupů od brokera
Na stránce Moje zvol „Načíst od brokera“. Před uložením všechno uvidíš a můžeš opravit. Opakované nahrání nic nezdvojí.

- **XTB:** nahraj výpis (Historie účtu, Peněžní operace, Export) za celé období. Umí starý i nový Excel, CSV a ZIP. Přímé napojení XTB v březnu 2025 [zrušilo](https://www.xtb.com/int/help-center/our-platforms-6-4/does-xtb-offer-investment-automation-tools-4).
- **Trading 212:** vlož API klíč s oprávněním jen číst historii, nebo nahraj výpis v CSV. Klíč se drží jen v paměti, po vypnutí aplikace ho vložíš znovu.

Částky se přepočítají na tvou měnu kurzem dne nákupu. Prodej ubírá z nejstarších nákupů. Fondy se jako firmy nehodnotí, jejich dnešní hodnotu jde zapsat do širokých fondů. Páka (CFD) se přeskočí.

## AI rešerše
Každý účet si připojí vlastního Clauda API klíčem z [platform.claude.com](https://platform.claude.com). Předplatné Claude použít nejde, Anthropic to cizím aplikacím nedovoluje. Klíč se drží jen v paměti, po vypnutí aplikace ho vložíš znovu. Klíče nastavené v počítači aplikace nepoužívá.
Každá rešerše je placená, orientační cena se ukáže pod výsledkem. AI dostane název tématu nebo firmy a její veřejná čísla, tvoje akcie se neposílají. Použitý model vyžaduje uchování dat u poskytovatele po dobu 30 dní. Pokud dotaz odmítne, zkusí se automaticky náhradní model.

## Odkud jsou data
| Údaj | Zdroj | Obnova |
|---|---|---|
| Ceny a objemy | Yahoo Finance (mohou být zpožděné) | 30 minut |
| Čísla firem | Yahoo Finance. Když odmítne souhrnný dotaz (na sdílených serverech běžné), složí se z výkazů, ceny a hledání | denně |
| Zájem lidí | Wikipedie; když neodpovídá, objem obchodů | denně |
| Kurzy měn | Yahoo Finance | 6 hodin |
| Zprávy | Google News, posledních 30 dní | 30 minut |
| Výsledky a jejich termíny, dividendy | Yahoo Finance | 6 hodin |
| Obory ve světovém fondu | Yahoo Finance (ACWI) | 1 den |
| Úřední oznámení amerických firem | [SEC](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | 6 hodin |

Témata a firmy upravíš v `themes.py`. Účty, akcie, rešerše a uložené závěry jsou ve složce `data/`.

## Omezení
Vzorce jsou ze zveřejněných studií (stránka „Jak to počítám“), hranice a váhy známek jsou ale vlastní a jejich výnos nebyl ověřen. Závěry se ukládají jednou týdně, jen když aplikaci otevřeš. Vzorek pro ocenění obnovíš příkazem `python srovnani.py`. Zařazení firem k tématům je ruční. Úřední oznámení (změna vedení, auditora, opožděná zpráva) vidí jen u firem z americké burzy. Nejde o investiční poradenství.

Kontrola před nasazením: `npm run build`. Spuštění: `npm start`.

Testy: `pip install pytest httpx httpx2 && python -m pytest`. Proti skutečné databázi: `NAYSAY_TEST_DB=postgresql://…` (testy ji vymažou).
