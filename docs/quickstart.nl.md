# Lokale demo in vijf minuten

[English](quickstart.md) · **Nederlands**

Dit voorbeeld gebruikt alleen je eigen computer. Je maakt uitsluitend een tijdelijke map met één demobestand bereikbaar. Gebruik vrije poorten; als `8090`, `8780`, `8781` of `8877` al bezet is, stop dan en kies een alternatief. Je hebt een uitgecheckte repository, Python 3.10+, Caddy en optioneel `curl` nodig.

## 1. Start een testdienst

In een terminal:

```sh
demo="$(mktemp -d)"
printf '%s\n' 'Hello from the demo backend.' > "$demo/index.html"
python3 -m http.server 8090 --bind 127.0.0.1 --directory "$demo"
```

Laat deze terminal draaien. Maak je thuismap niet bereikbaar met deze server.

## 2. Start een geïsoleerde Laddy

Open een andere terminal en voer dit uit in de hoofdmap van de repository:

```sh
state="$(mktemp -d /tmp/laddy-demo.XXXXXX)"
python3 -m laddy --data "$state"
```

Open **http://127.0.0.1:8877** op dezelfde computer. De server toont de locatie van het wachtwoordbestand. De gebruikersnaam is `laddy`. Laat Laddy draaien en lees het gegenereerde wachtwoord in een aparte terminal. Plak het niet in een opdrachtregel of in gedeelde logbestanden.

## 3. Maak en test de route

Kies zo nodig **Nederlands** bij **Settings → Language** (**Instellingen → Taal**). Open **Routes → Route toevoegen** en vul in:

| Veld | Waarde |
| --- | --- |
| Domeinnaam | `demo.localhost` |
| Pad | `/` |
| Poort van de dienst | `8090` |
| Verbinding met de dienst | `HTTP` |
| Bereik | Lokaal |
| Tailscale-poort | Laat leeg |
| HTTPS bij de ingang | Standaard voor gekozen bereik |

Kies **Controleer route**, bekijk de wijzigingen en kies **Wijziging toepassen**. Het onderstaande verzoek gaat via Laddy's Caddy, niet rechtstreeks naar de testdienst. Met `--resolve` geldt de naamomzetting alleen voor dit ene commando. Je hoeft geen DNS of hosts-bestand te wijzigen.

```sh
curl --fail --resolve demo.localhost:8780:127.0.0.1 http://demo.localhost:8780/
```

Verwacht antwoord: `Hello from the demo backend.`

## 4. Probeer lokaal HTTPS en zet de route terug

Bewerk dezelfde route. Laat **Bereik** op **Lokaal** staan en kies bij **HTTPS bij de ingang** de optie **HTTPS via lokale Caddy-CA**. Bekijk het voorstel en pas de wijziging toe. Gebruik een terminal waarin `state` naar de eerder gemaakte demomap verwijst. Controleer HTTPS met het **publieke CA-certificaat**:

```sh
curl --fail \
  --cacert "$state/caddy-data/caddy/pki/authorities/local/root.crt" \
  --resolve demo.localhost:8781:127.0.0.1 https://demo.localhost:8781/
```

Gebruik geen `curl -k` en voeg een tijdelijke demo-CA niet toe aan de vertrouwde certificaten van je computer. Open daarna **Overzicht → Terugzetten controleren**. Bekijk en herstel de vorige HTTP-revisie en herhaal het HTTP-verzoek uit stap 3.

Stop beide testprocessen met **Ctrl+C**. Bewaar de tijdelijke mappen alleen als je ze nog wilt bekijken. Ze staan los van een bestaande Laddy-installatie. De demo vereist geen Tailscale, DNS-provider of firewallwijziging.

[Terug naar het project](../README.nl.md) · [Installatie en beheer](operations.nl.md)
