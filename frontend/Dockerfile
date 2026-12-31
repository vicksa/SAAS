FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY index.html vite.config.ts tsconfig.json ./
COPY public public
COPY src src
CMD ["npm","run","dev","--","--host","0.0.0.0","--port","5173"]
