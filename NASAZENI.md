# Naysay na internetu zdarma

Aplikace poběží u [Renderu](https://render.com/docs/free), účty a nákupy budou v databázi u [Neonu](https://neon.com/docs/introduction/plans). Oboje na bezplatném tarifu. Neon kartu nechce. **Kdyby ji chtěl Render, nezadávej ji.** Bez karty ti nemá co strhnout, při překročení limitu službu jen zastaví do konce měsíce.

## 1. Databáze
1. Na [neon.com](https://neon.com) si založ účet přes GitHub, tarif Free.
2. Vytvoř projekt `naysay`, oblast **AWS Europe (Frankfurt)**.
3. Klikni na **Connect** a zkopíruj adresu, která začíná `postgresql://`. Je to heslo k datům, nikomu ho neposílej, ani do chatu.

Databázi `naysay` popisuje soubor `neon.ts`. Kdo má [Neon CLI](https://neon.com/docs/reference/neon-cli), propojí si s ní složku projektu příkazy `neon link` a `neon deploy`. Ty uloží adresu do `.env.local` a Naysay si ji při spuštění načte sám. **Pak ale i na vlastním počítači pracuješ s ostrými daty.** Soubor `.env.local` nepatří na GitHub a git ho vynechává.

## 2. Aplikace
1. Na [render.com](https://render.com) si založ účet přes GitHub.
2. Zvol **New**, pak **Blueprint** a vyber repozitář `invest`. Nastavení se načte z `render.yaml`.
3. Do pole `DATABASE_URL` vlož adresu z Neonu a potvrď. U služby musí být **Free**.
4. První sestavení trvá několik minut. Pak nahoře uvidíš adresu končící `.onrender.com`.

## 3. Tvůj účet správce
1. V Renderu otevři službu `naysay`, záložku **Environment**, a zkopíruj hodnotu `NAYSAY_KOD`.
2. Na adrese Naysay klikni na **Mám pozvánku**, vlož kód a založ si účet. Druhý správce už vzniknout nemůže.
3. Kód nikomu nedávej. Kdybys zapomněl heslo, nastavíš si s ním nové na adrese `…onrender.com/#/obnova`.

## 4. Pozvánky
Klikni vpravo nahoře na svoje jméno, zadej, pro koho pozvánka je, a pošli odkaz. Platí jednou a 14 dní. Na stejném místě pošleš odkaz na nové heslo nebo účet smažeš.

## Co čekat od verze zdarma
- Po 15 minutách bez návštěvy se server uspí. Další otevření trvá asi minutu.
- Po uspání se zapomenou klíče ke Claudovi a Trading 212 a vložíš je znovu. Nákupy i účty zůstanou.
- Neon se umí vrátit jen o 6 hodin zpět. Jednou za čas si proto na stránce účtu stáhni zálohu.
- Každá změna v hlavní větvi na GitHubu se nasadí sama.

## Obnova ze zálohy
Do prázdné databáze, z počítače se staženým Naysay:

```bash
DATABASE_URL="postgresql://…" python storage.py naysay-zaloha.json
```

Bez `DATABASE_URL` se použije adresa z `.env.local`, pokud tam je.

## Než to pustíš všem
Verze pro pozvané je zkušební. Data z Yahoo Finance jsou neoficiální cestou a pro osobní použití, veřejná služba potřebuje licencovaný zdroj. Závěry u konkrétních akcií navíc můžou být investiční doporučení a ukládáš cizí osobní údaje, takže před veřejným spuštěním to má vidět právník.

Volitelné proměnné: `NAYSAY_ADRESA` (vlastní doména, víc oddělíš čárkou), `NAYSAY_KONTAKT` (kontakt na stránce Soukromí).
