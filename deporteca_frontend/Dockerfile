# Frontend (React, Vite). Tres etapas:
# - dev:   servidor de desarrollo (npm start). compose.yaml monta el código.
# - build: compila la web; las variables VITE_* se fijan aquí (--build-arg).
# - prod:  nginx sirve la web compilada y reenvía /api, /admin, /static y /media a Django.
FROM node:26-trixie-slim AS dev

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

EXPOSE 3000
CMD ["npm", "start"]


FROM dev AS build
# Vacío = misma web (las peticiones van a /api/ del mismo dominio).
ARG VITE_BACKEND_API_BASE=""
ARG VITE_MAP_TILE_URL=""
ARG VITE_MAP_TILE_ATTRIBUTION=""
ARG VITE_DEMO="false"
ARG VITE_GOOGLE_MAPS_API_KEY=""
ARG VITE_LEGAL_TITULAR=""
ARG VITE_LEGAL_NIF=""
ARG VITE_LEGAL_DOMICILIO=""
ARG VITE_LEGAL_CORREO=""
# Sin .env: en la imagen de producción solo cuentan los --build-arg.
RUN rm -f .env && npm run build


FROM nginxinc/nginx-unprivileged:1.31-alpine AS prod
# La imagen oficial tarda en recoger los parches de seguridad de Alpine: se aplican al construir.
USER root
RUN apk upgrade --no-cache
USER 101
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/build /usr/share/nginx/html
EXPOSE 8080
