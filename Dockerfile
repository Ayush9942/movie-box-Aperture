FROM node:20-alpine

WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev

COPY tsconfig.json ./
COPY src ./src
RUN npm install -D typescript @types/node && npm run build && npm prune --omit=dev

EXPOSE 8000
CMD ["node", "dist/index.js"]
