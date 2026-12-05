"""Public UI copy in both locales. A row is key | Nederlands | English."""

COPY = """
signin|Inloggen|Sign in
signin_title|Inloggen bij Laddy|Sign in to Laddy
signin_help|Gebruik je gebruikersnaam en wachtwoord voor Laddy-beheer.|Use your Laddy management username and password.
username|Gebruikersnaam|Username
password|Wachtwoord|Password
signin_failed|Controleer je gebruikersnaam en wachtwoord en probeer het opnieuw.|Check your username and password and try again.
signin_expired|Je inlogformulier is verlopen. Log opnieuw in.|Your sign-in form has expired. Please sign in again.
signin_limited|Te veel inlogpogingen. Probeer het over een minuut opnieuw.|Too many sign-in attempts. Try again in a minute.
signout|Uitloggen|Sign out
overview|Overzicht|Overview
routes|Routes|Routes
domains|Domeinen|Domains
discovery|Ontdekken|Discovery
certificates|Certificaten|Certificates
settings|Instellingen|Settings
configuration|Configuratie|Configuration
verification|Controle|Inspection
navigation|Hoofdnavigatie|Main navigation
skip|Naar inhoud|Skip to content
appearance|Uiterlijk|Appearance
language|Taal|Language
save_language|Taal opslaan|Save language
appearance_help|Kies de taal van de interface. Het kleurthema volgt je systeem.|Choose the interface language. The theme follows your system.
unknown|Onbekend|Unknown
status_unknown|Status onbekend|Status unknown
local|Lokaal|Local
local_help|Alleen op deze machine bereikbaar. Gebruik HTTP of een certificaat van de lokale Caddy-CA.|Reachable only on this machine. Use HTTP or a certificate from the local Caddy CA.
tailnet|Tailnet|Tailnet
tailnet_help|Privé via Tailscale, voor toegestane apparaten en gebruikers. Tailscale beheert HTTPS voor de eigen .ts.net-hostnaam.|Private via Tailscale, for authorised devices and users. Tailscale manages HTTPS for the node’s own .ts.net hostname.
funnel|Funnel|Funnel
funnel_help|Publiek via internet, met HTTPS via de eigen .ts.net-hostnaam. Iedereen met het adres kan de dienst bereiken, tenzij de dienst zelf toegang beperkt.|Public on the internet, with HTTPS for the node’s own .ts.net hostname. Anyone with the address can reach the service unless the service itself restricts access.
public|Publiek via Caddy|Public via Caddy
public_help|Je eigen domein met automatisch HTTPS door Caddy. Dit werkt alleen als publieke toegang is ingeschakeld, publieke DNS klopt en de vereiste poorten bereikbaar zijn.|Use your own domain with automatic HTTPS from Caddy. Public access must be enabled, public DNS correct, and the required ports reachable.
edit_route|Route wijzigen|Edit route
new_route|Nieuwe route|New route
hostname|Domeinnaam|Domain name
hostname_help|De hostnaam van de route. Gebruik voor Tailnet en Funnel de eigen .ts.net-hostnaam van deze machine.|The route hostname. For Tailnet and Funnel, use this machine’s own .ts.net hostname.
manage_other_domains|Andere domeinen beheren|Manage other domains
path|Pad|Path
path_help|Gebruik / voor de hele host of bijvoorbeeld /app voor een deel.|Use / for the entire host, or a path such as /app for one part.
service_port|Poort van de dienst|Service port
service_port_help|De poort waarop de app zelf al luistert.|The port where the app is already listening.
detected_services|Bekijk gedetecteerde diensten.|See detected services.
transport|Verbinding met de dienst|Upstream protocol
transport_help|Het protocol van de app zelf, niet het HTTPS-certificaat bij de ingang.|The app’s own protocol, not the HTTPS certificate presented to visitors.
access|Bereik|Access
access_help|Wie deze route kan openen. De opties staan hieronder.|Who can open this route. See the options below.
tailscale_port|Tailscale-poort|Tailscale port
tailscale_port_help|Vul alleen in voor Tailnet of Funnel. Voor Funnel: 8443 of 10000. Poort 443 blijft onaangeroerd.|Only for Tailnet or Funnel. For Funnel: 8443 or 10000. Port 443 is left untouched.
client_https|HTTPS bij de ingang|Client-facing HTTPS
access_default|Standaard voor gekozen bereik|Default for selected access
local_ca|HTTPS via lokale Caddy-CA|HTTPS via local Caddy CA
tailscale_tls|HTTPS via Tailscale|HTTPS via Tailscale
auto_tls|Automatisch HTTPS via Caddy|Automatic HTTPS via Caddy
http_ingress|Ingang via HTTP|HTTP ingress
client_https_help|Standaard: lokaal HTTP, bij Tailnet/Funnel HTTPS door Tailscale en bij Publiek via Caddy automatisch HTTPS. Kies de lokale Caddy-CA alleen voor lokaal; clients moeten die CA eerst vertrouwen.|Defaults: local HTTP, Tailscale-managed HTTPS for Tailnet/Funnel, and automatic HTTPS for Public via Caddy. Choose the local Caddy CA only for Local access; clients must first trust this CA.
check_route|Controleer route|Review route
routes_intro|Stuur verkeer van een domein en pad naar een lokale dienst. Controleer altijd de gevolgen voordat je een wijziging toepast.|Direct traffic from a domain and path to a local service. Always review the effect before applying a change.
add_route|Route toevoegen|Add route
setup_route|Nieuwe route instellen|Set up a route
no_routes|Er zijn nog geen routes in Laddy.|There are no routes in Laddy yet.
managed_routes|Ingerichte routes|Configured routes
review_deletion|Verwijdering controleren|Review deletion
edit_remove|Wijzigen of verwijderen|Edit or remove
existing_domain_title|Koppel een domein dat je beheert|Connect a domain you manage
existing_domain_help|Dit voegt het domein toe aan Laddy. Wijzig daarna zo nodig de DNS bij je eigen provider. Laddy wijzigt geen DNS voor je.|This adds the domain to Laddy. If needed, update DNS with your own provider. Laddy does not change DNS for you.
new_domain_title|Bereid een nieuwe registratie voor|Plan a new registration
new_domain_help|Dit zet de gewenste domeinnaam op je lijst. Je controleert beschikbaarheid en prijs en registreert zelf bij een registrar. Laddy doet geen aankoop.|This puts the domain name on your list. Check availability and price, then register it with a registrar. Laddy makes no purchase.
check_domain|Controleer domein|Review domain
domains_intro|Houd bij welke namen je beheert of wilt registreren. Een domein zet nog geen route live.|Track the names you manage or want to register. Adding a domain does not activate a route.
existing_domain|Bestaand domein|Existing domain
new_domain|Nieuw domein|New domain
no_domains|Je hebt nog geen domeinen toegevoegd.|You haven’t added a domain yet.
saved_domains|Opgeslagen domeinen|Saved domains
domain_linked|Gekoppeld in Laddy|Linked in Laddy
domain_needed|Registratie bij een registrar nodig|Registration with a registrar required
domain_planned|Registratie gepland|Registration planned
pending|In afwachting|Pending
unverified|Niet geverifieerd|Unverified
registrar_check|Controleer beschikbaarheid en actuele kosten bij een registrar.|Check availability and current prices with a registrar.
transip_check|Open de domeinchecker van TransIP|Open TransIP’s domain checker
registrar_finish|Rond de registratie daar zelf af.|Complete registration with your registrar.
dns_add|Voeg zo nodig DNS toe bij je eigen provider; Laddy verandert geen DNS.|If needed, add DNS records with your provider. Laddy does not change DNS.
existing|Bestaand|Existing
registration_plan|Registratieplan|Registration plan
remove_domain|Verwijderen uit Laddy|Remove from Laddy
source_ok|Uitgelezen|Read successfully
available|Beschikbaar|Available
active|Actief|Active
installed|Geïnstalleerd|Installed
not_installed|Niet geïnstalleerd|Not installed
unavailable|Niet beschikbaar|Unavailable
unsupported|Niet ondersteund|Not supported
permission_denied|Geen toegang|Access denied
source_failed|Kon niet uitlezen|Could not read source
timeout|Duurde te lang|Timed out
inactive|Niet actief|Inactive
disabled|Uitgeschakeld|Disabled
empty|Geen vermeldingen|No entries
unconfigured|Niet ingericht|Not configured
configured|Ingericht|Configured
activating|Wordt gestart|Starting
inaccessible|Kan bron niet uitlezen|Source cannot be read
not_logged_in|Niet aangemeld|Not signed in
needs_auth|Apparaat wacht op autorisatie|Device awaiting authorisation
nothing_from_source|Geen items uit de bron.|No items from the source.
advertised|Aangekondigd|Advertised
not_advertised|Niet aangekondigd|Not advertised
advertisement_unknown|Aankondiging onbekend|Advertisement status unknown
protocol|Protocol|Protocol
port|Poort|Port
target|Doel|Target
endpoints|Tailscale-eindpunten|Tailscale endpoints
discovery_intro|Welke proxies, lokale poorten en Tailscale-ingangen kan Laddy nu uitlezen? Dit overzicht wijzigt niets en voegt niets automatisch toe.|See which proxies, local ports and Tailscale entry points Laddy can read. This view makes no changes and does not add routes automatically.
undetermined|Niet vastgesteld|Not determined
present|Aanwezig|Present
proxy_software|Proxysoftware|Proxy software
tool|Tool|Tool
status|Status|Status
version|Versie|Version
no_tool_data|Geen toolinformatie ontvangen.|No tool information received.
source_unknown|Bronstatus onbekend|Source status unknown
listener_help|Gebruik voor een route de poort van een luisterende TCP-dienst. Controleer zelf of je die dienst wilt openstellen.|Use the port of a listening TCP service for a route. Check that the service is suitable for the access you are granting.
listens_on|Luistert op|Listening on
process|Proces|Process
listeners|Luisterende poorten|Listening ports
no_listeners|Geen poorten uit de bron. Dit sluit niet uit dat er diensten draaien.|No ports reported by the source. Services may still be running.
serve_private|Serve · Privé binnen Tailnet|Serve · Private within Tailnet
funnel_public|Funnel · Publiek|Funnel · Public
certificates_intro|Zie welk onderdeel HTTPS regelt en of Caddy al een certificaat heeft geladen.|See what manages HTTPS and whether Caddy has loaded a certificate.
domain|Domein|Domain
issuer|Beheer|Managed by
expires|Geldig tot|Valid until
https_certificates|HTTPS-certificaten|HTTPS certificates
no_https|Er zijn nog geen HTTPS-routes ingesteld.|There are no HTTPS routes configured yet.
what_to_know|Goed om te weten|What to know
cert_help|Lokale certificaten komen van de eigen Caddy-CA. Direct publieke routes gebruiken ACME; controleer DNS en poorten als het certificaat uitblijft. Voor Serve en Funnel regelt Tailscale het certificaat. Laddy vraagt geen Tailscale-sleutel of certificaat op.|Local certificates come from Caddy’s own CA. Direct public routes use ACME; check DNS and ports if the certificate is missing. Tailscale manages certificates for Serve and Funnel. Laddy does not retrieve Tailscale keys or certificates.
issuer_local|Caddy · lokale CA|Caddy · local CA
cert_paused|Beheer gepauzeerd|Management paused
cert_missing|Nog niet in Caddy-opslag|Not yet in Caddy storage
cert_tailscale|Door Tailscale beheerd; vervaldatum niet uitgelezen|Managed by Tailscale; expiration not checked
cert_no_openssl|Installeer openssl om de vervaldatum te zien|Install OpenSSL to see expiration
cert_expired|Verlopen|Expired
cert_soon|Verloopt binnen 30 dagen|Expires within 30 days
cert_valid|Geldig in Caddy-opslag|Valid in Caddy storage
overview_intro|Beheer routes naar je diensten. Laddy wijzigt niets totdat je een gecontroleerd voorstel toepast.|Manage routes to your services. Laddy makes no changes until you apply a reviewed proposal.
routes_blurb|{count} beheerde routes. Bekijk het domein, pad en bereik.|Managed routes: {count}. See the domain, path and access.
manage_routes|Routes beheren|Manage routes
domains_blurb|{count} domeinen in Laddy. Koppel een eigen domein of bereid registratie voor.|Domains in Laddy: {count}. Link a domain you manage or plan a registration.
manage_domains|Domeinen beheren|Manage domains
discovery_blurb|{count} luisterende poorten gevonden. Bekijk lokale diensten en Tailscale.|Listening ports found: {count}. Inspect local services and Tailscale.
view_services|Diensten bekijken|View services
certificates_blurb|Controleer wie HTTPS regelt en wanneer je Caddy-certificaat verloopt.|See what manages HTTPS and when your Caddy certificate expires.
view_https|HTTPS bekijken|View HTTPS
public_routes|Publieke routes|Public routes
public_routes_help|Deze routes staan ingesteld voor toegang via internet.|These routes are configured for access over the internet.
revision|Actieve revisie|Active revision
local_http|Lokale HTTP-ingang|Local HTTP ingress
management_paused|Beheer is gepauzeerd. Hervat beheer lokaal voordat je wijzigingen aanbrengt.|Management is paused. Resume it locally before changing the configuration.
rollback_help|Bekijk eerst wat terugzetten verandert. De eerdere revisie wordt pas teruggezet nadat je het voorstel toepast.|Review what rollback would change. The earlier revision is restored only once you apply the proposal.
check_rollback|Terugzetten controleren|Review rollback
no_rollback|Nog geen eerdere revisie om terug te zetten.|No earlier revision to roll back to.
rollback|Revisie en rollback|Revision and rollback
review_title|Wijziging controleren|Review change
review_intro|Controleer het voorstel en het bereik. Deze stap past de productieconfiguratie nog niet aan.|Check the proposal and who it affects. This step does not apply the configuration.
review_changes|Wat verandert|What changes
review_notes|Waar je op moet letten|What to check
config_diff|Configuratieverschil|Configuration diff
show_diff|Bekijk het verschil|Show the diff
back_no_change|Terug zonder wijzigingen|Go back without changes
confirm_public|Ik bevestig dat deze wijziging een dienst publiek bereikbaar kan maken.|I confirm this change can make a service publicly accessible.
apply|Toepassen|Apply
apply_change|Wijziging toepassen|Apply change
cancel|Annuleren|Cancel
""".strip()

CATALOGS = {"nl": {}, "en": {}}
for row in COPY.splitlines():
    key, nl, en = row.split("|", 2)
    if key in CATALOGS["nl"] or not (nl and en):
        raise ValueError(f"Invalid translation: {key}")
    CATALOGS["nl"][key] = nl
    CATALOGS["en"][key] = en


def text(lang, key, **params):
    return CATALOGS[lang][key].format(**params)
