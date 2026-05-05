# ── Stage 1: Build ──────────────────────────────────────────────
FROM node:20-alpine AS builder

WORKDIR /app

# 1. Install deps without package-lock to avoid any stale tree issues
COPY package.json ./

# 2. Force fresh install by invalidating cache
ARG CACHE_BUST=v2
RUN npm install

# 3. Copy source code
COPY . .

# 4. Build application
RUN npx vite build

# ── Stage 2: Serve ───────────────────────────────────────────────
FROM nginx:alpine

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 3000

CMD ["nginx", "-g", "daemon off;"]
