# myStash (česky)

**Zápisník, který za tebe vede tvůj AI asistent.**
Řekneš asistentovi *„zapamatuj si to“* a za týden se v libovolném AI nástroji zeptáš *„co víme o…?“*.
myStash ukládá znalosti jako obyčejné textové soubory na **tvém** počítači, propojené odkazy jako osobní Wikipedie.

Funguje s Claude, GitHub Copilotem, Gemini, Google Antigravity, Cursorem, Codexem a dalšími asistenty (přes MCP).

## K čemu to je

Každý den se dozvíš věci, které se pak špatně dohledávají: jak funguje nějaký proces, co je domluvené s dodavatelem,
který formulář použít, proč se něco minule pokazilo. Končí to rozházené v e-mailech, chatech a v hlavě.
AI asistent ti umí skvěle pomoct, jenže **po skončení konverzace všechno zapomene**.

myStash je ta chybějící paměť:

| Bez myStash | S myStash |
|---|---|
| AI vysvětluješ pořád dokola stejné souvislosti | AI si je dohledá sama |
| Znalosti jsou v e-mailech, chatech, na papírcích | Jedno prohledávatelné místo, které AI udržuje v pořádku |
| Poznámky stárnou a duplikují se | AI doplňuje existující stránky, neduplikuje, píše datum a zdroj |
| Poznámky jsou zamčené v jedné aplikaci | Obyčejné Markdown soubory, čitelné kdekoli (i v Obsidianu) |

### Příklad z jednoho týdne

**Pondělí:** po telefonátu s dodavatelem napíšeš asistentovi:

> *„Ulož do stashe: kancelářské potřeby od PaperCo – objednávky nad 500 € schvaluje Jana z financí,
> dodání trvá 3 pracovní dny, faktury chodí na faktury@nasefirma.example.“*

Asistent nejdřív prohledá stash, pak ti **ukáže, co chce zapsat, a uloží to až po tvém „ano“**:

```markdown
---
type: howto
summary: Jak objednat kancelářské potřeby u PaperCo – limit schválení, doba dodání, fakturace.
source: telefonát s PaperCo, 21. 12. 2026
---
# Objednávání kancelářských potřeb (PaperCo)
- Objednávky nad **500 €** schvaluje Jana (finance) – viz [[schvalovani-vydaju]]
- Dodání: 3 pracovní dny
- Faktury: faktury@nasefirma.example
```

**Čtvrtek:** kolega se ptá, jak to je. Zeptáš se asistenta (klidně jiného):

> *„Jak objednáváme papír a kdo to schvaluje? Podívej se do stashe.“*

→ *„U PaperCo. Nad 500 € schvaluje Jana, dodání do 3 pracovních dnů. (Zdroj: telefonát 21. 12.)“*

**Za měsíc** se limit změní na 700 €. Řekneš *„aktualizuj to ve stashi“* a asistent upraví jen ten jeden řádek.
Zaznamená, kdo a kdy to změnil, a starou verzi jde kdykoliv vrátit.

### Další nápady
- **Procesy:** cesťáky, dovolená, schvalování faktur, nástup nového kolegy.
- **Dohody a rozhodnutí:** co se na které schůzce rozhodlo a proč.
- **Návody k nástrojům:** „jak vyexportovat měsíční report z CRM“.
- **Problémy a řešení:** „tiskárna ve 2. patře potřebuje…“, „VPN přestane fungovat, když…“.
- **Projekty:** stav, kontakty, termíny, otevřené otázky – jedna stránka na téma, propojené odkazy.

Všechno si můžeš prohlížet na webu s interaktivním **grafem** souvislostí (http://127.0.0.1:8080)
nebo otevřít složku v [Obsidianu](https://obsidian.md).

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
5. Doplňky: chytřejší hledání a web s grafem (když je k dispozici Node.js)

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

Další dokumentace (anglicky) je v [README.md](README.md) a ve složce [docs/](docs/).
Pokud ti myStash šetří čas, můžeš projekt podpořit přes [GitHub Sponsors](https://github.com/sponsors/razzyrip). 💛
