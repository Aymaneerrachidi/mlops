FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/package.json
COPY apps/mobile/package.json apps/mobile/package.json
COPY packages/contracts/package.json packages/contracts/package.json
RUN npm ci
COPY apps/web apps/web
COPY packages/contracts packages/contracts
ARG VITE_PRIVATE_PILOT=false
ENV VITE_PRIVATE_PILOT=$VITE_PRIVATE_PILOT
ARG VITE_API_URL
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build:web

FROM nginx:stable-alpine
COPY apps/web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/apps/web/dist /usr/share/nginx/html
EXPOSE 80
