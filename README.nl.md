# Laddy the Caddy

[English](README.md) · **Nederlands**

**Huidige versie: Laddy 0.1 beta.** Valideer Laddy in een testopstelling voordat je productieverkeer doorstuurt.

**Een project van [MegaVibe](https://megavibe.nl/).** Een Linux-beheerpaneel voor Caddy-routes die je zelf beheert.

<img src="laddy/static/laddy-mascot.png" width="180" alt="Laddy, een groene pixelmascotte met een moersleutel en een ethernetkabel">

Laddy draait en beheert **een eigen Caddy-instantie**. Zoek in de webinterface lokale diensten, stel een route samen, bekijk wat er verandert en pas de wijziging toe. Kies Nederlands of Engels via **Settings → Language** (**Instellingen → Taal**). Een bestaande Caddy, Nginx of Apache blijft zelfstandig. Laddy importeert, vervangt of herstart zo'n bestaande installatie niet.

**Begin hier:** [Lokale demo in vijf minuten](docs/quickstart.nl.md) · [Installatie en beheer](docs/operations.nl.md) · [Beveiliging](SECURITY.nl.md) · [Versienotities (Engels)](CHANGELOG.md)

## Installeren op Linux

Je hebt Python 3.10+ nodig en Caddy op je `PATH` (getest met Caddy 2.11.7). Optioneel: `ss` voor het vinden van luisterpoorten, OpenSSL om lokale certificaten te bekijken, systemd voor een blijvende gebruikersdienst en Tailscale voor Serve/Funnel. De app heeft geen Python-afhankelijkheden tijdens gebruik en heeft geen rootrechten nodig.

Start vanuit een uitgecheckte repository of uitgepakt bronarchief:

```sh
python3 -m laddy
```

Open **http://127.0.0.1:8877** op die computer. Meld je aan als `laddy` met het gegenereerde wachtwoord in `~/.local/state/laddy/web-password`. Wijzig de gebruikersnaam met `laddy set-username NAAM` en genereer een nieuw wachtwoord met `laddy reset-password`. Gebruik voor toegang op afstand [een SSH-tunnel of een expliciet ingestelde privéroute via Tailscale Serve](docs/operations.nl.md#beheer-op-afstand). Maak de beheerinterface nooit publiek via Funnel of DNS.

Wil je het commando `laddy` installeren? Voer dan het volgende uit vanuit de bronmap:

```sh
python3 -m venv ~/.local/share/laddy/venv
~/.local/share/laddy/venv/bin/python -m pip install .
~/.local/share/laddy/venv/bin/laddy
```

Zie bij regelmatig gebruik de [systemd-gebruikersdienst](docs/operations.nl.md#draaien-als-gebruikersdienst). Deze stappen installeren vanuit broncode, niet vanuit een pakketregister.

## Kies de juiste toegang

| Toegang | Wie kan verbinden? | HTTPS |
| --- | --- | --- |
| Lokaal HTTP | Alleen dezelfde computer, via loopback | Geen |
| Lokaal HTTPS | Alleen dezelfde computer, via loopback | De eigen lokale CA van Caddy. Vertrouw die CA uitsluitend op clients die je beheert. |
| Privé via het tailnet | Clients die je Tailscale-beleid toestaat | Tailscale beheert HTTPS voor de `.ts.net`-hostnaam van het apparaat. |
| Publiek via Funnel | Iedereen op internet. Laddy gebruikt poort 8443 of 10000 en laat 443 ongemoeid. | Tailscale beheert HTTPS. |
| Rechtstreeks publiek | Iedereen op internet die de ingestelde ingang kan bereiken | Caddy vraagt en vernieuwt ACME-certificaten voor je domein. Publieke DNS en werkende aanvoer naar de luisterpoorten zijn vereist. |

De standaardinstallatie luistert **alleen op loopback**. Publiceren via Tailscale en rechtstreeks publiek HTTPS staan standaard uit. In het routeformulier zijn HTTPS richting de browser en het HTTP(S)-protocol naar de dienst op `127.0.0.1` afzonderlijke keuzes.

**Routes:** kies de hostnaam, het pad, de poort en het protocol van de doeldienst, en vervolgens het type toegang. De inventaris suggereert lokale luisterpoorten zonder doeldiensten te bevragen of een netwerk te scannen. Het voorbeeld valideert de Caddy-configuratie en, waar van toepassing, het beheer van Tailscale-ingangen. Om een publieke route toe te passen, moet je de publieke toegang expliciet bevestigen.

**Domeinen:** voeg een domein dat je beheert toe of leg vast welke naam je nog moet registreren. Laddy koopt geen domeinen, bevraagt geen register naar beschikbaarheid, wijzigt geen DNS en bewaart geen inloggegevens van registrars. Registratie en DNS regel je zelf.

**Certificaten:** zie hoe HTTPS wordt beheerd en, met OpenSSL, wanneer een Caddy-certificaat in Laddy's eigen opslag verloopt. Laddy leest de verloopdatum van Tailscale-certificaten niet uit. Een geldige configuratie bewijst niet dat de dienst publiek bereikbaar is of dat een certificaat is afgegeven.

**Terugzetten:** bekijk de vorige werkende revisie voordat je die terugzet. Laddy bewaart één herstelpunt. Lees [Terugzetten en herstellen](docs/operations.nl.md#terugzetten-en-herstellen) voordat je iets publiek maakt.

## Afbakening van de eerste versie

- Zelfstandige Linux-dienst met Nederlands- en Engelstalige webinterface, licht/donker thema en een terminalachtige mascotte. <img src="laddy/static/laddy-icon.png" width="24" height="24" alt="Laddy-pictogram">
- Alleen doelen op loopback. Laddy is geen algemene Caddyfile-editor, DNS-beheerder of volledig Tailscale-beheerpaneel.
- Laddy kan Tailscale Services ontdekken als de client ze rapporteert, maar adverteert of bewerkt geen `svc:`-services. Serve en Funnel zijn beperkt tot exact herkenbare routes die Laddy zelf beheert, op daarvoor gereserveerde poorten.
- De tests gebruiken een echte, geïsoleerde Caddy voor lokaal HTTP en HTTPS met een lokale CA, en controleren voorbeeld, toepassen en terugzetten. Valideer publieke ACME en publicatie via Tailscale op de beoogde computer en het beoogde netwerk voordat je een dienst blootstelt.

## Ontwikkelen of een probleem melden

```sh
python3 -m unittest discover -s tests -v
```

Lees [hoe je bijdraagt (Engels)](CONTRIBUTING.md) en [hoe je een beveiligingsprobleem privé meldt](SECURITY.nl.md). Plaats nooit productiedata, logbestanden of inloggegevens in een issue.
