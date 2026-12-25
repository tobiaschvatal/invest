# Analýza: aplikace pro hledání trendů a výběr akcií

Stav: schváleno a postaveno. Odchylky od návrhu: místo Streamlitu vlastní web (FastAPI, HTML), když Wikipedie neodpovídá, měří se zájem objemem obchodů, ověření čísel v SEC EDGAR zatím chybí. Vzorce byly 25. 12. 2026 porovnány s literaturou a předělány, viz sekce 5a. Navíc lze zadat vlastní firmu a založit si místní účet s vlastním deníkem a klíčem ke Claudovi.

## 0. Mezery a rozhodnutí (prosinec 2026, má přednost před starším textem níže)

### Kde ostatní nestačí
| Zjištění | Co z toho plyne |
|---|---|
| Lidé si stěžují na [placené zdi a chybný import](https://ca.trustpilot.com/review/getquin.com), [nečekané účtování](https://ca.trustpilot.com/review/simplywall.st) a na to, že nástroj řekne „kup“, ale ne [kdy přestat](https://uk.trustpilot.com/review/investing.com?page=7) | Všechno ukázat hned, umět říct ne a dopředu zapsat podmínku, kdy si nákup znovu rozmyslet |
| Český rozbor, „férovou cenu“ a AI chat už nabízí [Bulios](https://en.bulios.com/black) a [Finex](https://finex.cz/premium/), daně [Taxero](https://taxero.cz/) | V tom nesoutěžit |
| Jednotlivé části existují: protiargumenty [Deepest](https://www.deepest.app/ai-investment-research), hlídání důvodu [InvestJournal](https://investjournal.io/), veřejné skóre [ClaritX](https://www.claritx.ai/track-record) | Výhoda je celý kruh česky a pro začátečníky. Je to náskok v provedení, ne něco, co nejde okopírovat |

**Jádro:** druhý názor, než koupíš. Řekne i ne, ukáže ztrátu v korunách, hlídá tvůj důvod a počítá vlastní chyby.

### Co podle důkazů opravdu zvyšuje šanci na bohatství
1. **Široký fond jako základ.** Z 64 000 akcií celého světa za 1990–2020 [víc než polovina nepřekonala krátkodobé státní dluhopisy](https://econpapers.repec.org/RePEc:taf:ufajxx:v:79:y:2023:i:3:p:33-63). Proto se všechno měří proti světovému fondu.
2. **Málo obchodovat.** Nejaktivnější domácnosti vydělaly [11,4 % ročně, trh 17,9 %](https://econpapers.repec.org/RePEc:bla:jfinan:v:55:y:2000:i:2:p:773-806) (USA 1991–96, tehdy vyšší poplatky). Proto žádná naléhavá upozornění, body ani denní signály.
3. **Nízké poplatky a dlouhá doba.** Proto Plán s posuvníkem poplatku.
4. **Výběr podle známek nemá v Plánu žádný bonus.** Fondy založené na podobných signálech po spuštění [zaostávaly](https://econpapers.repec.org/RePEc:cup:jfinqa:v:59:y:2024:i:6:p:2515-2546_2). Jestli to tady bude jinak, ukáže až stránka „Jak se mi daří“.

Hranice 10 % na jednu firmu je zvyk, studie ji nedokládá. Podmínka pro nové rozmyšlení nemá doložený vliv na výnos, a proto nikdy neříká „prodej“.

### Co našel kritický test a je opravené
- Firma, která se přestala obchodovat, dostávala závěr. Teď nedostane žádný.
- Trend míchal koruny, eura a dolary. Teď je vše v korunách.
- Firma pálící peníze investorů vypadala zdravě. Teď má vždy slabou známku.
- „Levné“ znamenalo levnější než 53 módních akcií. Teď se porovnává se vzorkem 148 velkých firem ze všech oborů.
- Banky neměly hodnocení. Teď mají vlastní ukazatele (hranice známek jsou vlastní odhad).
- Závěr nebyl vysvětlený. Teď má vždy větu proč.
- Hledání nezvládalo háčky.

### Vzhled
Typické znaky AI webů jsou výchozí písmo, fialové přechody, mřížky stejných karet a ikon. Z [prosby.ai](https://prosby.ai/) je převzatý princip, ne podoba: jedna sytá barva přes celou plochu, velké těsné písmo, bodová textura a list, který přes ni najede. Vlastní je tmavě zelená se žlutozelenou ručičkou, písmo Rethink Sans a číselník, kde každý rozsvícený bod je skutečná firma.
Hledání je hned nahoře a funguje bez registrace. Účet je potřeba až ve chvíli, kdy je co uložit.

### Co záměrně chybí
Sociální síť, kopírování obchodů, denní signály, jediná „férová cena“, daňové přiznání a obrázky závěrů ke sdílení. Veřejná doporučení mají totiž [zákonné náležitosti](https://www.cnb.cz/cs/dohled-financni-trh/ochrana-spotrebitele/upozorneni/Upozorneni-Ceske-narodni-banky-pro-influencery-v-oblasti-financi). Před zveřejněním nebo propagací je potřeba právník.

### Co dál by dávalo smysl
České fondy a DIP.

### Co ukázal trh s aplikacemi (Acquire.com a TrustMRR, 25. 12. 2026)
Weby šly číst jen přes výpisy z vyhledávače, čísla jsou údaje prodejců nebo TrustMRR. Nejvíc vydělávají signály a nástroje pro časté obchodování, samotné sledování portfolia skoro nic. Signály a kopírování obchodů Kompas nepřebírá, protože časté obchodování výsledky zhoršuje. Převzatý je přehled změn u vlastněných firem s připomenutím důvodu nákupu, i rozložení peněz podle oborů, zemí a měn a dividendy po zdanění. Sazby srážek podle zemí a českých smluv jsou v `dividendy.py` podle [PwC](https://taxsummaries.pwc.com/quick-charts/withholding-tax-wht-rates) (prosinec 2026), česká pravidla podle [zákona o daních z příjmů](https://www.zakonyprolidi.cz/cs/1992-586), § 16a, 38f a 38g. Jednou ročně je potřeba je zkontrolovat.

## 1. Co má aplikace umět

Odpovědět na čtyři otázky v tomto pořadí:

1. **Co se děje?** Která témata získávají pozornost a co konkrétního se stalo.
2. **Kdo z toho může mít prospěch?** Které firmy mají na tématu skutečné tržby, ne jen zmínky ve zprávách.
3. **Není už pozdě?** Jestli je firma zdravá a jestli už nadšení není započtené v ceně.
4. **Co s tím?** Na jak dlouho se hodí, kolik se dá ztratit a co by názor změnilo.

## 2. Co jsem zjistil

### Vlastní měření na skutečných cenách
Denní ceny 474 amerických firem, únor 2013 až únor 2018. Model se vždy učil jen z minulosti a výběr se pak ověřil na dalším období. Započten poplatek 0,1 % za obchod.

| Horizont | Výběr modelu ročně | Průměr všech firem ročně | Počet období |
|---|---|---|---|
| Týden | 5,7 % | 12,1 % | 189 |
| Měsíc | 4,4 % | 12,1 % | 44 |
| Půl roku | -1,4 % | 10,2 % | 6, příliš málo na závěr |

**Závěr:** ze samotného grafu ceny se vítězové spolehlivě vybrat nedali.

Dobře naopak vyšlo **riziko**. Rozpětí, do kterého se cena měla vejít v 80 % případů, sedělo v 83 % (týden), 81 % (měsíc) a 76 % (půl roku). Kolísavé firmy navíc většinou zůstávaly kolísavé.

Omezení: jeden trh, pět převážně růstových let, jen firmy s téměř úplnou řadou cen. Dnešní trh se může chovat jinak.

### Co říkají studie
- **Zájem lidí má krátký účinek.** Růst hledanosti na Googlu předpovídal vyšší cenu zhruba na dva týdny. Podle pozdější práce se efekt i následný obrat týkal hlavně menších firem.
- **Populární téma není totéž co dobrá investice.** Specializované (hlavně tematické) ETF ztratily za prvních pět let asi 30 % po očištění o riziko, protože jejich akcie byly při vzniku fondu předražené.
- **Známé signály slábnou.** U 97 publikovaných signálů byl výnos po zveřejnění o 58 % nižší.
- **AI taky není věštec.** Výhody obchodování řízeného jazykovými modely při delším a širším testu často zmizely.

### Důsledek pro návrh
Nejzajímavější není téma, o kterém všichni mluví. Je to téma, kde **zájem a skutečné tržby rostou, ale cena ještě neutekla**. Aplikace proto porovnává tři věci: pozornost, čísla firem a cenu.

## 3. Podobné aplikace

| Aplikace | Co dělá | Co si vzít | Co chybí pro tento účel |
|---|---|---|---|
| Simply Wall St (placená, má verzi zdarma) | Zdraví firmy v jednom obrázku | Srozumitelnost pro laika | Nezačíná u trendů |
| Danelfin (komerční) | AI skóre: šance, že akcie porazí trh | Skóre vázané na horizont | Těžko ověřitelné zvenku |
| Seeking Alpha (placená) | Známky po oblastech a články | Známky zvlášť za hodnotu, růst atd. | Hodně textu, jen akcie obchodované v USA |
| TradingAgents (open source, Apache 2.0) | AI agenti pro finanční rešerši | AI jako rešeršista | Terminál, ne přehledné UI |
| ai-hedge-fund (open source, MIT) | AI „investoři“ a zpětný test proti trhu | Test proti trhu | Terminál; sám se označuje jen za výukový |
| daily_stock_analysis (open source, MIT) | Denní AI zpráva ke sledovaným akciím | Riziko, spouštěče, kontrolní seznam | Hlavní dokumentace čínsky, vychází z hotového seznamu akcií |
| Ghostfolio (open source, AGPL 3) | Evidence portfolia | Čisté, minimalistické UI | Nehledá, co koupit |
| OpenBB (open source, Apache 2.0) | Napojení na finanční data | Případný další zdroj dat | Nástroj pro vývojáře |

Popisy vycházejí z dokumentace a srovnání, aplikace jsem nespouštěl. Žádnou jsem nenašel, která by šla od **tématu přes fakta k firmě** a byla v češtině. Doporučuji proto vlastní aplikaci, ne úpravu cizí.

## 4. Jaká fakta aplikace sbírá

| Druh | Co přesně | Zdroj | Cena |
|---|---|---|---|
| **Pozornost** | Návštěvnost článků o tématu na Wikipedii, vývoj v čase | Wikimedia | zdarma |
| **Události** | Zakázky, regulace, produkty, výsledky, změny vedení | Google News, zprávy Yahoo | zdarma |
| **Čísla firmy** | Růst tržeb, marže, dluh, hotovost, ocenění | Yahoo; pro USA ověření v SEC EDGAR | zdarma |
| **Cena a riziko** | Vývoj ceny, kolísavost, největší propad | Yahoo | zdarma |
| **Souvislosti** | Přečtení zdrojů, rozpor mezi nimi, dopad na firmy | AI s vyhledáváním na webu | placené za dotaz |

- Google Trends by se hodil víc než Wikipedie, ale jeho oficiální rozhraní je jen pro schválené testery. Dá se doplnit později.
- Yahoo přes knihovnu yfinance není oficiální rozhraní a může občas vypadnout. Aplikace pak ukáže stáří dat, nic si nedomyslí.
- Dostupnost Yahoo, Wikimedia a Google News jsem odsud zatím nevyzkoušel, síť tohoto prostředí je nepouští.

## 5. Jak vzniká hodnocení

### Téma: ve které je fázi

| Zájem | Cena firem v tématu proti trhu | Fáze |
|---|---|---|
| roste | ještě ne | **Rozjíždí se**: nejzajímavější k prověření |
| roste | výrazně padá | **Padá**: nejdřív zjistit proč |
| roste | roste | **Horké**: pozor na předražení |
| neroste | roste | **Cena běží napřed** |
| neroste | neroste | **Klid** |

### Firma: čtyři samostatné známky

| Známka | Číselná fakta | Nečíselná fakta |
|---|---|---|
| Zdraví | Piotroského F-skóre, hrubý zisk / aktiva, Altmanovo Z″ | vedení, spory, regulace |
| Ocenění | EBITDA / EV a volná hotovost / EV proti všem sledovaným firmám | proč je levná nebo drahá |
| Trend ceny | vývoj proti trhu za 12 měsíců bez posledního | co pohyb způsobilo |
| Riziko | kolísavost, největší propad | na čem je firma závislá |

Známky zůstanou vidět zvlášť, aby jedno číslo neskrylo problém. Chybějící údaj se ukáže jako „neznámé“, nikdy jako průměr.

### Horizont mění váhu
- **Krátce (týdny):** trend ceny, riziko, fáze tématu. Nejméně spolehlivé, vždy s upozorněním.
- **Středně (měsíce):** trend, zdraví, ocenění, riziko.
- **Dlouze (roky):** zdraví, ocenění, riziko. Denní zprávy téměř nerozhodují.

### Výsledek místo „KUP“
**Stojí za úvahu / Sledovat / Spíš ne**, vždy s důvody pro, důvody proti, pravděpodobným rozpětím ceny a tím, co by závěr vyvrátilo.

## 5a. Co změnilo porovnání s literaturou
| Dřív | Teď | Proč |
|---|---|---|
| Růst tržeb zvyšoval známku zdraví | F-skóre, hrubý zisk / aktiva, Z″ | Vlastní hranice nahradily zveřejněné vzorce; rychlý růst aktiv byl v datech spojen s nižšími výnosy |
| P/E a P/S | EBITDA / EV a volná hotovost / EV | Zahrnují dluh; EBITDA / EV vyšla ve srovnání nejlépe |
| Trend za 3 a 12 měsíců | 12 měsíců bez posledního | Obvyklá definice momenta |
| Vazba na téma přidávala body | Jen informace | Není doklad, že zvyšuje výnos |
| Kolísavost ze 3 měsíců | EWMA s návratem k dvouletému průměru | Přesnější rozpětí na delší dobu |

Hranice známek a váhy jsou naše volba. Na zdroje odkazuje stránka „Jak to počítám“ v aplikaci.

## 6. Pravidla pro AI
- Každé tvrzení musí mít odkaz a datum. Odkaz, který vyhledávání skutečně nevrátilo, aplikace zahodí.
- Fakt a odhad jsou graficky oddělené.
- Povinně hledá i důvody **proti**.
- Čísla nebere AI z hlavy, dostane je z dat.
- Pravděpodobnost je označená jako odhad AI, ne jako změřená hodnota.
- Bez AI klíče funguje zbytek aplikace normálně.

## 7. Kontrola, jestli to funguje
**Deník odhadů:** každé uložené hodnocení dostane datum a cenu. Aplikace pak ukazuje, jak dopadlo proti širokému trhu. Fakta ze zpráv nejdou poctivě testovat zpětně, protože AI už může znát, jak to dopadlo. Skutečný důkaz tedy vznikne až časem.

## 8. Obrazovky
- **Úvod:** otázka na firmu, číselník se všemi sledovanými firmami, kdo dnes obstál a čím se aplikace liší.
- **Firma:** závěr s jednou větou proč, čtyři známky, důvody pro i proti, „Než koupíš“, rozpětí ceny, AI rešerše, zprávy.
- **Trendy, Moje, Plán, Jak se mi daří, Jak to počítám, Účet.**

## 9. Technické řešení
Python (FastAPI) a vlastní web, spuštění na vlastním počítači, otevře se v prohlížeči. Od prosince 2026 jde stejná aplikace pustit i na internetu pro pozvané (NASAZENI.md), data jsou pak v databázi Postgres. Data a deník zůstávají v počítači, dotazy pro AI odcházejí poskytovateli. Oddělené části: sběr dat, hodnocení, AI rešerše, UI, takže zdroj dat jde vyměnit bez zásahu do zbytku.

## 10. Postup
1. **Základ:** Trendy, Téma, Firma s číselnými fakty a zprávami. Bez placených služeb.
2. **AI rešerše:** pro a proti, zdroje, odhad vývoje.
3. **Deník** a vyhodnocení odhadů.

Po každém kroku testy a kontrola vzhledu. Mimo první verzi: automatické obchodování, napojení na brokera, upozornění do mobilu.

## 11. Co aplikace neslíbí
Že poradí jistý zisk. Zrychlí hledání, ukáže fakta a protiargumenty a pohlídá riziko. Rozhodnutí je na uživateli, nejde o investiční poradenství.

## Zdroje
- [Da, Engelberg, Gao: In Search of Attention](https://rady.ucsd.edu/faculty/directory/engelberg/pub/portfolios/GOOGLE.pdf), [shrnutí Notre Dame](https://news.nd.edu/news/research-google-can-help-predict-stock-market/)
- [Ben-David a kol.: Competition for Attention in the ETF Space](https://nber.org/papers/w28369)
- [McLean, Pontiff 2016](https://www.gwern.net/doc/economics/2016-mclean.pdf)
- [Can LLM-based Financial Investing Strategies Outperform the Market in Long Run?](https://arxiv.org/abs/2505.07078)
- [Google Trends API (alfa)](https://developers.google.com/search/apis/trends), [SEC EDGAR API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces), [Wikimedia Analytics API](https://doc.wikimedia.org/analytics-api)
- [TradingAgents](https://github.com/TauricResearch/TradingAgents), [ai-hedge-fund](https://github.com/virattt/ai-hedge-fund), [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis), [Ghostfolio](https://github.com/ghostfolio/ghostfolio), [OpenBB](https://github.com/OpenBB-finance/OpenBB)
- [Simply Wall St a Seeking Alpha](https://simplywall.st/vs/simply-wall-street-vs-seeking-alpha), [Danelfin a Seeking Alpha](https://www.stork.ai/compare/danelfin-vs-seeking-alpha)

Studie jsem nečetl celé. Čerpám z abstraktů a shrnutí ve výsledcích vyhledávání.
