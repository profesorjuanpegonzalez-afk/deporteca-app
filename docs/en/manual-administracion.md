!!! info "Translation"
    This page is a translation of the [Spanish version](../manual-administracion/), which is the source of truth. If they differ, the Spanish version is correct.

# Staff manual

For whoever runs Deporteca day to day: approving venues, marking fees, publishing articles and helping managers. No computer knowledge needed.

Each section is one task. Go straight to the one you need:

- [Signing in for the first time](#signing-in-for-the-first-time)
- [Today's tasks](#todays-tasks)
- [Approving a venue](#approving-a-venue)
- [Rejecting a venue or taking it off the site](#rejecting-a-venue-or-taking-it-off-the-site)
- [Marking and renewing fees](#marking-and-renewing-fees)
- [Two venues with the same name or CIF](#two-venues-with-the-same-name-or-cif)
- [Changing a venue's details](#changing-a-venues-details)
- [Creating a venue by hand](#creating-a-venue-by-hand)
- [Loading many venues at once](#loading-many-venues-at-once)
- [Changing a venue's manager](#changing-a-venues-manager)
- [Articles: writing and publishing](#articles-writing-and-publishing)
- [Reading and answering messages](#reading-and-answering-messages)
- [When a manager calls](#when-a-manager-calls)
- [What is best left alone](#what-is-best-left-alone)

**Three words that come up a lot:**

- **Venue** («lugar»): a club, a gym, a pool or any other place where people do sport.
- **Manager** («gestor»): the person who looks after a venue's page. They sign in on the website, under «Mi espacio». They don't use the admin.
- **CIF / NIF:** the number the Spanish tax office uses to identify an organisation or a self-employed person.

The admin is in Spanish, so this page keeps the names of buttons and fields in Spanish, with a translation where it helps. The venues in the pictures are made up.

## Signing in for the first time

You need the admin's address (it ends in `/admin/`), your username and your password. Whoever runs the server gives them to you. Each person has their own account: don't share it.

Besides the password, you are asked for a code shown on your phone. That way, even if someone finds out your password, they can't get in.

1. Install an authenticator app on your phone, for example Google Authenticator, Aegis, 2FAS or Bitwarden.
2. Open the admin's address and type your username and password.
3. A square made of dots (a QR code) appears. Scan it with the app.
4. The app shows a 6-digit number. Type it on the page and press **Activar y entrar** (activate and sign in).
5. 10 backup codes appear. **Save them right then**, on paper or in a password manager: they aren't shown again. Each one lets you in once if you don't have your phone.
6. Press **Ya los he guardado: continuar** (I've saved them: continue).

From then on you only need your username, your password and the number shown in the app.

**If you can't get in:**

- **The number doesn't work.** It changes every 30 seconds: type the one showing now. If you take more than 10 minutes, start again.
- **You got it wrong several times.** After 5 failed attempts you have to wait 5 minutes. During that time not even the right password works.
- **You don't have your phone.** Type one of your backup codes instead of the number.
- **You have neither the phone nor the codes, or you forgot the password.** Ask whoever runs the server for help. The steps are in [Two-factor authentication](produccion.md#two-factor-authentication-2fa).

## Today's tasks

When you sign in you see **Qué hay que hacer hoy** (what needs doing today). Each card says how many things are pending and, when you press its title, opens the list.

![Start page with five cards: venues to approve, approved venues that aren't on the site, fees that have ended or are about to, documentation to review, and messages](images/manual/inicio.png)

| Card | What to do |
|---|---|
| **Lugares por aprobar** (venues to approve) | [Approving a venue](#approving-a-venue) |
| **Lugares aprobados que no salen en la web** (approved venues that aren't on the site) | Open each venue: the top of the page says what is missing |
| **Cuotas vencidas o a punto de terminar** (fees that have ended or are about to) | [Marking and renewing fees](#marking-and-renewing-fees) |
| **Documentación por revisar** (documentation to review) | [Two venues with the same name or CIF](#two-venues-with-the-same-name-or-cif) |
| **Solicitudes sin lugar creado** (requests without a venue) | Hardly ever appears. Open the list, tick the request, choose the action «Crear un lugar pendiente con cada solicitud seleccionada» and press **Ir**. Then approve the venue |
| **Mensajes en los últimos 7 días** (messages in the last 7 days) | [Reading and answering messages](#reading-and-answering-messages) |

Only cards with something pending appear. The full menu is below them. To return to the start from any page, press **Administración de Deporteca**, at the very top.

## Approving a venue

When someone registers their venue, it waits for approval and nobody sees it on the site yet.

1. On the start page, press the **Lugares por aprobar** card and then the venue's name.
2. Check the details: name, CIF / NIF, address and description. If you correct anything, press **Guardar y continuar editando** (save and continue editing), at the bottom of the page, before going on.
3. Go back to the top. The box says how the venue stands and what is missing.

    ![Box of a venue waiting for approval, with the buttons «Aprobar y marcar la cuota como pagada» and «Aprobar»](images/manual/lugar-por-aprobar.png)

4. Choose a button:
    - **Aprobar y marcar la cuota como pagada** (approve and mark the fee as paid), if the payment has arrived. This is the usual one.
    - **Aprobar** (approve), if they haven't paid yet. The venue won't be on the site until you mark the fee.
5. A page explains what is going to happen. If you are marking the fee, put the last day the payment covers in **Cuota pagada hasta** (fee paid until). Empty means it never ends.

    ![Page explaining what will happen when the venue is approved, with the «Cuota pagada hasta» field and the buttons to approve or go back](images/manual/aprobar-confirmar.png)

6. Press the button to confirm, or **Volver sin cambiar nada** (go back without changing anything).

If everything is complete, the venue goes on the site at once. The first time that happens, its manager gets an email.

![Page of a venue that has just been approved, with the notices «ya sale en la web» and «Hemos avisado a su gestor»](images/manual/lugar-aprobado.png)

**If it still isn't on the site,** the box says why: the fee is missing, the CIF / NIF is missing, or the documentation needs reviewing.

## Rejecting a venue or taking it off the site

1. Open the venue, under **Día a día → Lugares deportivos**.
2. Go down to **Aprobación y cuota** and, in **Aprobación**, choose:
    - **Rechazado** (rejected), if the venue shouldn't be in Deporteca.
    - **Inactivo** (inactive), if it has been on the site and you want to take it off, for example because it closed.
3. Press **Guardar** (save).

Nothing is deleted. The manager gets no email, but sees it in «Mi espacio»: if you want to explain why, write to them yourself. To put the venue back, open it and use the [approve](#approving-a-venue) buttons.

## Marking and renewing fees

A venue is on the site while its fee is up to date. Deporteca doesn't know when a payment arrives: you mark it.

1. Open the venue, from the **Cuotas vencidas o a punto de terminar** card or under **Día a día → Lugares deportivos**.
2. Go down to **Aprobación y cuota**.

    ![«Aprobación y cuota» section, with «Cuota pagada» ticked and the date 31/12/2027](images/manual/cuota.png)

3. Tick **Cuota pagada** (fee paid), if it isn't ticked.
4. In **Cuota pagada hasta**, type the last day the payment covers, as day/month/year, for example 31/12/2027.
5. Press **Guardar**.

Once that date passes, the venue leaves the site by itself. Nobody gets an email about it: look at the card on the start page, which starts warning 30 days before.

This manual describes how Deporteca works now: a venue whose fee isn't up to date isn't on the site. That is a [decision that can be changed](traspaso.md#decisions-taken-by-default).

## Two venues with the same name or CIF

If a venue has the same name or CIF as another, it stays hidden until you check it. That way nobody can pass themselves off as another organisation.

![Box of a venue hidden because another one has the same name or CIF, with a link to the other venue](images/manual/documentacion-recuadro.png)

1. Open the venue from the **Documentación por revisar** card.
2. In the box at the top, press the other venue's name and compare the two.
3. Decide which case it is:
    - **It's the same venue, repeated.** Keep one and set the other to [rejected](#rejecting-a-venue-or-taking-it-off-the-site). On the one you keep, tick **Documentación revisada**, as in step 5: the repeated one counts even when rejected.
    - **They are two different venues.** Go on to step 4.
    - **Something doesn't add up.** Don't approve it until it's clear.
4. Write to the manager and ask for a document showing that they represent that organisation.
5. Once you have seen it, go down to **Documentación**, tick **Documentación revisada** (documentation reviewed) and press **Guardar**.

    ![«Documentación» section, with the reason and the «Documentación revisada» checkbox](images/manual/documentacion-casilla.png)

If both venues are genuine, tick the box **on both**. Otherwise the other one will be hidden too the next time someone saves it.

If the name or the CIF changes later, the box unticks itself and it has to be checked again.

## Changing a venue's details

The manager can change the description, contact details, social media, logo and offers. **Only you can change the name, the CIF / NIF, the type of venue and the address.**

1. On the start page, press **Lugares deportivos**.
2. Type part of the name in the search box, press **Buscar** (search) and open the venue.
3. Change what you need. Fields with a red asterisk are required.
4. Press **Guardar**, at the bottom of the page. The changes show on the site at once.

**The type of venue** can only be changed this way, from **Lugares deportivos**. The lists by type («Lugares: gimnasios», «Lugares: piscinas»…) show it but don't let you change it.

**If you change the address,** also clear the numbers in **Latitud** and **Longitud** before saving. Deporteca looks them up again with the new address. Then open **Ver su página en la web** (see its page on the site) and check that the point on the map is right.

**Offers** (the sports people can do there) are at the bottom of the page. To add one, choose the sport in an empty row. To stop showing one without deleting it, untick **Activa**.

## Creating a venue by hand

It's best for each organisation to register itself on the website, with **Registrar entidad**: the venue then already has its manager. If you are creating it yourself:

1. On the start page, press **Añadir** (add), next to **Lugares deportivos**.
2. Fill in the name, type of venue, CIF / NIF, description, address and province.
3. Leave the latitude and longitude empty: they are looked up automatically.
4. Press **Guardar y continuar editando**.
5. The box with the buttons to [approve it](#approving-a-venue) appears at the top.

## Loading many venues at once

If you have a list of venues, you can load it from a spreadsheet (.xlsx or .csv), with one venue per row and 300 at most.

1. On the start page, press **Lugares deportivos** and, at the top, **Cargar desde una hoja de cálculo** (load from a spreadsheet).
2. Press **Descarga la plantilla** (download the template) and fill it in. Your own list works too, if it has the same columns.
    - The name, type of venue, address and province are required.
    - If a venue has several sports, separate them with commas. They must be written as in the «Valores» sheet.
    - Fill in the CIF / NIF if you have it: without it, the venue isn't shown on the site.
3. Choose the file and **how they are loaded** («Cómo se cargan»): to be approved, approved, or approved with the fee paid. Only choose approved if you have already checked the details.
4. Press **Revisar la lista** (review the list). Nothing is loaded yet: you will see what will happen to each row and any errors.
5. Press **Cargar** (load). Only the rows without errors go in.
6. Deporteca looks up the addresses on the map. It takes a little over a second per venue: keep the page open until it says **Búsqueda terminada** (search finished).

**If a row has errors,** correct it in your file and upload the whole file again. Venues that already exist, with the same name in the same province, are neither repeated nor changed.

**If an address isn't found,** a list appears at the end. Open each venue and correct the address, or type the latitude and longitude yourself. Until then, the venue isn't on the map. To search again, press **Buscar direcciones en el mapa** in the list of venues.

**Check the points on the map on the site:** sometimes an address leads to a similar street.

Venues loaded this way have no manager, and no emails are sent to anyone.

## Changing a venue's manager

Each venue has a single manager, but one person can look after several venues.

1. The new person first has to create an account on the website, under **Entrar → Crear una cuenta**, and confirm their email address.
2. Make sure they really represent that venue. If in doubt, ask the previous manager or request a document.
3. Open the venue and go down to **Gestor**.

    ![«Gestor» section, with the account marta chosen](images/manual/gestor.png)

4. Press the **Gestor** field and type the new person's **full email address**. Their username appears, usually similar to the part before the @. Choose it.
5. Press **Guardar**.

The previous person no longer sees the venue in «Mi espacio», and the new one can now change it. If the venue had already been on the site, no email is sent: tell the new person yourself.

To leave the venue without a manager, press the × inside the field and save. Their account isn't deleted.

## Articles: writing and publishing

There are two kinds: those read on Deporteca and those that link to another website.

1. On the start page, under **Contenido de la web**, press **Añadir** next to **Artículos**.
2. Write the title and a short summary. The summary is what shows in the list of articles.
3. Choose a **Categoría** (category) and, if you like, several **Etiquetas** (tags). The **+** next to them creates a new one. Check first whether a similar one exists.
4. Fill in **only one** of these two:
    - **Contenido** (content), if the article is read on Deporteca. It's plain text: leave an empty line between paragraphs.
    - **Enlace externo** (external link), if the article is on another website. Also fill in **Nombre de la fuente** (source name), for example «Marca». Write the summary in your own words: don't copy the original text.
5. Add an image if you like. Only use images you have permission to publish.

    ![Page of a draft article, with the title, summary, date, status and content](images/manual/articulo.png)

6. **Autor** (author) shows your name, if your account has it. Change it or clear it if needed: it shows on the site.
7. In **Estado** (status), leave **Borrador** (draft) if it isn't finished: nobody will see it. Choose **Publicado** (published) to put it on the site.
8. Press **Guardar**.

To see how a published article looks, open it and press **Ver en el sitio** (view on site). To withdraw it, change the status back to **Borrador** and save.

Once it is published, don't change **Final de la dirección web** (end of the web address): links people have shared would stop working.

## Reading and answering messages

Messages come from the website's contact page.

1. On the start page, press the messages card, or **Día a día → Mensajes y solicitudes**.
2. Press the message's date to read it.
3. Answer **from your own email**, to the address in **Correo**. You can't answer from the admin.

Deporteca doesn't know which messages have been answered. If there are several of you, agree on who answers.

If someone asks for a change to a venue, first check that they are writing from its manager's email address. Anyone can write a message and say they are someone else.

The same list has the **sign-up requests** («solicitudes de alta»), created when someone registers a venue. They need no answer: they close by themselves when the venue is approved or rejected.

## When a manager calls

### "I can't see my venue on the site"

1. Find the venue under **Lugares deportivos** and open it.
2. Look at the box at the top. If the venue isn't on the site, it says what is missing and what to do.
3. If the box says it **is** on the site, press **Ver su página en la web** and send them that address. They may have a filter on when searching.
4. If they search by sport and it doesn't appear, look at its offers, at the bottom of the page: there has to be one for that sport, with **Activa** ticked.

### "I can't see my venue in «Mi espacio»"

1. Open the venue and see who its **Gestor** is.
2. If it's empty or another account, follow [Changing a venue's manager](#changing-a-venues-manager).
3. If it's theirs, ask which email address they sign in with: they may have two accounts.

### "I'm not getting the code"

1. Ask them to look in their spam folder.
2. Under **Cuentas y acceso → Correos de las cuentas**, search for their email address:
    - **It isn't there.** No account has that address. They may have mistyped it when registering, or used another one. The website doesn't say so, for security. They should register again with the right address.
    - **It's there, not verified.** They should press **Entrar** on the website and type their email address and password: they will get a new code.
    - **It's there, verified.** They can already sign in. If they don't remember the password, they should press **¿Has olvidado la contraseña?**.
3. If several people get nothing, Deporteca's email may not be working. Tell whoever runs the server.

### "The code doesn't work"

They should ask for another and use it straight away, in the same browser. The code to confirm an email address lasts 15 minutes. The one to change the password, only 3. If they asked for several, the last one counts.

### "I forgot my password"

They should press **¿Has olvidado la contraseña?**, on the sign-in page. You can't see their password, and you must never ask for it.

### "My phone number isn't on the page"

Check whether the venue has the phone number filled in, in the **Contacto** section. The manager can add it from «Mi espacio».

## What is best left alone

- **The «Eliminar» (delete) button.** What is deleted can't be recovered from here, and deleting a venue also deletes its offers, events and visits. To take a venue off the site, set it to **Inactivo**.
- **Catálogos** (sports, ages, provinces…). Every venue uses them. Deleting a sport deletes the offers for that sport in all of them. Adding a new one is safe, but check first that it doesn't exist already.
- **Cuentas y acceso** (accounts and access). Only use it to look things up. Don't mark email addresses as verified: their owner has to do that, with the code. Don't delete rows in **Doble factor (2FA)**, except to help a staff member who has lost their phone.
- **Registros** (records). These are the visits and searches the ranking is made from.

If you changed something by mistake, open the page and press **Histórico** (history): it says who saved changes in the admin, when and in which fields, but not what was there before. If you deleted something important, tell whoever runs the server as soon as possible: there may be a [backup](produccion.md#backups).
