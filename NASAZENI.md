# Kompas na internetu zdarma

Aplikace poběží u [Renderu](https://render.com/docs/free), účty a nákupy budou v databázi u [Neonu](https://neon.com/docs/introduction/plans). Oboje na bezplatném tarifu. Neon kartu nechce. **Kdyby ji chtěl Render, nezadávej ji.** Bez karty ti nemá co strhnout, při překročení limitu službu jen zastaví do konce měsíce.

## 1. Databáze
1. Na [neon.com](https://neon.com) si založ účet přes GitHub, tarif Free.
2. Vytvoř projekt `kompas`, oblast **AWS Europe (Frankfurt)**.
3. Klikni na **Connect** a zkopíruj adresu, která začíná `postgresql://`. Je to heslo k datům, nikomu ho neposílej, ani do chatu.

## 2. Aplikace
1. Na [render.com](https://render.com) si založ účet přes GitHub.
2. Zvol **New**, pak **Blueprint** a vyber repozitář `invest`. Nastavení se načte z `render.yaml`.
3. Do pole `DATABASE_URL` vlož adresu z Neonu a potvrď. U služby musí být **Free**.
4. První sestavení trvá několik minut. Pak nahoře uvidíš adresu končící `.onrender.com`.

## 3. Tvůj účet správce
1. V Renderu otevři službu `kompas`, záložku **Environment**, a zkopíruj hodnotu `KOMPAS_KOD`.
2. Na adrese Kompasu klikni na **Mám pozvánku**, vlož kód a založ si účet. Druhý správce už vzniknout nemůže.
3. Kód nikomu nedávej. Kdybys zapomněl heslo, nastavíš si s ním nové na adrese `…onrender.com/#/obnova`.

## 4. Pozvánky
Klikni vpravo nahoře na svoje jméno, zadej, pro koho pozvánka je, a pošli odkaz. Platí jednou a 14 dní. Na stejném místě pošleš odkaz na nové heslo nebo účet smažeš.

## Co čekat od verze zdarma
- Po 15 minutách bez návštěvy se server uspí. Další otevření trvá asi minutu.
- Po uspání se zapomenou klíče ke Claudovi a Trading 212 a vložíš je znovu. Nákupy i účty zůstanou.
- Neon se umí vrátit jen o 6 hodin zpět. Jednou za čas si proto na stránce účtu stáhni zálohu.
- Každá změna v hlavní větvi na GitHubu se nasadí sama.

## Obnova ze zálohy
Do prázdné databáze, z počítače se staženým Kompasem:

```bash
DATABASE_URL="postgresql://…" python storage.py kompas-zaloha.json
```

## Než to pustíš všem
Verze pro pozvané je zkušební. Data z Yahoo Finance jsou neoficiální cestou a pro osobní použití, veřejná služba potřebuje licencovaný zdroj. Závěry u konkrétních akcií navíc můžou být investiční doporučení a ukládáš cizí osobní údaje, takže před veřejným spuštěním to má vidět právník.

Volitelné proměnné: `KOMPAS_ADRESA` (vlastní doména, víc oddělíš čárkou), `KOMPAS_KONTAKT` (kontakt na stránce Soukromí).
