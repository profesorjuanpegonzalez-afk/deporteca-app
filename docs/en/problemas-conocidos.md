!!! info "Translation"
    This page is a translation of the [Spanish version](../problemas-conocidos/), which is the source of truth. If they differ, the Spanish version is correct.

# Known issues

Issues found during the code review (October 2026), ordered by priority. When one is fixed, remove it from here in the same change. Tasks that need accounts, content or a decision are in [Handover](traspaso.md).

## 🔴 Before deploying

### The Google keys need restrictions

`REACT_APP_*` variables end up in the public JavaScript. The Google Places key (optional) must be restricted by domain and by API in Google Cloud Console, or deleted if it isn't going to be used (#4).

### Old Firebase project

The app no longer uses Firebase, but the Firebase project still exists with old data in Firestore and Storage. It needs closing, or its security rules reviewing so nobody can write to it (#5).

## 🟡 Bugs and details

- **OpenStreetMap tiles in production.** By default the map uses the OpenStreetMap tile servers, whose [usage policy](https://operations.osmfoundation.org/policies/tiles/) doesn't allow heavy use. That's fine for the pilot; with more traffic, configure another provider with `REACT_APP_MAP_TILE_URL`.
- **The address provider for production still has to be chosen.** The default is the public Nominatim, which doesn't allow heavy use. It can now be changed with `DEPORTECA_GEOCODER_URL` (#47); the options are in [Production](produccion.md#address-search-geocoding).
- **`address_query` on `/api/lugares/` repeats the address lookup.** It queries the provider several times per request, including once for each venue returned. The site doesn't use that parameter (it looks up the coordinates first), but it's worth fixing before paying for a provider.
- **`compose.demo.yaml` doesn't pass every variable to the API.** The email ones, `DEPORTECA_GEOCODER_*` and `DEPORTECA_MOSTRAR_NO_VERIFICADOS` are missing: add them under `environment` in the `api` service to use them in production.
- **Images uploaded in development are lost when the API is recreated.** `compose.yaml` has no volume for them (`compose.demo.yaml` does).
- **"Usar mi ubicación" needs HTTPS.** Browsers only share the location on secure pages (or `localhost`). On a plain-http development setup the button explains that you have to type an address instead.
