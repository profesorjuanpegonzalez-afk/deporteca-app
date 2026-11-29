# Frontend (React, Create React App). Tres etapas:
# - dev:   servidor de desarrollo (npm start). compose.yaml monta el código.
# - build: compila la web; las variables REACT_APP_* se fijan aquí (--build-arg).
# - prod:  nginx sirve la web compilada y reenvía /api, /admin, /static y /media a Django.
FROM node:22-bookworm-slim AS dev

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

ENV BROWSER=none \
    HOST=0.0.0.0 \
    PORT=3000
EXPOSE 3000
CMD ["npm", "start"]


FROM dev AS build
# Vacío = misma web (las peticiones van a /api/ del mismo dominio).
ARG REACT_APP_BACKEND_API_BASE=""
ARG REACT_APP_MAP_TILE_URL=""
ARG REACT_APP_MAP_TILE_ATTRIBUTION=""
ARG REACT_APP_DEMO="false"
ARG REACT_APP_FIREBASE_API_KEY=""
ARG REACT_APP_FIREBASE_AUTH_DOMAIN=""
ARG REACT_APP_FIREBASE_PROJECT_ID=""
ARG REACT_APP_FIREBASE_STORAGE_BUCKET=""
ARG REACT_APP_FIREBASE_MESSAGING_SENDER_ID=""
ARG REACT_APP_FIREBASE_APP_ID=""
ARG REACT_APP_GOOGLE_MAPS_API_KEY=""
# Sin .env: en la imagen de producción solo cuentan los --build-arg.
RUN rm -f .env && GENERATE_SOURCEMAP=false npm run build


FROM nginxinc/nginx-unprivileged:1.29-alpine AS prod
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/build /usr/share/nginx/html
EXPOSE 8080
