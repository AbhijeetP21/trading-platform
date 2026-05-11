# syntax=docker/dockerfile:1.7

# ---- Stage 1: build the SPA ----
FROM node:20-alpine AS builder

WORKDIR /app

# Copy manifests first so dep installation caches independently of source.
COPY package.json package-lock.json* ./
RUN npm install --prefer-offline --no-audit --progress=false

COPY . .
RUN npm run build

# ---- Stage 2: serve via nginx ----
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
