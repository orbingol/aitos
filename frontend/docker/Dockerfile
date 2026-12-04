# Frontend development image that runs the Vite app on port 3001.
FROM node:24-slim

WORKDIR /app

COPY package.json yarn.lock .yarnrc.yml ./
RUN corepack enable && corepack prepare yarn@4.9.4 --activate && yarn install --immutable

COPY . .

EXPOSE 3001

CMD ["yarn", "dev", "--host", "0.0.0.0", "--port", "3001"]
