!!! info "Translation"
    This page is a translation of the [Spanish version](../problemas-conocidos/), which is the source of truth. If they differ, the Spanish version is correct.

# Known issues

Issues found during the code review (October 2026), ordered by priority. When one is fixed, remove it from here in the same change. Tasks that need accounts, content or a decision are in [Handover](traspaso.md).

## 🔴 Before deploying

### The Google keys need restrictions

`VITE_*` variables end up in the public JavaScript. The Google Places key (optional) must be restricted by domain and by API in Google Cloud Console, or deleted if it isn't going to be used (#4).

### Old Firebase project

The app no longer uses Firebase, but the Firebase project still exists with old data in Firestore and Storage. It needs closing, or its security rules reviewing so nobody can write to it (#5).

## 🟡 Bugs and details

- **OpenStreetMap tiles in production.** By default the map uses the OpenStreetMap tile servers, whose [usage policy](https://operations.osmfoundation.org/policies/tiles/) doesn't allow heavy use. That's fine for the pilot; with more traffic, configure another provider with `VITE_MAP_TILE_URL`.
- **The address provider for production still has to be chosen.** The default is the public Nominatim, which doesn't allow heavy use. It can now be changed with `DEPORTECA_GEOCODER_URL` (#47); the options are in [Production](produccion.md#address-search-geocoding).
- **"Usar mi ubicación" needs HTTPS.** Browsers only share the location on secure pages (or `localhost`). On a plain-http development setup the button explains that you have to type an address instead.
- **The search isn't kept in the page address.** Reloading goes back to the home page and loses the filters, and a particular search can't be shared with a link. The ranking and the venue pages do have their own address.
- **The repeated-name check tells accents apart.** The search ignores them (#155), but when a venue is saved, «Club Fútbol» and «Club Futbol» aren't marked as duplicates. A repeated CIF is detected. It's in `Lugar` (`lugares/models.py`).
- **Removed or replaced logos stay on disk.** The venue page stops showing them, but the file stays in `images/logos/`, inside the uploaded images folder (`DJANGO_MEDIA_ROOT`). It only takes up space.
