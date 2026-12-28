!!! info "Translation"
    This page is a translation of the [Spanish version](../traspaso/), which is the source of truth. If they differ, the Spanish version is correct.

# Handover: decisions and pending tasks

What is left to decide and do before opening the pilot, and where each thing is changed. The technical side of phases 2, 3 and 4 is done; what remains needs accounts, content or a decision from the owner.

When a task is closed or a decision made, update this page in the same change.

## Decisions taken by default

A behaviour was chosen in each case so work could go on. All of them can be changed.

| Decision | How it works now | How to change it | What changes for people |
|---|---|---|---|
| **Does a venue that doesn't pay appear on the map?** | No: only approved venues with a CIF (tax ID) and an up-to-date fee appear | Set `DEPORTECA_MOSTRAR_NO_VERIFICADOS=true` and recreate the API | Every approved venue appears. Those that don't pay come last, with a basic profile without phone, email or website. See [Active and verified](ciclo-de-vida-entidad.md#active-and-verified) |
| **End of the fee** | Ticked by hand in the admin. The «Cuota pagada hasta» date is optional; empty = no expiry | In the admin, on the venue's page | After that date the venue is no longer verified and, with the setting above, no longer appears |
| **Managers' changes** | Published immediately. Only staff change the name, CIF, type and location | New issue (review first) | With a review, changes would take longer to show |
| **Repeated name or CIF** | The venue stays hidden until staff see the documents and tick «Documentación revisada» (documentation reviewed) | In the admin, on each venue's page. See [the rules](ciclo-de-vida-entidad.md#automatic-rules-when-saving-a-lugar) | Once ticked, the duplicate no longer hides the venue |
| **Notice to the manager** | A single email, the first time their venue appears on the site | New issue | Other changes, such as the end of the fee, could be notified too |
| **«Género» in the ranking** | The audience of the venue's offers (male, female, mixed), never data about the person searching | New issue | — |
| **«Femenino» or «Masculino» filter** | Exact match: «Mixto» offers are not included | New issue | Including them would show more results |
| **Ranking order** | Most profile visits and, when tied, most clicks. Last 30 days, no minimum number of visits | New issue (`RankingView` in `lugares/views.py`) | At the beginning, a venue with a single visit may appear |
| **Order when searching by distance** | Verified venues first and, within each group, the nearest | New issue | Only noticeable if venues that don't pay appear |
| **Address provider** | Public Nominatim: free, no key, with usage limits | `DEPORTECA_GEOCODER_*` variables. See [the options](produccion.md#address-search-geocoding) | Nothing visible: more room for use |
| **Opening hours** | No field of their own: they go in the venue's description | New issue | With a field, they could be shown separately or filtered |
| **How long emailed codes last** | 15 minutes to confirm the email address and 3 to change the password | New issue (`ACCOUNT_*_BY_CODE_TIMEOUT` in `settings.py`, and the texts that state the minutes) | With more time, fewer people would have to ask for another code |
| **Second factor in the admin** | Mandatory for all staff | No switch, on purpose | — |

!!! note "Variables in production"
    `DEPORTECA_MOSTRAR_NO_VERIFICADOS`, `DEPORTECA_GEOCODER_*` and the email variables go in `.env.demo`: they are commented out in `.env.demo.example`. Then recreate the API with the same command used to [update the published version](#running-the-application).

## Pending tasks, in order

### 1. Accounts and security

1. **Change the passwords that were published** ([#2](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/2)). Those of the Django users (`python manage.py changepassword <user>`) and of any other place where the same ones were used.
2. **Clone the repository again** ([#3](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/3)). Steps in [Moving over from the previous version](puesta-en-marcha.md#moving-over-from-the-previous-version). Don't push anything from the old folder.
3. **Google key** ([#4](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/4)). The app only uses it to autocomplete the address in «Cerca de», and works without it; the production version doesn't include it. In Google Cloud Console → *APIs & Services* → *Credentials*:
    - Simplest: **delete the key**.
    - To keep using one: create a new key, delete the old one, and restrict the new one by domain (*HTTP referrers*) and to the map APIs the autocomplete uses (Maps JavaScript, Places and Geocoding). Firebase is no longer needed.
4. **Close the Firebase project** ([#5](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/5)). The app no longer uses it. First check whether there is data worth keeping in Firestore or Storage; then, in the Firebase console, *Project settings* → *Delete project*. Make sure beforehand that no other application uses that project: it is deleted entirely, in Google Cloud too.
5. **Optional:** ask GitHub Support to remove the old commit ([#8](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/8)).

### 2. GitHub settings

Only the repository administrator can change these, in *Settings*:

1. **Publish the documentation** ([#6](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/6)): *Pages* → **Source: GitHub Actions**. Then the **Actions** tab → *Publicar documentación* → *Run workflow* on `main`. Once the [two addresses](documentacion.md#publishing-to-github-pages) open, close #6 and [#22](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/22).
2. **Dependency security alerts** ([#81](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/81)): in the *Code security* section, check that **Dependabot alerts** is on.
3. **Required checks** ([#20](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/20)): in *Branches* (or *Rules*), require the four jobs for `main`: «Backend (Django)», «Frontend (React)», «Copias de seguridad» and «Documentación (ES y EN)». A failing PR then can't be merged.

### 3. Server, domain and email

1. **Choose the hosting.** A server with Docker is enough. The steps are in [Production and demo](produccion.md#getting-it-running).
2. **Domain** ([#50](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/50)): in the domain provider's panel, point the DNS to the server or the tunnel. The name goes in `DEMO_DOMINIO`. Only if the Google key is kept, add the domain to its restrictions.
3. **Email** ([#51](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/51)): this needs an SMTP account, the SPF, DKIM and DMARC records in the DNS, and a decision on who receives the notices (`ENTITY_REQUEST_NOTIFICATION_EMAILS`). **Without real email, managers can't finish signing up.** Steps and test in [Email](produccion.md#email).
4. **Address provider**: choose an option from [the table](produccion.md#address-search-geocoding).
5. **Automatic backups** ([#52](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/52)): schedule the [daily backup](produccion.md#automatic-backup), send it encrypted somewhere else, keep `.env.demo` separately and rehearse a restore.
6. **Admin accounts**: one per person, each with its [second factor](produccion.md#two-factor-authentication-2fa) enabled right after creating it. Anyone who also manages a venue needs another account, with another email address.

### 4. Content

1. **Legal texts** ([#63](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/63)): legal notice, privacy and cookies. The pages exist, linked from the footer. What is left is to set the [owner's details](produccion.md#with-real-venues-without-the-demo) on the server and the owner's approval of the texts. [Information for the legal texts](#information-for-the-legal-texts) lists what the app stores.
2. **Real venues** ([#64](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/64)): 20–30, preferably in one or two provinces. They are added with «Registrar entidad», in the admin one by one, or [all at once from a spreadsheet](manual-administracion.md#loading-many-venues-at-once). With the current settings, each one needs approval, a CIF and the fee ticked to appear on the map; each venue's page in the admin says what is missing and has the button to approve it.
3. **Articles** ([#65](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/65)): 3 to 5, own or links. They are written in the admin, under *Contenido de la web → Artículos*; they start as drafts and show once [published](modelo-de-datos.md#articulo-article).
4. **A larger logo, if there is one** ([#54](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/54)): the installed app's icon comes from a 344×285 pixel logo, enlarged. The original at 1024×1024 or more (or as SVG) would look sharper.

### 5. Pilot

1. **General testing** ([#66](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/66)): on a phone and on a computer. Search and filters, map and «Cómo llegar», venue page, sign-up with an account, «Mi espacio», contact, articles and ranking. In the admin, approve a venue by following the [manual](manual-administracion.md#approving-a-venue). Read the `/como-funciona` (how it works) and `/ayuda` (help) pages too: if something isn't clear, that's also a bug. Each bug goes in an issue with the `bug` label. The mobile design was checked in a simulated browser, so it's worth trying on real phones, especially an iPhone. [Installing the app](produccion.md#checking-it-works) on an Android phone and an iPhone is also still to be tried; if it works, close [#54](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/54).
2. **Test users** ([#67](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/issues/67)): a list of athletes and organisations, a way to collect their feedback and an invitation message.

## Information for the legal texts

This describes what the app does, for whoever writes the texts. If anything here changes, change `deporteca_frontend/src/pages/Legal.jsx` too. It is not legal advice.

**What is stored:**

| Data | When | Whose |
|---|---|---|
| Name, email, subject and message | Contact page | The person writing |
| Email and password (hashed, can't be read) | When creating an account | Managers and staff |
| Contact person, email, phone, CIF, address and social media | Venue sign-up | Manager and organisation. A verified venue's phone, email and website are published |
| Filters and text of each search, number of results and date | Every search | Nobody's: no user, IP or browser is stored. The text is free, so it could contain whatever someone types |
| **Count of visits and clicks** per venue and day | When a venue page is opened or a contact clicked | Nobody's: only venue, type, day and total. The privacy text mentions it |

The email address of a manager's account is used to send them access codes, to tell them if their password changes, and to tell them, once, that their venue is now on the site.

The server also uses the IP to limit the number of requests, and it may appear in its technical logs.

**Own cookies:** `csrftoken` (form security; created when the site is opened) and `sessionid` (keeps the session; when creating an account or signing in). There are no advertising or analytics cookies of our own. The browser also stores a copy of the website's files (program, styles and logo) so it opens without a connection; it includes no personal or venue data.

**Browser storage** (`localStorage`): a single key, `deporteca-recorrido-visto`. It's created the first time a manager sees the «Mi espacio» walkthrough, so that it isn't shown again. Its value is always `1`, with no personal data, and it isn't sent to the server.

**External services the browser contacts** (they see the visitor's IP): OpenStreetMap maps and, only if the key is configured, Google Places. The site itself serves the typefaces and map icons. Addresses that are searched are sent, from the server, to the address provider. When the hosting, tunnel and email provider are chosen, add them to this list.

## Running the application

| To… | See |
|---|---|
| Start it on a computer | [Getting started](puesta-en-marcha.md#quick-start-with-docker-recommended) |
| Publish it on a server | [Production and demo](produccion.md#getting-it-running) |
| Make a backup | [Backups](produccion.md#backups) |
| Recover a backup | [Restoring](produccion.md#restoring) |
| Do the daily work: approving venues, fees, articles, messages | [Staff manual](manual-administracion.md), with pictures. The admin's start page links to it too (in Spanish) |
| Recover access to the admin | [Two-factor authentication](produccion.md#two-factor-authentication-2fa) |

**Updating the published version**: make a backup first and then, on the server, from the repository folder:

```bash
git pull
docker compose -p deporteca-demo -f compose.demo.yaml --env-file .env.demo up -d --build
```

If you use the Cloudflare tunnel, add `--profile tunel` before `up`. Database changes are applied on startup. When it finishes, follow [Checking it works](produccion.md#checking-it-works).

## After the pilot

This is in the [Después del piloto](https://github.com/profesorjuanpegonzalez-afk/deporteca-app/milestone/13) milestone: featured events, claiming a profile and paying the fee, and reviews. Pending technical details are in [Known issues](problemas-conocidos.md).
