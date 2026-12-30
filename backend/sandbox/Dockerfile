# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
FROM deps AS build
COPY . .
# AI-written code can run during the build, so it gets no network.
RUN --network=none npm run build
FROM nginxinc/nginx-unprivileged:1.27-alpine AS runtime
COPY .preview/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
