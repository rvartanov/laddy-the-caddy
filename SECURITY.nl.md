# Beveiliging

[English](SECURITY.md) · **Nederlands**

## Ondersteunde versies

Gebruik de meest recente gepubliceerde versie uit de 0.1-reeks zolang er geen nieuwere uitgave is. Gebruik de ontwikkelbranch niet voor installaties.

## Meld een probleem privé

Gebruik in de repository **Security → Report a vulnerability** als die optie beschikbaar is. Anders kun je via de openbare [MegaVibe-site](https://megavibe.nl/) om een privékanaal vragen voordat je details deelt. Open geen publiek issue met gevoelig bewijsmateriaal.

Vermeld de Laddy-versie, het besturingssysteem, waar relevant de versies van Caddy en Tailscale, het verwachte en waargenomen gedrag en een minimaal synthetisch voorbeeld. Verwijder geheimen en vervang infrastructuurgegevens door voorbeelden. Stuur nooit beheerwachtwoorden, API-sleutels, cookies, ongeredigeerde logbestanden, apparaat- of operatorgegevens van Tailscale, je werkelijke gegevensmap of privésleutels van certificaten.

## Veilige installatie

- Laat de beheerinterface alleen op loopback luisteren. Gebruik voor beheer op afstand een bevoegde SSH-tunnel of een aparte, expliciet ingestelde privé-ingang via Tailscale Serve. De interface vereist een gegenereerd beheerwachtwoord, controleert de herkomst en CSRF, gebruikt eenmalige voorstellen die verlopen en bewaart de gegevens privé. Publiceer de beheerpoort niet via Funnel, publieke DNS of een algemene reverse proxy.
- Gebruik een account zonder rootrechten, vertrouwde programma's en alleen de noodzakelijke Tailscale-rechten. De Caddy-beheersocket is geen netwerkpoort. Houd de gegevensmap uitsluitend toegankelijk voor de eigenaar.
- Publiceer alleen diensten die je mag aanbieden. Het Tailscale-beleid en de aanmelding op de doeldienst blijven van belang. Een publiek HTTPS-certificaat helpt een client de identiteit van de server te controleren en maakt de dienst niet privé.
- Wees terughoudend met publieke ACME: certificaten kunnen hostnamen zichtbaar maken in openbare Certificate Transparency-logboeken. Vraag geen publieke certificaten voor gevoelige interne namen aan.
- Een lokale CA is een vertrouwensanker, geen gedeeld bezit. Verspreid alleen het publieke rootcertificaat onder clients die het nodig hebben. Houd de ondertekeningssleutel privé.
- Maak vóór wijzigingen een privéback-up. Volg [Terugzetten en herstellen](docs/operations.nl.md#terugzetten-en-herstellen) als je herstel niet kunt bevestigen. Wis het logboek van de onderbroken wijziging niet en configureer bestaande Tailscale-routes niet opnieuw op goed geluk.

Meld gewone fouten met een synthetische configuratie via de issuetracker. Raadpleeg de [beheerdershandleiding](docs/operations.nl.md) voor de installatie.
