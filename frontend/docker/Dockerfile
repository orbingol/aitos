# Frontend image. Build from frontend/:
#   container build -f docker/Dockerfile --target dev .
# The dev target reloads source with Vite. The runtime target serves the
# static build with unprivileged nginx. Compose builds the dev target.
FROM node:24-slim AS deps

WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

FROM deps AS dev

COPY . .

EXPOSE 3001

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "3001"]

FROM deps AS build

COPY . .

RUN npm run build

# nginxinc/nginx-unprivileged already runs as the nginx user and listens on 8080.
# Do not switch to root. The entrypoint envsubsts templates before nginx starts.
FROM nginxinc/nginx-unprivileged:1.31-alpine AS runtime

ENV BACKEND_URL=http://backend:3000

COPY docker/nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/build /usr/share/nginx/html

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD ["curl", "-fsS", "http://127.0.0.1:8080/healthz"]
