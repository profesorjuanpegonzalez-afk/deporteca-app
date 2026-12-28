!!! info "Translation"
    This page is a translation of the [Spanish version](../funcionalidades/), which is the source of truth. If they differ, the Spanish version is correct.

# What Deporteca can do

Everything the site supports today, without technical detail. Use it to see what exists, what doesn't, and where each thing is.

- [Who uses it](#who-uses-it)
- [Visitors](#visitors)
- [Venue managers](#venue-managers)
- [Deporteca staff](#deporteca-staff)
- [What it does by itself](#what-it-does-by-itself)
- [Emails it sends](#emails-it-sends)
- [Security and personal data](#security-and-personal-data)
- [What it doesn't do yet](#not-yet)

## Who uses it

| Who | What for | How they get in |
|---|---|---|
| **Visitor** | Finding somewhere to do sport | No account |
| **Manager** (*gestor*) | Looking after the page of their club, gym, pool or other venue | Email and password, in «Mi espacio» |
| **Staff** | Approving venues, marking fees, publishing articles | Username, password and a code from their phone, in the admin (`/admin/`) |

The site's texts are in Spanish only.

## Visitors

### Searching

- Start from the home page with the type of venue, the sport or the area. Fill in just one, or none to see them all.
- Type a name, a sport or an address. Accents don't matter.
- See the results as a **list** or on a **map**, and switch between them without losing the filters.
- Search **near** your own location or an address. Each venue shows how far away it is, in a straight line, and you can set a maximum of 1 to 100 km.
- If nothing is found, the site lists the filters in use so you can remove them one by one, or suggests a larger distance.

**Filters:** sport, autonomous community, province, type of venue, type of service, sex, age, competition, facility services, accessible venues only, with or without events, and type of event. The facility services filter only appears when the catalogue has some.

**Types of venue:** gym, pool, sports centre, club or association, and other.

**Order:** verified venues first. Then the nearest if there is a location; those with the text in their name if something was typed; otherwise alphabetical.

### Looking at a venue

Each venue has its own page, which can be shared with a link. It shows:

- The logo, the description, the type of venue and whether it is accessible.
- The address, a map and **Cómo llegar** (directions), which opens the route in Google Maps.
- The phone number, email and website, if it is verified, and its social media (Instagram and X).
- The sports it offers, with the age, sex, competition and type of service.
- Its events and facility services, if there are any.

**Verificado** (verified, green border) means that Deporteca has approved the venue and its fee is up to date. It isn't a rating.

### Other pages

| Page | What it has |
|---|---|
| **Ranking** (`/ranking`) | The most viewed venues, and the most searched sports and types of venue. It can be filtered by province, sport, type of venue, type of service, audience and period |
| **Artículos** (`/articulos`) | Deporteca's own articles and links to other sites, with the name of the source. They can be searched and filtered by category, tag and origin |
| **Contacto** (`/contacto`) | A form for writing to the Deporteca team |
| **Cómo funciona** (`/como-funciona`) | How to search, what «Verificado» means and how to contact a venue |
| **Textos legales** (`/aviso-legal`, `/privacidad`, `/cookies`, `/terminos`) | Legal notice, privacy, cookies and terms of use. Linked from the footer of every page |

### On a phone

- The site adapts to phones, tablets and computers.
- It can be **installed as an app** from the browser. Offline, it opens and says that searching needs a connection.

## Venue managers

### Registering a venue

Under **Registrar entidad**, in three steps:

1. **The account:** email and password. It is confirmed with a code sent by email.
2. **The venue:** name, type, CIF / NIF (tax ID), sports and other details.
3. **The address:** searched for and picked from a list, to place it on the map.

The venue stays **under review** until staff approve it. Its page can already be completed in the meantime. One account can manage several venues.

### «Mi espacio»

- See the status of each venue and whether it is on the site yet.
- Follow the **Completa tu ficha** checklist, which says what is missing and leads to each field.
- Change the description, phone number, email, website, Instagram, X, whether it is accessible and the facility services.
- Upload, change or remove the logo (PNG, JPG, WebP or GIF, up to 2 MB).
- Add, pause, activate and delete **sports offers**.
- See how the page looks before it is published.

Changes are published at once, with no further review. **Only staff can change the name, CIF / NIF, type of venue and address.**

### Help and password

- The first time, a short walkthrough shows the parts of «Mi espacio». The **Ayuda** button repeats it.
- The `/ayuda` page answers the most common questions and shows how to register a venue, with a short video and with pictures.
- Anyone who forgets their password, or wants to change it, asks for a code by email.

## Deporteca staff

The [staff manual](manual-administracion.md) explains each task step by step, with pictures. This is what can be done:

- See **what needs doing today**: venues to approve, fees that are ending, documentation to review and recent messages.
- [Approve](manual-administracion.md#approving-a-venue), reject or take venues off the site. Each venue's page says what is missing and what the next step is.
- [Mark and renew fees](manual-administracion.md#marking-and-renewing-fees), with the date they end.
- Review venues with the same name or CIF as another one.
- [Load many venues at once](manual-administracion.md#loading-many-venues-at-once) from a spreadsheet, seeing first what will happen to each row.
- Create venues by hand, change any detail and choose who manages them.
- Add **events** to a venue, with their dates and price. Once they are over, they disappear from the site.
- Write articles or link to ones on other sites, sort them with a category and tags, and publish them or leave them as drafts.
- Read contact messages. They are answered by email, not from here.
- Change the lists of sports, ages, provinces, services and so on.
- Look up searches, visits and clicks, and who saved each change in the admin.

## What it does by itself

- **Shows or hides each venue.** To be on the site it must be approved, have its CIF / NIF filled in, have its fee up to date and have no documentation pending. When the fee ends, it disappears.
- **Detects duplicates.** If a venue has the same name or CIF as another, it is hidden until staff review it.
- **Finds the coordinates** of an address, to place it on the map.
- **Counts** searches, visits and clicks for the ranking. Visits by staff, and by managers to their own venue, don't count.

Hiding venues without an up-to-date fee is a [decision that can be changed](traspaso.md#decisions-taken-by-default) without any programming.

## Emails it sends

| To | When |
|---|---|
| **Manager** | To confirm their email address (a code lasting 15 minutes) |
| **Manager** | To change the password (a code lasting 3 minutes), and another once it has changed |
| **Manager** | The first time their venue appears on the site |
| **Staff** | When someone registers a venue or writes from the contact page |

Sending them needs an [email account to be set up](produccion.md#email) and, for the staff ones, a decision on who receives them.

## Security and personal data

- Staff always sign in with a second code, from their phone. It can't be turned off.
- After several failed attempts, there is a wait before signing in again. Public forms have a limit too.
- Each manager can only see and change their own venues.
- Searches and visits are counted without storing who makes them.
- There are no advertising or analytics cookies.
- There are scripts to make and restore [backups](produccion.md#backups). The daily backup still has to be scheduled once there is a server.

The full list of stored data is in [Handover](traspaso.md#information-for-the-legal-texts).

<a id="not-yet"></a>

## What it doesn't do yet

- **Take payments.** The fee is paid elsewhere and marked by hand.
- **Bookings or sign-ups.** Visitors contact the venue directly.
- **Ratings or reviews** of venues.
- **Visitor accounts**, favourites or saved searches. A search can't be shared with a link either.
- **Claiming a venue that already exists** from the site. The person writes from the contact page and staff change the manager.
- **Events created by managers.** Only staff add them.
- **A separate field for opening hours.** They go in the description.
- **Emailing managers when the fee is ending**, or when a venue is rejected.
- **Formatted articles** (bold, images inside the text), scheduled publishing or a preview.
- **Being in the app stores.** It is installed from the browser.

What is left before the pilot opens is in [Handover](traspaso.md). Known faults are in [Known issues](problemas-conocidos.md).
