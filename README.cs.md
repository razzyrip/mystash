# myStash (česky)

**Osobní šuplík se znalostmi pro tvého AI asistenta.**
Poznámky, fakta a nápady z tvé práce ukládáš do „šuplíku“ – stashe – a AI si do něj sáhne, kdykoli potřebuje
kontext. Čím víc tam toho je, tím líp AI rozumí tobě a tvému prostředí.

Funguje s Claude, GitHub Copilotem, Gemini, Google Antigravity, Cursorem, Codexem a dalšími asistenty s podporou MCP.

![Graf znalostí myStash](docs/img/graph.png)
*Webové zobrazení: všechny stránky stashe a jejich propojení (smyšlený příklad).*

## Myšlenka

Představ si to jako **tahák nebo zápisník**, který si vedete spolu s AI.

1. **Poznamenáš si věc** – stačí asistentovi říct *„zapiš to do myStash“*.
   Rozhodnutí, jak něco u vás funguje, kontakt, opakovaný problém a jeho řešení, nápad na později.
2. **myStash ji uloží** – jako krátkou Markdown stránku na správné místo, propojenou s příbuznými stránkami,
   s datem a zdrojem informace.
3. **AI si do šuplíku sáhne, když to potřebuje** – než odpoví, podívá se, co už víš,
   takže jí nemusíš pořád dokola vysvětlovat stejné souvislosti.

Postupně z toho vznikne mapa *tvého* světa: projekty, nástroje, procesy, pojmy a zvyklosti.
Asistent s touhle mapou odpovídá podle tvé situace, ne obecně.

### Znalosti, které zůstávají aktuální

Zápisník pomáhá, jen když je aktuální. AI se k myStash připojuje přes **MCP** (Model Context Protocol)
a malý engine za tím drží pořádek:

- **Nejdřív hledá, pak zapisuje** – nová informace se doplní do existující stránky, nevzniká duplicita.
- **Změny, ne kopie** – když se něco změní, upraví se původní řádek; každá verze se uchová a jde vrátit.
- **Zdroj a datum** u každé stránky, takže víš, jak je informace čerstvá a spolehlivá.
- **Kontrola při každém zápisu** – povinná metadata, odkazy mezi stránkami, žádná hesla ani klíče.
- **Pravidelná kontrola zdraví** – rozbité odkazy, osamocené nebo zastaralé stránky k úklidu.
- **Máš to pod kontrolou** – asistent ukáže, co chce zapsat, a uloží to až po tvém souhlasu.

### Jak to vypadá

> **Ty:** *Zapiš do myStash: cestovní náhrady se odevzdávají do 5. dne v měsíci a schvaluje je vedoucí týmu.*
>
> **AI:** *Našla jsem stránku „Výdaje“ – doplním sekci „Termíny“ s tímto pravidlem (zdroj: ty, 22. 12. 2026). Souhlasíš?*
>
> **Ty:** *Ano.*
>
> … o týden později, v jiném nástroji …
>
> **Ty:** *Potřebuju odevzdat cesťák za prosinec – něco, co bych měl vědět?*
>
> **AI:** *Podle tvého stashe: do 5. ledna, schvaluje vedoucí týmu.*

Samotný stash je obyčejná složka s textovými soubory, které patří tobě:

```markdown
---
type: howto
summary: Jak fungují cestovní náhrady – termín, schválení, kam odevzdat.
source: uživatel, 2026-12-22
---
# Výdaje
## Termíny
- Cestovní náhrady se odevzdávají do **5.** dne v měsíci; schvaluje vedoucí týmu. Viz [[schvalovani]]
```

**Co typicky patří do stashe:** jak fungují procesy (schvalování, nástup, vydání), rozhodnutí a jejich důvody,
návody k nástrojům, problémy a jejich řešení, kontext projektů, pojmy a zkratky, nápady na později.
Nepatří tam: hesla, tajné klíče a citlivé osobní údaje.

Stash si můžeš prohlížet i sám – na webu s vyhledáváním a interaktivním grafem souvislostí
(http://127.0.0.1:8080), nebo otevřením složky v [Obsidianu](https://obsidian.md).

## Instalace (asi minuta)

**macOS / Linux** (Terminál):
```sh
curl -LsSf https://raw.githubusercontent.com/razzyrip/mystash/main/install.sh | sh
```
**Windows** (PowerShell):
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/razzyrip/mystash/main/install.ps1 | iex"
```

Průvodce mluví česky (podle jazyka systému) a položí pět otázek. Stačí mačkat Enter:
1. Jen pro mě / pro tým / připojit se k týmu
2. Kam ukládat znalosti (`~/myStash`)
3. Které AI asistenty připojit (nalezené jsou předvybrané)
4. Spouštět automaticky po startu počítače
5. Doplňky (když je k dispozici Node.js 20+): hezčí web (Quartz) a napojení chytřejšího hledání qmd, pokud je nainstalované – jinak vypíše jeden příkaz, jak ho doinstalovat

Nejsou potřeba admin práva, Docker ani znalost Pythonu. Nastavení AI nástrojů se před změnou zálohuje.

**Nebo to nech udělat AI:** vlož asistentovi
*„Nainstaluj mi myStash z https://github.com/razzyrip/mystash podle sekce ‚For AI agents‘ v jeho README.“*

## Používání
Po instalaci asistenta restartuj (v Antigravity *Manage MCP servers → Refresh*) a piš mu normálně:
> „Ulož do stashe, že …“ · „Co víme o …? Podívej se do stashe.“ · „Uklid můj stash.“

Asistent nejdřív hledá, změnu ti ukáže a zapíše až po tvém souhlasu.

```sh
mystash status | doctor | start | stop | restart | logs | uninstall
```

**Soukromí:** myStash nic nikam neposílá, soubory leží u tebe. Když ale asistent stránku *čte*, jde její text
k poskytovateli AI jako každá jiná zpráva v chatu. Hesla ani citlivé osobní údaje proto neukládej
(myStash odmítne zápis, který vypadá jako heslo nebo klíč).

## Aktualizace
```sh
mystash update      # stáhne nejnovější verzi, obnoví skilly a restartuje službu
mystash --version   # verze + commit
```
Pak v asistentovi znovu načti nástroje (Antigravity *Manage MCP servers → Refresh*, jinde restart).
Poznámky i nastavení zůstanou. Nebo řekni asistentovi: *„Aktualizuj myStash podle docs/updating.md v jeho repu.“*
Jak to celé funguje: [docs/how-it-works.md](docs/how-it-works.md), aktualizace podrobně: [docs/updating.md](docs/updating.md).

Další dokumentace (anglicky) je v [README.md](README.md) a ve složce [docs/](docs/).
Pokud ti myStash šetří čas, můžeš projekt podpořit přes [GitHub Sponsors](https://github.com/sponsors/razzyrip)
nebo převodem přes QR kód (CZK i EUR, detaily v [docs/support.md](docs/support.md)). Děkuju! 💛

<img src="docs/img/qr-platba-czk.png" width="130" alt="QR Platba CZK"> <img src="docs/img/qr-sepa-eur.png" width="130" alt="EPC QR EUR">

Vytvořil **Libor Ripper** – [liborripper.cz](https://liborripper.cz).
