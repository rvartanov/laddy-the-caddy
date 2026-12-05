# Laddy installeren en beheren

[English](operations.md) · **Nederlands**

Lees eerst de [lokale demo](quickstart.nl.md). Gebruik een eigen Linux-account zonder rootrechten dat als enige toegang tot de gegevensmap heeft. Zet Caddy en optionele programma's op een vertrouwd uitvoerpad. Controleer de versies aan de hand van de [versienotities (Engels)](../CHANGELOG.md). Draai Laddy niet als root en niet onder het serviceaccount van een bestaande reverse proxy.

## Standaardpoorten en bestanden

| Onderdeel | Standaard of locatie | Bereik |
| --- | --- | --- |
| Beheerinterface | `127.0.0.1:8877` | Alleen loopback, met aanmelding |
| Beheerd lokaal HTTP | `127.0.0.1:8780` | Alleen loopback |
| Beheerd lokaal HTTPS | `127.0.0.1:8781` | Alleen loopback, als dit is ingesteld |
| Caddy-beheer-API | `admin.sock` in de gegevensmap | Privé-Unix-socket |
| Gegevens van Laddy | `~/.local/state/laddy` | Alleen de eigenaar, modus 0700 |
| Logboek en instellingen | `caddy.log`, `state.json`, `previous.json` | Privé; kunnen informatie over diensten bevatten |
| Beheerwachtwoord | `web-password` | Privé; modus 0600 |
| Aangepaste beheergebruikersnaam | `web-username` | Privé; modus 0600. Ontbreekt dit bestand, dan is de naam `laddy`. |
| Certificaatopslag | `caddy-data/` | Privé; bevat ondertekeningssleutels en sleutels van sites |

Met `python3 -m laddy --help` of `laddy --help` zie je `--data`, `--port`, `--proxy-port` en de optionele instellingen voor toegang. Kies verschillende, vrije hoge poorten. Lokaal HTTPS gebruikt altijd de ingestelde lokale HTTP-poort plus één. Voor een werkende route moet de doeldienst bereikbaar zijn op `127.0.0.1:<poort>`. Een pad beperkt welke verzoeken naar de doeldienst gaan, maar verwijdert het padvoorvoegsel niet en herschrijft de app niet.

Gebruikt een doeldienst HTTPS? Houd certificaatcontrole ingeschakeld en zorg dat het certificaat vertrouwd en geldig is voor de verbinding via loopback. HTTPS naar de doeldienst staat los van het certificaat dat Laddy aan de browser toont.

## Beheer op afstand

Laat de interface op loopback luisteren. Maak vanaf een vertrouwde computer een SSH-verbinding met je eigen host en stuur **dezelfde lokale en externe poort** door:

```sh
ssh -N -L 127.0.0.1:8877:127.0.0.1:8877 operator@host.example
```

Vervang de voorbeeldgebruiker en -hostnaam. Open **http://127.0.0.1:8877** op de client. De app verwacht de exacte loopbackwaarden voor de HTTP-headers `Host` en `Origin` op de ingestelde beheerpoort. `localhost` of een willekeurige reverse proxy die de browser bereikt, is dus niet hetzelfde. Publiceer deze interface niet via Caddy, Funnel, een LAN-bridge of een vanaf internet doorgestuurde poort. Laat doeldiensten zo mogelijk via loopback op dezelfde machine luisteren. Een beheer-VLAN kan toegang tot SSH beperken, maar maakt geen andere herkomst geldig voor Laddy.

Privébeheer via Tailscale is optioneel en gebruikt een aparte, expliciet ingeschakelde ingang. Start de app met `--trusted-serve-host AUTHORITY --trusted-device-file FILE`. `AUTHORITY` is de exacte hostnaam in kleine letters die Serve doorgeeft; voeg de poort alleen toe als die niet 443 is (een expliciete :443 wordt genormaliseerd). Zet per regel één toegestaan Tailscale-IPv4- of IPv6-adres in een normaal bestand dat alleen de eigenaar kan lezen en schrijven (0600), buiten Git. Routeer uitsluitend die privé-HTTPS-ingang van Serve naar de beheerpoort op loopback. Laddy controleert de adressenlijst en de doorgestuurde headers, weigert Funnel en vraagt nog steeds om een beheeraanmelding. Formulieren accepteren alleen de bijbehorende HTTPS-herkomst. Vervang Serve hier niet door een andere proxy of een publieke ingang.

Open de privétegel via HTTPS. Vul je bestaande gebruikersnaam en wachtwoord voor Laddy-beheer in en kies **Inloggen**. De pagina gebruikt je opgeslagen taal of de taal van je browser. Kies **Uitloggen** onder **Instellingen** om de sessie te beëindigen. Een sessie duurt maximaal één uur en vervalt als Laddy opnieuw start of de beheergegevens wijzigen. Probeer het na vijf mislukte inlogpogingen vanaf hetzelfde toegestane apparaatadres over een minuut opnieuw. Via directe loopback en voor clients met een geldige Basic Authorization-header blijven de bestaande inloggegevens werken.

### Aanmeldgegevens wijzigen

```sh
laddy set-username operator
laddy reset-password
```

Voeg aan beide opdrachten `--data PAD` toe als je een andere gegevensmap gebruikt. De wijzigingen gelden zonder herstart. Een reset genereert en bewaart privé een nieuw wachtwoord. Het commando toont alleen waar het bestand staat, niet het wachtwoord. Loop de toegestane adressen na als je van apparaat wisselt.

## Draaien als gebruikersdienst

Installeer de virtuele omgeving op het pad uit de [README](../README.nl.md#installeren-op-linux). Voer vanuit de repository uit:

```sh
install -Dm644 packaging/laddy.service ~/.config/systemd/user/laddy.service
systemctl --user daemon-reload
systemctl --user enable --now laddy.service
systemctl --user status laddy.service
```

Bekijk opstartproblemen lokaal met `journalctl --user -u laddy.service -n 50`. Plaats geen inloggegevens of configuratie in openbare plakdiensten of tickets. Moet de dienst zonder actieve aanmeldsessie draaien? Controleer met een beheerder hoe je Linux-distributie systemd-gebruikerssessies afhandelt. De meegeleverde unit schakelt geen publieke toegang en geen publicatie via Tailscale in.

Voor afwijkende opties kun je de unit of een gebruikers-drop-in aanpassen. In een systemd-drop-in moet een lege regel `ExecStart=` de oorspronkelijke instelling wissen voordat je een nieuw startcommando opgeeft. Draai niet tegelijk de dienst en een opdracht op de voorgrond tegen dezelfde gegevensmap.

## Optionele toegang

### Tailscale Serve en Funnel

Schakel dit alleen in op een geschikte computer die je zelf beheert. Controleer eerst of HTTPS in het tailnet aanstaat en geef het Laddy-account alleen de Tailscale-operatorrechten die nodig zijn. Voor Funnel is ook toestemming in het tailnetbeleid nodig. Laddy past het organisatiebeleid niet voor je aan.

```sh
laddy --tailscale /usr/bin/tailscale
```

Gebruik de echte `.ts.net`-hostnaam van de machine en kies een vrije poort die je voor deze ingang reserveert. Privétoegang via het **tailnet** volgt het Tailscale-beleid. Met **Funnel** op 8443 of 10000 kan iedereen die de URL bereikt bij de dienst. Houd zo nodig aanmelding op de doeldienst ingeschakeld. Laddy laat poort 443 ongemoeid, vervangt geen bezette ingangen en verwijdert alleen routes waarvan het exact kan vaststellen dat het ze zelf beheert. Per poort is er maximaal één Laddy-route. Bekijk de inventaris vóór wijzigingen en test de daadwerkelijke toegang waar passend met een bevoegde én een onbevoegde client.

### Rechtstreeks publiek HTTPS

Gebruik dit alleen op een computer en netwerk die je publiek toegankelijk mag maken. Plan eerst DNS en firewallregels en start Laddy met beide publieke luisterpoorten:

```sh
laddy --public-http-port 18080 --public-https-port 18443
```

1. Stel publieke DNS in voor een eigen hostnaam (`app.example.org` staat hier alleen als voorbeeld). Publiceer geen IPv6-record als de verbinding niet via IPv6 bij de beoogde ingang komt.
2. Stuur publieke TCP-poorten 80 en 443 vanaf je eigen router of ingang door naar de ingestelde hoge poorten. Beide poorten luisteren op alle IPv4-interfaces zodra je een toepasselijke route activeert. Beperk de firewall en NAT tot de bedoelde ingang. Stuur de beheerinterface of de doeldienst zelf niet door.
3. Bekijk het voorstel voor de route **Publiek via Caddy** en pas het toe. Bevestig dat je toegang via internet wilt. Dit kan ertoe leiden dat Caddy een publiek ACME-certificaat voor de hostnaam aanvraagt.
4. Controleer het TLS-certificaat en het antwoord van de app vanaf een andere client. Succesvol toepassen betekent alleen dat Laddy de configuratie heeft geladen. Controleer bij problemen **Certificaten**, het privélogboek van Caddy, DNS en de bereikbaarheid. Laddy lost geen problemen op met registrars, firewalls, conflicterende proxies of ACME-limieten.

Gebruikt je site al een publieke proxy? Bepaal dan eerst welke proxy de luisterpoorten en hostnaam hoort te beheren. Laddy wijzigt bestaande reverse proxies niet.

### Lokaal HTTPS

De lokale CA van Caddy is geen publieke certificaatautoriteit. Gebruik je haar voor een eigen dienst, controleer de identiteit van de CA via een apart vertrouwd kanaal en importeer alleen het publieke rootcertificaat op clients die je beheert. Het standaardpad is `~/.local/state/laddy/caddy-data/caddy/pki/authorities/local/root.crt`. Gebruik bij `--data` de bijbehorende gegevensmap. Kopieer of deel nooit de privésleutel van de CA. De [lokale demo](quickstart.nl.md#4-probeer-lokaal-https-en-zet-de-route-terug) laat zien hoe je met curl controleert zonder de vertrouwde certificaten van je computer aan te passen.

## Terugzetten en herstellen

**Een wijziging terugzetten:** open **Overzicht → Terugzetten controleren** voor een voorbeeld van de vorige werkende revisie. Pas deze pas na controle toe. Het is één herstelpunt, geen back-up of revisiegeschiedenis.

**Toepassen mislukt:** Laddy probeert de vorige Caddy-configuratie en de exacte Tailscale-routes die het zelf beheert te herstellen. Kan het herstel niet worden bevestigd, dan stopt Laddy zijn eigen Caddy en pauzeert het schrijfbewerkingen. Na een onderbroken wijziging bewaart Laddy `pending.json` en start het zijn eigen Caddy zonder routes. Een bestaande Caddy blijft zelfstandig. Een conflicterende of buiten Laddy gewijzigde ingang kan het beheer ook pauzeren.

**Veilig herstellen:**

1. Stop **alleen** de getroffen Laddy-instantie. Maak een back-up van de volledige gegevensmap op opslag die alleen de eigenaar kan openen. Bewaar `pending.json` vóór controle en voeg het bestand niet toe aan een publieke melding.
2. Vergelijk de revisies `old` en `candidate` in het logboek met `state.json` en de huidige Tailscale-status. Controleer welke exacte routes van Laddy, als die er zijn, zijn gewijzigd. Laat andere routes en het organisatiebeleid ongemoeid. Ga niet verder als je niet kunt vaststellen wie de route beheert.
3. Herstel alleen de betrokken routes waarvan je de eigenaar kent naar een aantoonbaar werkende toestand. Zet de bijbehorende momentopname terug of start zo nodig een schone, geïsoleerde instantie. Controleer de momentopname, eigenaarschap, rechten en luisterpoorten **vóór** je het oude logboek opzijzet. Laat bij twijfel de instantie gepauzeerd en vraag een bevoegde beheerder om controle.
4. Start Laddy met de juiste opties en verifieer dat toegestane toegang werkt en onbevoegde toegang wordt geweigerd. Controleer publieke DNS en TLS afzonderlijk voor iedere actieve internetroute.

Maak bij een migratie privé een back-up van de configuratie en het CA-materiaal. Controleer DNS en poortdoorsturing voor de nieuwe host en stel expliciet vast welke Tailscale-ingangen die host mag beheren. Kopieer geen identiteitsgeheimen naar een publieke repository en laat niet twee instanties tegelijk dezelfde gegevensmap gebruiken.

[Terug naar het project](../README.nl.md) · [Beveiliging](../SECURITY.nl.md)

Je browsersessie blijft geldig als je Laddy via een link op een andere site opnieuw opent. Formulieren van andere sites blijven geblokkeerd.
